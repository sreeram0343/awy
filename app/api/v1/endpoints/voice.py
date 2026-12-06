import json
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
from app.services.voice_service import voice_service
from app.services.elevenlabs_service import elevenlabs_service
from app.services.vehicle_knowledge import vehicle_knowledge
from app.core.logging import logger

router = APIRouter()


async def _run_automotive_turn(
    text: str,
    language: str,
    session_id: str,
    db: Optional[AsyncSession] = None,
    customer_id: Optional[str] = None,
    consent_given: bool = False,
):
    """
    Executes an automotive turn using grounded VehicleKnowledge + 10-node LangGraph orchestrator.
    Uses SQL-backed LangGraph execution for discovery, advocacy, finance, appointments,
    ownership support, complaints, and human handoff, while delegating fine-grained
    spec attribute / pronoun Q&A and unsupported model refusal to grounded VehicleKnowledge.
    """
    if customer_id:
        try:
            UUID(customer_id)
        except ValueError:
            raise HTTPException(422, "Invalid customer identifier") from None
    t_low = text.lower()
    is_orchestrated = any(
        k in t_low
        for k in [
            "compare those", "compare these", "compare them", "compare the first",
            "താരതമ്യം", "family car", "recommend a", "find the right", "commuting",
            "under", "below", "budget", "automatic", "emi", "loan", "down payment",
            "test drive", "service appointment", "book service", "schedule service",
            "appointment", "human", "advisor", "staff", "manager",
            "should i buy", "worth it", "pros and cons", "every day", "daily",
            "service due", "next service", "when should i service", "service my vehicle",
            "warranty", "recall", "complaint", "poor service", "poor dealership",
            "bad service", "brake fail", "airbag warning",
            "compare the", "compare first", "compare these", "which is better",
            "താഴെ", "ഓട്ടോമാറ്റിക്", "ഇഎംഐ", "ലോൺ", "ടെസ്റ്റ് ഡ്രൈവ്", "സർവീസ്", "വാറന്റി", "പരാതി",
        ]
    )

    if db is not None:
        try:
            await vehicle_knowledge.sync_from_db(db)
            if is_orchestrated:
                lg_res = await awy_orchestrator.run_turn(
                    db=db,
                    conversation_id=session_id,
                    user_input=text,
                    language=language,
                    customer_id=customer_id,
                    consent_given=consent_given,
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
                selected = lg_res.get("selected_vehicles") or []
                spoken_text = await voice_service.refine_orchestrated_reply_with_gemini(
                    user_text=text,
                    language=language,
                    draft_response=lg_res["response_text"],
                    selected_vehicles=selected,
                    intent=lg_res.get("intent"),
                    session_id=session_id,
                )
                return (
                    spoken_text,
                    selected,
                    tool_trace,
                    {
                        "active_agent": lg_res["active_agent"],
                        "user_intent": lg_res["intent"],
                        "execution_status": lg_res["status"],
                        "llm_provider": settings.LLM_PROVIDER if voice_service.gemini_client else "deterministic",
                    },
                )
        except Exception as exc:
            logger.warning("voice.orchestration.failed kind=%s", type(exc).__name__)
            raise HTTPException(503, "Vehicle data unavailable. Please retry.") from None

    return await voice_service.process_user_intent(
        text=text,
        language=language,
        session_id=session_id,
    )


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
    catalog-grounded vehicle intelligence, and configured TTS synthesis.
    """
    response_text, recommended_vehicles, tool_trace, memory = await _run_automotive_turn(
        text=payload.text,
        language=payload.language,
        session_id=payload.session_id,
        db=db,
        customer_id=payload.customer_id,
        consent_given=payload.consent_given,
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
        recommended_vehicles=recommended_vehicles,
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
    SQL-backed LangGraph customer advocacy, inventory, EMI, ownership, and complaint logic.
    """
    response_text, vehicles, tool_trace, memory = await _run_automotive_turn(
        text=payload.text,
        language=payload.language,
        session_id=payload.session_id,
        db=db,
        customer_id=payload.customer_id,
        consent_given=payload.consent_given,
    )
    return APIEnvelope[Dict[str, Any]](
        data={
            "response_text": response_text,
            "recommended_vehicles": vehicles,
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
    Executes the real LangGraph evaluation suite against persisted catalog data.
    """
    from app.api.v1.endpoints.operations import EvaluationRunRequest, run_real_agent_evaluation
    return await run_real_agent_evaluation(EvaluationRunRequest(), staff=staff, db=db)


async def _execute_ws_turn(websocket: WebSocket, session, user_text: str, lang: str) -> None:
    """Execute one WebSocket voice/text turn with granular state updates and chunked TTS streaming."""
    try:
        session.is_interrupted = False
        session.state = "processing"
        await websocket.send_json({"type": "state_change", "state": "processing"})
        await websocket.send_json({"type": "user_transcript", "text": user_text})

        t_low = user_text.lower()
        if any(w in t_low for w in ["emi", "loan", "finance", "on-road", "on road"]):
            await websocket.send_json({"type": "state_change", "state": "calculating"})
        elif any(w in t_low for w in ["suv", "ev", "car", "bike", "under", "compare"]):
            await websocket.send_json({"type": "state_change", "state": "searching_vehicles"})
        elif any(w in t_low for w in ["test drive", "book", "appointment"]):
            await websocket.send_json({"type": "state_change", "state": "awaiting_confirmation"})

        async with AsyncSessionLocal() as ws_db:
            response_text, vehicles, tool_trace, memory = await _run_automotive_turn(
                user_text, language=lang, session_id=session.session_id, db=ws_db
            )

        if session.is_interrupted:
            return

        if tool_trace:
            await websocket.send_json({"type": "tool_executed", "tool": tool_trace})

        if memory:
            await websocket.send_json({"type": "memory_updated", "memory": memory})

        session.state = "speaking"
        await websocket.send_json({"type": "state_change", "state": "speaking"})
        await websocket.send_json({"type": "agent_transcript", "text": response_text})

        if vehicles:
            await websocket.send_json({"type": "vehicle_cards", "vehicles": vehicles})

        sent_audio = False
        last_provider = "unconfigured"
        async for idx, total, audio_bytes, mime, provider, _ in voice_service.synthesize_speech_chunks(
            response_text
        ):
            if session.is_interrupted:
                return
            last_provider = provider
            if audio_bytes:
                sent_audio = True
                audio_b64 = base64.b64encode(audio_bytes).decode("ascii")
                await websocket.send_json({
                    "type": "audio_chunk",
                    "data": audio_b64,
                    "mime_type": mime,
                    "provider": provider,
                    "sample_rate": 16000,
                    "chunk_index": idx,
                    "total_chunks": total,
                    "is_final_chunk": idx == total - 1,
                })

        if not sent_audio and not session.is_interrupted:
            await websocket.send_json({
                "type": "audio_unavailable",
                "provider": last_provider,
                "message": "Server TTS provider unavailable; render transcript or browser speech.",
            })

        if not session.is_interrupted:
            session.state = "listening"
            await websocket.send_json({"type": "state_change", "state": "listening"})
    except asyncio.CancelledError:
        # Expected when user sends an interrupt mid-turn
        return


@router.websocket("/stream/{session_id}")
<<<<<<< HEAD
async def voice_websocket_stream(websocket: WebSocket, session_id: str):
    """
    Bidirectional streaming WebSocket for real-time audio input, speech output, and state synchronization.
    Supports interruption, live transcription, grounded vehicle intelligence, and adaptive speech audio.
    """
    await websocket.accept()
    session = voice_service.get_session(session_id)
    if not session:
        session = voice_service.create_session(language="en")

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
=======
async def voice_stream(websocket: WebSocket, session_id: str):
    origin = websocket.headers.get("origin")
    if origin and origin not in settings.cors_origins_list:
        await websocket.close(code=1008)
        return
    try:
        UUID(session_id)
    except ValueError:
        await websocket.close(code=1008)
        return

    session = voice_service.get_or_create_session(session_id)
    if session.websocket:
        await websocket.close(code=1008)
        return

    session.websocket = websocket
    turn = None

    async def state(value):
        session.state = value
        await websocket.send_json({"type": "state_change", "state": value, "session_id": session_id})

    async def cancel_turn():
        if turn is not None:
            turn.cancel()
            await asyncio.gather(turn, return_exceptions=True)

    async def respond(req: VoiceTextRequest):
        try:
            await state("processing")
            async with AsyncSessionLocal() as db:
                reply, vehicles, tool, memory = await _run_automotive_turn(
                    req.text, req.language, session_id, db, req.customer_id, req.consent_given
                )
            if tool:
                await websocket.send_json({"type": "tool_executed", "tool": tool})
            await websocket.send_json({"type": "memory_updated", "memory": memory})
            await websocket.send_json({"type": "vehicle_cards", "vehicles": vehicles})
            await websocket.send_json({"type": "agent_transcript", "text": reply})
            audio, mime, provider, code, err_detail = None, "audio/mpeg", "muted", "muted", None
            if req.synthesize_audio:
                audio, mime, provider, _, code, err_detail = await voice_service.synthesize_speech_detailed(reply)
            await websocket.send_json({
                "type": "audio_chunk" if audio else "audio_unavailable",
                "data": base64.b64encode(audio).decode("ascii") if audio else None,
                "provider": provider,
                "provider_status": code,
                "error_detail": err_detail,
                "mime_type": mime,
            })
            # Transport ready. Only the browser knows when playback actually ends.
            await state("listening")
        except Exception as exc:
            logger.warning("voice.turn.failed kind=%s", type(exc).__name__)
            await websocket.send_json({"type": "error", "code": "turn_failed", "message": "Please retry or use text."})

    try:
        await websocket.accept()
        await state("listening")
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
        while True:
            frame = await asyncio.wait_for(websocket.receive(), timeout=1800)
            if frame["type"] == "websocket.disconnect":
                break
            raw = frame.get("text") or ""
            if len(raw) > 16384:
                await websocket.close(code=1009)
                break
            try:
<<<<<<< HEAD
                data = json.loads(raw_msg)
            except Exception:
                continue

            msg_type = data.get("type")

            if msg_type == "interrupt":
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
                    _execute_ws_turn(websocket, session, user_text, lang)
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
                        _execute_ws_turn(websocket, session, client_transcript.strip(), lang)
                    )

            elif msg_type == "ping":
                await websocket.send_json({"type": "pong"})

            elif msg_type == "stop":
                if active_turn_task and not active_turn_task.done():
                    active_turn_task.cancel()
                session.state = "ended"
                await websocket.send_json({"type": "state_change", "state": "ended"})
                break

=======
                data = json.loads(raw)
                if not isinstance(data, dict):
                    raise ValueError
                kind = data.get("type")
                if kind in ("stop", "interrupt"):
                    await cancel_turn()
                    if kind == "stop":
                        await state("ended")
                        voice_service.close_session(session_id)
                        break
                    await state("interrupted")
                    await state("listening")
                    continue
                if kind not in ("text_input", "audio_chunk"):
                    raise ValueError
                if kind == "audio_chunk" and data.get("is_final") is not True:
                    continue
                text = data.get("text" if kind == "text_input" else "transcript")
                if not isinstance(text, str) or not text.strip():
                    await websocket.send_json({"type": "error", "code": "transcript_required"})
                    continue
                lang = data.get("language", session.language)
                req = VoiceTextRequest(
                    session_id=session_id, text=text, language={"en-IN": "en", "ml-IN": "ml"}.get(lang, lang),
                    customer_id=data.get("customer_id"), consent_given=data.get("consent_given", False),
                    synthesize_audio=data.get("synthesize_audio", True),
                )
            except (ValueError, TypeError, ValidationError, RecursionError):
                await websocket.send_json({"type": "error", "code": "invalid_input"})
                continue
            if turn and not turn.done():
                await websocket.send_json({"type": "error", "code": "busy"})
                continue
            turn = asyncio.create_task(respond(req))
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
    except WebSocketDisconnect:
        pass
    except TimeoutError:
        await websocket.close(code=1001)
    finally:
<<<<<<< HEAD
        if active_turn_task and not active_turn_task.done():
            active_turn_task.cancel()
        voice_service.close_session(session_id)
=======
        await cancel_turn()
        session.websocket = None
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
