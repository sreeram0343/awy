import json
import time
from uuid import UUID
from pydantic import ValidationError
from app.core.config import settings
from app.core.staff import require_manager
from app.models.staff import StaffCredential
import base64
import asyncio
from typing import Optional, Dict, Any
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.graph import awy_orchestrator
from app.db.session import AsyncSessionLocal, get_db
from app.models.agent_ops import CustomerFeedback
from app.schemas.health import APIEnvelope
from app.schemas.voice import (
    VoiceSessionCreate,
    VoiceSessionResponse,
    VoiceTextRequest,
    VoiceTextResponse,
    VoiceTranscribeRequest,
    FeedbackCreate,
    ToolExecutionTrace,
    ElevenLabsTTSRequest,
    ElevenLabsTTSResponse,
    ElevenLabsSessionResponse
)
from app.services.voice_service import is_likely_self_echo, voice_service
from app.services.elevenlabs_service import elevenlabs_service, SpeechError
from app.services.self_improvement import schedule_trace_and_eval
from app.services.sentence_aggregator import SentenceAggregator
from app.services.advocacy_reflection import (
    build_trajectory_record,
    selfmem_state,
    ucb_skill_library,
)
from app.core.logging import logger

router = APIRouter()


async def _run_automotive_turn(
    text: str,
    language: str,
    session_id: str,
    db: AsyncSession,
    customer_id: Optional[str] = None,
    consent_given: bool = False,
    web_search: bool = False,
):
    if customer_id:
        try:
            UUID(customer_id)
        except ValueError:
            raise HTTPException(422, "Invalid customer identifier") from None
    try:
        lg_res = await awy_orchestrator.run_turn(
            db=db,
            conversation_id=session_id,
            user_input=text,
            language=language,
            customer_id=customer_id,
            consent_given=consent_given,
            web_search=web_search,
        )
        first_tool = lg_res["tool_results"][0] if lg_res.get("tool_results") else None
        tool_trace = (
            {
                "tool_name": first_tool["tool_name"],
                "status": first_tool["status"],
                "input_parameters": {},
                "output_summary": f"Executed {first_tool['tool_name']} via {lg_res['active_agent']}",
                "latency_ms": float(first_tool.get("duration_ms") or lg_res.get("latency_ms", 0.0)),
            }
            if first_tool
            else None
        )
        spoken_text = lg_res["response_text"]
        refine = lg_res["intent"] not in ("vehicle_discovery", "web_search")
        if refine:
            spoken_text = await voice_service.refine_orchestrated_reply_with_gemini(
                user_text=text,
                language=language,
                draft_response=lg_res["response_text"],
                intent=lg_res.get("intent"),
                session_id=session_id,
            )
        return (
            spoken_text,
            tool_trace,
            {
                "active_agent": lg_res["active_agent"],
                "shortlist": lg_res.get("shortlist", []),
                "user_intent": lg_res["intent"],
                "execution_status": lg_res["status"],
                "customer_requirements": lg_res.get("customer_requirements") or {},
                "budget": lg_res.get("budget"),
                "retrieved_evidence": lg_res.get("retrieved_evidence") or [],
                "llm_provider": settings.LLM_PROVIDER if refine and voice_service.gemini_client else "deterministic",
                "web_search_used": lg_res.get("web_search_used", False),
                "web_search_results": lg_res.get("web_search_results") or [],
                "web_search_error": lg_res.get("web_search_error"),
            },
        )
    except Exception as exc:
        logger.warning("voice.orchestration.failed kind=%s", type(exc).__name__)
        raise HTTPException(503, "Conversation unavailable. Please retry.") from None


@router.post("/session", response_model=APIEnvelope[VoiceSessionResponse])
async def create_voice_session(payload: VoiceSessionCreate):
    """
    Initializes a voice session with language configuration and returns WebSocket URL.
    """
    session = voice_service.create_session(
        language=payload.language,
        dealership_id=payload.dealership_id or "apex-kerala-01"
    )
    resp = VoiceSessionResponse(
        session_id=session.session_id,
        language=session.language,
        sample_rate=16000,
        websocket_url=f"/api/v1/voice/stream/{session.session_id}",
        status="ready"
    )
    return APIEnvelope[VoiceSessionResponse](data=resp)


@router.post("/transcribe", response_model=APIEnvelope[Dict[str, Any]])
async def transcribe_voice_audio(payload: VoiceTranscribeRequest):
    """
    High-fidelity speech-to-text endpoint for single-stream browser MediaRecorder audio.
    Respects user-selected microphone quality at native sample rates without dual-capture clashes.
    """
    try:
        audio_bytes = base64.b64decode(payload.audio_base64, validate=True)
    except Exception:
        raise HTTPException(422, "Invalid base64 audio payload.") from None

    mime = payload.mime_type.partition(";")[0].strip().lower()
    if mime not in {"audio/webm", "audio/ogg", "audio/wav", "audio/mp4", "audio/mpeg", "audio/mp3", "audio/aac"}:
        raise HTTPException(415, "Unsupported recording format.")

    if len(audio_bytes) < 256:
        return APIEnvelope[Dict[str, Any]](data={"transcript": "", "language": payload.language, "latency_ms": 0.0, "provider": "gemini"})
    if len(audio_bytes) > 5 * 1024 * 1024:
        raise HTTPException(413, "Audio recording exceeds 5 MB limit.")

    try:
        transcript, latency = await voice_service.transcribe_audio(
            audio_bytes=audio_bytes,
            mime_type=payload.mime_type,
            language=payload.language,
        )
        return APIEnvelope[Dict[str, Any]](
            data={
                "transcript": transcript,
                "language": payload.language,
                "latency_ms": latency,
                "provider": settings.LLM_PROVIDER,
            }
        )
    except TimeoutError:
        raise HTTPException(504, "Speech transcription timed out. Please retry or use text input.") from None
    except RuntimeError as exc:
        raise HTTPException(503, str(exc)) from None
    except Exception as exc:
        logger.warning("voice.transcribe.failed kind=%s", type(exc).__name__)
        raise HTTPException(502, "Speech transcription failed. Please retry or use text input.") from None


@router.post("/text", response_model=APIEnvelope[VoiceTextResponse])
async def text_query_fallback(
    payload: VoiceTextRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Unified automotive text/voice turn endpoint with LangGraph orchestration,
    customer preferences, and configured TTS synthesis.
    """
    t0 = time.perf_counter()
    response_text, tool_trace, memory = await _run_automotive_turn(
        text=payload.text,
        language=payload.language,
        session_id=payload.session_id,
        db=db,
        customer_id=payload.customer_id,
        consent_given=payload.consent_given,
        web_search=getattr(payload, "web_search", False),
    )
    turn_latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    mem_dict = memory if isinstance(memory, dict) else {}
    reqs_dict = mem_dict.get("customer_requirements") if isinstance(mem_dict.get("customer_requirements"), dict) else {}
    schedule_trace_and_eval(
        dealership_id="apex-kerala-01",
        session_id=payload.session_id,
        source="text",
        language=payload.language,
        user_input=payload.text,
        assistant_text=response_text,
        tool_calls=[tool_trace] if tool_trace else [],
        used_web_search=bool(
            mem_dict.get("web_search_results")
            or (tool_trace and "search" in str(tool_trace.get("tool_name", "")).lower())
        ),
        budget_max_inr=reqs_dict.get("max_price"),
        latency_ms=turn_latency_ms,
        interrupt_events=[],
    )

    # Synthesize speech audio via configured TTS provider (or return honest provider status when unavailable)
    audio_bytes, mime, provider, provider_status, err_detail = None, "audio/mpeg", "muted", "muted", None
    if payload.synthesize_audio:
        audio_bytes, mime, provider, _, provider_status, err_detail = await voice_service.synthesize_speech_detailed(response_text)
    audio_b64 = base64.b64encode(audio_bytes).decode("ascii") if audio_bytes else None

    tool_exec_obj = None
    if tool_trace:
        tool_exec_obj = ToolExecutionTrace(**tool_trace)

    res = VoiceTextResponse(
        session_id=payload.session_id,
        user_text=payload.text,
        response_text=response_text,
        audio_base64=audio_b64,
        audio_mime_type=mime if audio_bytes else None,
        audio_provider=provider,
        audio_content_type=mime,
        provider_status=provider_status,
        error_detail=err_detail,
        language=payload.language,
        state="idle",
        tool_executed=tool_exec_obj,
        session_memory=memory
    )
    return APIEnvelope[VoiceTextResponse](data=res)


@router.get("/elevenlabs/config", response_model=APIEnvelope[ElevenLabsSessionResponse])
async def get_elevenlabs_config():
    """
    Returns ElevenLabs agent connectivity and voice configuration status without exposing private keys.
    """
    status_info = elevenlabs_service.get_status()
    resp = ElevenLabsSessionResponse(
        status=status_info["status"],
        has_api_key=status_info["has_api_key"],
        voice_id=status_info["voice_id"],
        agent_id=status_info["agent_id"],
        model_id=status_info["model_id"],
        provider_status=status_info["provider_status"],
        signed_url=None,
        message=(
            f"ElevenLabs custom voice ({status_info['voice_id']}) configured with model {status_info['model_id']}."
            if status_info["configured"]
            else "ELEVENLABS_API_KEY or ELEVENLABS_VOICE_ID not configured; text responses active without fallback voice."
        ),
    )
    return APIEnvelope[ElevenLabsSessionResponse](data=resp)


@router.get("/elevenlabs/verify", response_model=APIEnvelope[Dict[str, Any]])
async def verify_elevenlabs_provider():
    """
    Performs live non-secret verification of ElevenLabs voice, model, credits, and agent permissions.
    """
    diag = await elevenlabs_service.verify_provider_capabilities()
    for private in ("tier", "limit", "remaining"):
        diag.pop(private, None)
    return APIEnvelope[Dict[str, Any]](data=diag)


@router.post("/elevenlabs/session", response_model=APIEnvelope[ElevenLabsSessionResponse])
async def create_elevenlabs_session(agent_id: Optional[str] = None):
    """
    Brokers an ephemeral signed URL (WebSocket) and conversation token (WebRTC)
    for the ElevenLabs Conversational AI Agent without exposing API keys.
    """
    status_info = elevenlabs_service.get_status()
    if agent_id and agent_id != status_info["agent_id"]:
        raise HTTPException(403, "Agent not authorized")
    if status_info["has_api_key"] and status_info["agent_id"]:
        try:
            check = await elevenlabs_service.check_agent()
        except Exception as exc:
            raise HTTPException(502, str(exc) if isinstance(exc, SpeechError) else type(exc).__name__) from None
        if check != "ok":
            raise HTTPException(409, check)
    signed_url, err_ws = await elevenlabs_service.get_signed_conversation_url(agent_id=agent_id)
    conv_token, err_rtc = await elevenlabs_service.get_conversation_token(agent_id=agent_id)

    err_msg = err_ws or err_rtc
    connected = bool(signed_url or conv_token)
    provider_status = "ok" if connected else ("unconfigured" if not status_info["has_api_key"] else (err_msg.split(":")[0] if err_msg and ":" in err_msg else "agent_unavailable"))

    resp = ElevenLabsSessionResponse(
        status="connected" if connected else ("unconfigured" if not status_info["has_api_key"] else "agent_unavailable"),
        has_api_key=status_info["has_api_key"],
        voice_id=status_info["voice_id"],
        agent_id=agent_id or status_info["agent_id"],
        model_id=status_info["model_id"],
        signed_url=signed_url,
        conversation_token=conv_token,
        provider_status=provider_status,
        message=None if connected else (err_msg or "Unable to create ElevenLabs agent session."),
    )
    return APIEnvelope[ElevenLabsSessionResponse](data=resp)


@router.post("/elevenlabs/tts", response_model=APIEnvelope[ElevenLabsTTSResponse])
async def synthesize_elevenlabs_tts(payload: ElevenLabsTTSRequest):
    """
    ElevenLabs Text-to-Speech synthesis endpoint. Returns null audio plus structured status when unavailable.
    """
    audio_bytes, mime, provider, latency, provider_status, err_detail = await voice_service.synthesize_speech_detailed(
        text=payload.text,
        voice_id=payload.voice_id,
        model_id=payload.model_id,
    )
    audio_b64 = base64.b64encode(audio_bytes).decode("ascii") if audio_bytes else None

    res = ElevenLabsTTSResponse(
        audio_base64=audio_b64,
        content_type=mime,
        provider=provider,
        provider_status=provider_status,
        latency_ms=latency,
        message=None if audio_b64 else f"ElevenLabs TTS unavailable ({provider_status}); no fallback voice substituted.",
        error_detail=err_detail,
    )
    return APIEnvelope[ElevenLabsTTSResponse](data=res)


@router.post("/agent-tool", response_model=APIEnvelope[Dict[str, Any]])
async def run_voice_agent_tool(
    payload: VoiceTextRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Bridge endpoint enabling @elevenlabs/client clientTools to invoke AWY's
    SQL-backed LangGraph customer advocacy, EMI, ownership, and complaint logic.
    """
    t0 = time.perf_counter()
    response_text, tool_trace, memory = await _run_automotive_turn(
        text=payload.text,
        language=payload.language,
        session_id=payload.session_id,
        db=db,
        customer_id=payload.customer_id,
        consent_given=payload.consent_given,
        web_search=getattr(payload, "web_search", False),
    )
    turn_latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    mem_dict = memory if isinstance(memory, dict) else {}
    reqs_dict = mem_dict.get("customer_requirements") if isinstance(mem_dict.get("customer_requirements"), dict) else {}
    schedule_trace_and_eval(
        dealership_id="apex-kerala-01",
        session_id=payload.session_id,
        source="text",
        language=payload.language,
        user_input=payload.text,
        assistant_text=response_text,
        tool_calls=[tool_trace] if tool_trace else [],
        used_web_search=bool(
            mem_dict.get("web_search_results")
            or (tool_trace and "search" in str(tool_trace.get("tool_name", "")).lower())
        ),
        budget_max_inr=reqs_dict.get("max_price"),
        latency_ms=turn_latency_ms,
        interrupt_events=[],
    )
    return APIEnvelope[Dict[str, Any]](
        data={
            "response_text": response_text,
            "tool_executed": tool_trace,
            "session_memory": memory,
        }
    )


@router.post("/feedback", response_model=APIEnvelope[dict])
async def record_feedback(
    payload: FeedbackCreate,
    db: AsyncSession = Depends(get_db),
):
    """
    Records customer evaluation feedback in the database.
    """
    try:
        fb = CustomerFeedback(
            dealership_id="apex-kerala-01",
            conversation_id=payload.session_id,
            query=payload.query,
            response_text=payload.response_text,
            rating=payload.rating,
            category=payload.category or "accuracy",
            notes=payload.notes,
            language=payload.language,
        )
        db.add(fb)
        await db.commit()
        await db.refresh(fb)
        saved_record = {
            "id": str(fb.id),
            "timestamp": fb.created_at.isoformat(),
            **payload.model_dump(),
        }
        return APIEnvelope[dict](data=saved_record)
    except Exception:
        await db.rollback()
        raise HTTPException(503, "Feedback could not be saved") from None


@router.get("/evaluation", response_model=APIEnvelope[dict])
async def get_agent_evaluation(db: AsyncSession = Depends(get_db)):
    """
    Returns real measured evaluation metrics from persisted feedback and agent runs.
    """
    try:
        # The public compatibility endpoint returns only aggregate counts.
        from sqlalchemy import func, select
        from app.models.agent_ops import AgentRun
        dealer = "apex-kerala-01"
        total_fb = await db.scalar(select(func.count(CustomerFeedback.id)).where(CustomerFeedback.dealership_id == dealer))
        positive = await db.scalar(select(func.count(CustomerFeedback.id)).where(
            CustomerFeedback.dealership_id == dealer, CustomerFeedback.rating == "positive"
        ))
        runs = await db.scalar(select(func.count(AgentRun.id)).where(AgentRun.dealership_id == dealer))
        return APIEnvelope[dict](data={
            "measured": bool(total_fb or runs),
            "total_evaluations": total_fb,
            "total_agent_runs": runs,
            "csat_score": round(positive * 5 / total_fb, 2) if total_fb else None,
        })
    except Exception:
        raise HTTPException(503, "Metrics unavailable") from None


@router.post("/evaluate-benchmark", response_model=APIEnvelope[dict])
async def run_benchmark_evaluation(staff: StaffCredential = Depends(require_manager), db: AsyncSession = Depends(get_db)):
    """
    Executes the real LangGraph evaluation suite against conversation scenarios.
    """
    from app.api.v1.endpoints.operations import EvaluationRunRequest, run_real_agent_evaluation
    return await run_real_agent_evaluation(EvaluationRunRequest(), staff=staff, db=db)


async def _execute_ws_turn(websocket: WebSocket, session, user_text: str, lang: str, options: dict) -> None:
    """Execute one WebSocket voice/text turn with granular state updates and chunked TTS streaming."""
    async def send(event):
        await websocket.send_json({**event, "turn_id": options.get("turn_id")})

    try:
        session.is_interrupted = False
        is_voice_source = options.get("source") == "voice" or options.get("type") == "audio_chunk"
        if is_voice_source and session.last_agent_at > 0:
            elapsed = time.monotonic() - session.last_agent_at
            if is_likely_self_echo(user_text, session.last_agent_texts, elapsed):
                logger.info("ws.echo_suppressed session=%s elapsed_s=%.2f", session.session_id, elapsed)
                schedule_trace_and_eval(
                    dealership_id=session.dealership_id,
                    session_id=session.session_id,
                    source="voice",
                    language=lang,
                    user_input=user_text,
                    assistant_text="",
                    latency_ms=0.0,
                    interrupt_events=["echo_suppressed"],
                    previous_assistant_texts=list(session.last_agent_texts),
                )
                await send({"type": "echo_suppressed"})
                session.state = "listening"
                await send({"type": "state_change", "state": "listening"})
                return
        session.state = "processing"
        await send({"type": "state_change", "state": "processing"})
        await send({"type": "user_transcript", "text": user_text})

        t_low = user_text.lower()
        if any(w in t_low for w in ["emi", "loan", "finance", "on-road", "on road"]):
            await send({"type": "state_change", "state": "calculating"})
        elif any(w in t_low for w in ["test drive", "book", "appointment"]):
            await send({"type": "state_change", "state": "awaiting_confirmation"})

        t0 = time.perf_counter()
        async with AsyncSessionLocal() as ws_db:
            response_text, tool_trace, memory = await _run_automotive_turn(
                user_text,
                language=lang,
                session_id=session.session_id,
                db=ws_db,
                customer_id=options.get("customer_id"),
                web_search=bool(options.get("web_search", False)),
            )
        ws_latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        prior_texts = list(session.last_agent_texts)
        mem_dict = memory if isinstance(memory, dict) else {}
        reqs_dict = mem_dict.get("customer_requirements") if isinstance(mem_dict.get("customer_requirements"), dict) else {}
        active_skill = ucb_skill_library.select_skill()
        _, mem_actions = selfmem_state.update(
            session.memory.get("customer_requirements") if isinstance(session.memory, dict) else {},
            reqs_dict,
            turn_count=len(session.conversation_history),
        )
        trajectory = build_trajectory_record(
            stt_transcript=user_text,
            vad_barge_in_events=["interrupted"] if session.is_interrupted else [],
            ucb_skill_id=active_skill["skill_id"],
            erl_heuristics_used=[voice_service.get_learned_guardrails_block()] if voice_service.get_learned_guardrails_block() else [],
            critic_iterations=0,
            critic_failures=[],
            selfmem_actions=mem_actions,
            customer_advocacy_outcome=(
                "comparison_completed"
                if "compare" in user_text.lower()
                else ("handoff_ready" if "advisor" in user_text.lower() or "manager" in user_text.lower() else "resolved")
            ),
        )
        tool_payload = ([tool_trace] if tool_trace else []) + [{"tool_name": "trajectory", "record": trajectory}]
        schedule_trace_and_eval(
            dealership_id=session.dealership_id,
            session_id=session.session_id,
            source="voice" if is_voice_source else "text",
            language=lang,
            user_input=user_text,
            assistant_text=response_text,
            tool_calls=tool_payload,
            used_web_search=bool(
                mem_dict.get("web_search_results")
                or (tool_trace and "search" in str(tool_trace.get("tool_name", "")).lower())
            ),
            budget_max_inr=reqs_dict.get("max_price"),
            latency_ms=ws_latency_ms,
            interrupt_events=["interrupted"] if session.is_interrupted else [],
            previous_assistant_texts=prior_texts,
        )

        if session.is_interrupted:
            return

        if tool_trace:
            await send({"type": "tool_executed", "tool": tool_trace})

        if memory:
            await send({"type": "memory_updated", "memory": memory})

        session.last_agent_texts.append(response_text)
        if len(session.last_agent_texts) > 3:
            session.last_agent_texts = session.last_agent_texts[-3:]
        session.last_agent_at = time.monotonic()
        session.state = "speaking"
        await send({"type": "state_change", "state": "speaking"})
        await send({"type": "agent_transcript", "text": response_text, "shortlist": mem_dict.get("shortlist", [])})


        if not options.get("muted"):
            pcm = options.get("format") == "pcm_24000"
            aggregator = SentenceAggregator(jitter_high=bool(options.get("jitter_high", False)))
            spoken_chunks = aggregator.aggregate(response_text) or [response_text]
            try:
                for sentence in spoken_chunks:
                    if session.is_interrupted:
                        aggregator.purge()
                        return
                    async for chunk in elevenlabs_service.stream_audio(sentence, pcm=pcm):
                        if session.is_interrupted:
                            aggregator.purge()
                            return
                        await send({"type": "audio_chunk", "provider": "elevenlabs",
                                    "mime_type": "audio/pcm" if pcm else "audio/mpeg",
                                    "sample_rate": 24000 if pcm else 44100,
                                    "data": base64.b64encode(chunk).decode("ascii")})
            except SpeechError as exc:
                await send({"type": "audio_unavailable", "code": exc.code, "message": str(exc)})
        if not session.is_interrupted:
            session.state = "listening"
            await send({"type": "state_change", "state": "listening"})
    except asyncio.CancelledError:
        # Expected when user sends an interrupt mid-turn
        return
    except Exception as exc:
        logger.error("Voice turn failed: %s", type(exc).__name__)
        await send({"type": "error", "message": "Unable to complete the conversation turn."})


async def _call_welcome(websocket: WebSocket, options: dict):
    """An interruptible greeting without creating a fake buyer turn or changing memory."""
    turn = options.get("turn_id")
    words = ("നമസ്കാരം, ഞാൻ എവൈ. ഏത് കാറാണ് നിങ്ങൾ അന്വേഷിക്കുന്നത്?"
             if options.get("language") == "ml" else
             "Hi, I'm AWY. I'm listening. How can I help?")
    try:
        await websocket.send_json({"type": "welcome", "text": words, "turn_id": turn})
        async for chunk in elevenlabs_service.stream_audio(words, pcm=True):
            await websocket.send_json({
                "type": "audio_chunk", "turn_id": turn, "provider": "elevenlabs",
                "mime_type": "audio/pcm", "sample_rate": 24000,
                "data": base64.b64encode(chunk).decode("ascii"),
            })
    except SpeechError as exc:
        await websocket.send_json({"type": "audio_unavailable", "code": exc.code, "turn_id": turn})
    await websocket.send_json({"type": "state_change", "state": "listening", "turn_id": turn})


@router.websocket("/stream/{session_id}")
async def voice_websocket_stream(websocket: WebSocket, session_id: str):
    """
    Bidirectional streaming WebSocket for real-time audio input, speech output, and state synchronization.
    Supports interruption, live transcription, preference discovery, and adaptive speech audio.
    """
    # HTTP CORS middleware does not handle WebSocket handshakes.
    origin = websocket.headers.get("origin")
    if settings.active_env == "production" and origin not in settings.cors_origins_list:
        await websocket.close(code=1008)
        return
    await websocket.accept()
    if len(session_id) > 128:
        await websocket.close(code=1008)
        return
    session = voice_service.create_session(session_id=session_id)

    session.websocket = websocket
    session.state = "listening"
    active_turn_task: Optional[asyncio.Task] = None

    try:
        await websocket.send_json({
            "type": "state_change",
            "state": "listening",
            "language": session.language,
            "session_id": session.session_id,
        })

        max_payload_bytes = 262144
        max_messages = 500
        msg_count = 0
        while True:
            raw_msg = await websocket.receive_text()
            msg_count += 1
            if len(raw_msg.encode("utf-8")) > max_payload_bytes:
                await websocket.send_json({
                    "type": "error",
                    "code": "payload_too_large",
                    "message": "WebSocket payload exceeds 256 KB limit.",
                })
                continue
            if msg_count > max_messages:
                await websocket.send_json({
                    "type": "error",
                    "code": "session_limit_reached",
                    "message": "Session message limit reached.",
                })
                await websocket.close(code=1008)
                break
            try:
                data = json.loads(raw_msg)
            except Exception:
                continue

            msg_type = data.get("type")

            if msg_type == "call_start" and msg_count == 1:
                active_turn_task = asyncio.create_task(_call_welcome(websocket, data))
            elif msg_type == "interrupt":
                session.is_interrupted = True
                if active_turn_task and not active_turn_task.done():
                    active_turn_task.cancel()
                    try:
                        await active_turn_task
                    except asyncio.CancelledError:
                        pass
                session.state = "interrupted"
                await websocket.send_json({"type": "state_change", "state": "interrupted"})
                await asyncio.sleep(0.05)
                session.state = "listening"
                await websocket.send_json({"type": "state_change", "state": "listening"})

            elif msg_type == "text_input":
                user_text = data.get("text", "").strip()
                lang = data.get("language", session.language)
                if not user_text:
                    continue
                if active_turn_task and not active_turn_task.done():
                    active_turn_task.cancel()
                active_turn_task = asyncio.create_task(
                    _execute_ws_turn(websocket, session, user_text, lang, data)
                )

            elif msg_type == "audio_chunk":
                session.state = "listening"
                if data.get("is_final", False):
                    client_transcript = data.get("transcript", "")
                    lang = data.get("language", session.language)

                    if not isinstance(client_transcript, str) or not client_transcript.strip():
                        await websocket.send_json({
                            "type": "error",
                            "code": "transcript_required",
                            "message": "Send a recognized transcript or use text input.",
                        })
                        continue

                    if active_turn_task and not active_turn_task.done():
                        active_turn_task.cancel()
                    active_turn_task = asyncio.create_task(
                        _execute_ws_turn(websocket, session, client_transcript.strip(), lang, data)
                    )

            elif msg_type == "ping":
                await websocket.send_json({"type": "pong"})

            elif msg_type == "stop":
                if active_turn_task and not active_turn_task.done():
                    active_turn_task.cancel()
                session.state = "ended"
                await websocket.send_json({"type": "state_change", "state": "ended"})
                break
    except WebSocketDisconnect:
        pass
    except TimeoutError:
        await websocket.close(code=1001)
    finally:
        if active_turn_task and not active_turn_task.done():
            active_turn_task.cancel()
        if voice_service.get_session(session_id) is session:
            voice_service.close_session(session_id)
