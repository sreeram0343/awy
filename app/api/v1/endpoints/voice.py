import json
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
    t_low = text.lower()
    is_orchestrated = any(
        k in t_low
        for k in [
            "under", "below", "budget", "automatic", "emi", "loan", "down payment",
            "test drive", "service appointment", "book service", "schedule service",
            "appointment", "human", "advisor", "staff", "manager",
            "should i buy", "worth it", "pros and cons", "every day", "daily",
            "service due", "next service", "when should i service", "service my vehicle",
            "warranty", "recall", "complaint", "poor service", "poor dealership",
            "bad service", "brake fail", "airbag warning",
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
                return (
                    lg_res["response_text"],
                    lg_res.get("selected_vehicles") or [],
                    tool_trace,
                    {
                        "active_agent": lg_res["active_agent"],
                        "user_intent": lg_res["intent"],
                        "execution_status": lg_res["status"],
                    },
                )
        except Exception as exc:
            logger.warning("Database-backed orchestration unavailable, using grounded fallback: %s", type(exc).__name__)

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

    # Synthesize speech audio via configured TTS provider (or None when unconfigured)
    audio_bytes, mime, provider, _ = await voice_service.synthesize_speech(response_text)
    audio_b64 = base64.b64encode(audio_bytes).decode("ascii") if audio_bytes else None

    tool_exec_obj = None
    if tool_trace:
        tool_exec_obj = ToolExecutionTrace(**tool_trace)

    res = VoiceTextResponse(
        session_id=payload.session_id,
        user_text=payload.text,
        response_text=response_text,
        audio_base64=audio_b64,
        audio_provider=provider,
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
        signed_url=None,
        message="ElevenLabs ready" if status_info["has_api_key"] else "API key not configured; using native voice engine"
    )
    return APIEnvelope[ElevenLabsSessionResponse](data=resp)


@router.post("/elevenlabs/session", response_model=APIEnvelope[ElevenLabsSessionResponse])
async def create_elevenlabs_session(agent_id: Optional[str] = None):
    """
    Brokers an ephemeral signed URL for the ElevenLabs Conversational AI Agent
    so frontend clients can establish secure WebRTC/WebSocket streams without client key exposure.
    """
    status_info = elevenlabs_service.get_status()
    signed_url, err = await elevenlabs_service.get_signed_conversation_url(agent_id=agent_id)

    resp = ElevenLabsSessionResponse(
        status="connected" if signed_url else ("unconfigured" if not status_info["has_api_key"] else "agent_unavailable"),
        has_api_key=status_info["has_api_key"],
        voice_id=status_info["voice_id"],
        agent_id=agent_id or status_info["agent_id"],
        model_id=status_info["model_id"],
        signed_url=signed_url,
        message=err or "Signed conversation session URL created successfully"
    )
    return APIEnvelope[ElevenLabsSessionResponse](data=resp)


@router.post("/elevenlabs/tts", response_model=APIEnvelope[ElevenLabsTTSResponse])
async def synthesize_elevenlabs_tts(payload: ElevenLabsTTSRequest):
    """
    ElevenLabs Text-to-Speech synthesis endpoint. Returns null audio when provider is unconfigured.
    """
    audio_bytes, mime, provider, latency = await voice_service.synthesize_speech(
        text=payload.text,
        voice_id=payload.voice_id
    )
    audio_b64 = base64.b64encode(audio_bytes).decode("ascii") if audio_bytes else None

    res = ElevenLabsTTSResponse(
        audio_base64=audio_b64,
        content_type=mime,
        provider=provider,
        latency_ms=latency,
        message=None if audio_b64 else "ElevenLabs TTS not configured; use client speech synthesis or text output."
    )
    return APIEnvelope[ElevenLabsTTSResponse](data=res)


@router.post("/feedback", response_model=APIEnvelope[dict])
async def record_feedback(
    payload: FeedbackCreate,
    db: AsyncSession = Depends(get_db),
):
    """
    Records customer evaluation feedback in the database (with safe fallback if DB is offline).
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
        saved_record = voice_service.add_feedback(payload.model_dump())
        return APIEnvelope[dict](data=saved_record)


@router.get("/evaluation", response_model=APIEnvelope[dict])
async def get_agent_evaluation(db: AsyncSession = Depends(get_db)):
    """
    Returns real measured evaluation metrics from persisted feedback and agent runs.
    """
    try:
        from app.api.v1.endpoints.operations import get_real_evaluation_metrics
        env = await get_real_evaluation_metrics(dealership_id="apex-kerala-01", db=db)
        data = env.data
        total_fb = data.get("feedback_count", 0)
        csat_pct = data.get("csat_percent")
        return APIEnvelope[dict](
            data={
                "system_status": "operational",
                "measured": total_fb > 0 or (data.get("total_agent_runs", 0) > 0),
                "total_evaluations": total_fb,
                "total_agent_runs": data.get("total_agent_runs", 0),
                "average_latency_ms": data.get("average_latency_ms"),
                "tool_success_rate_percent": data.get("tool_success_rate_percent"),
                "csat_score": round((csat_pct / 100.0) * 5.0, 2) if csat_pct is not None else None,
                "latest_benchmark": data.get("latest_benchmark"),
                "recent_feedback": data.get("recent_feedback", []),
            }
        )
    except Exception:
        metrics = voice_service.get_evaluation_metrics()
        return APIEnvelope[dict](data=metrics)


@router.post("/evaluate-benchmark", response_model=APIEnvelope[dict])
async def run_benchmark_evaluation(db: AsyncSession = Depends(get_db)):
    """
    Executes the real LangGraph evaluation suite against persisted catalog data.
    """
    from app.api.v1.endpoints.operations import EvaluationRunRequest, run_real_agent_evaluation
    return await run_real_agent_evaluation(EvaluationRunRequest(), db=db)


@router.websocket("/stream/{session_id}")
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

    try:
        await websocket.send_json({
            "type": "state_change",
            "state": "listening",
            "language": session.language,
            "session_id": session.session_id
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

            if msg_type == "interrupt":
                session.is_interrupted = True
                session.state = "interrupted"
                await websocket.send_json({
                    "type": "state_change",
                    "state": "interrupted"
                })
                await asyncio.sleep(0.08)
                session.state = "listening"
                await websocket.send_json({
                    "type": "state_change",
                    "state": "listening"
                })

            elif msg_type == "text_input":
                user_text = data.get("text", "").strip()
                lang = data.get("language", session.language)
                if not user_text:
                    continue

                session.is_interrupted = False
                session.state = "processing"
                await websocket.send_json({
                    "type": "state_change",
                    "state": "processing"
                })
                await websocket.send_json({
                    "type": "user_transcript",
                    "text": user_text
                })

                # Emit granular automotive execution state before running turn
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
                    continue

                if tool_trace:
                    await websocket.send_json({
                        "type": "tool_executed",
                        "tool": tool_trace
                    })

                if memory:
                    await websocket.send_json({
                        "type": "memory_updated",
                        "memory": memory
                    })

                session.state = "speaking"
                await websocket.send_json({
                    "type": "state_change",
                    "state": "speaking"
                })
                await websocket.send_json({
                    "type": "agent_transcript",
                    "text": response_text
                })

                if vehicles:
                    await websocket.send_json({
                        "type": "vehicle_cards",
                        "vehicles": vehicles
                    })

                # Synthesize and stream speech audio only when a real TTS provider is configured
                audio_bytes, mime, provider, _ = await voice_service.synthesize_speech(response_text)
                if audio_bytes:
                    audio_b64 = base64.b64encode(audio_bytes).decode("ascii")
                    await websocket.send_json({
                        "type": "audio_chunk",
                        "data": audio_b64,
                        "mime_type": mime,
                        "provider": provider,
                        "sample_rate": 16000
                    })
                else:
                    await websocket.send_json({
                        "type": "audio_unavailable",
                        "provider": provider,
                        "message": "Server TTS provider not configured; render transcript or browser speech."
                    })

                session.state = "listening"
                await websocket.send_json({
                    "type": "state_change",
                    "state": "listening"
                })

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

                    session.state = "processing"
                    await websocket.send_json({
                        "type": "state_change",
                        "state": "processing"
                    })
                    await websocket.send_json({
                        "type": "user_transcript",
                        "text": client_transcript
                    })

                    async with AsyncSessionLocal() as ws_db:
                        response_text, vehicles, tool_trace, memory = await _run_automotive_turn(
                            client_transcript, language=lang, session_id=session.session_id, db=ws_db
                        )

                    if tool_trace:
                        await websocket.send_json({
                            "type": "tool_executed",
                            "tool": tool_trace
                        })

                    if memory:
                        await websocket.send_json({
                            "type": "memory_updated",
                            "memory": memory
                        })

                    session.state = "speaking"
                    await websocket.send_json({
                        "type": "state_change",
                        "state": "speaking"
                    })
                    await websocket.send_json({
                        "type": "agent_transcript",
                        "text": response_text
                    })

                    if vehicles:
                        await websocket.send_json({
                            "type": "vehicle_cards",
                            "vehicles": vehicles
                        })

                    audio_bytes, mime, provider, _ = await voice_service.synthesize_speech(response_text)
                    if audio_bytes:
                        audio_b64 = base64.b64encode(audio_bytes).decode("ascii")
                        await websocket.send_json({
                            "type": "audio_chunk",
                            "data": audio_b64,
                            "mime_type": mime,
                            "provider": provider
                        })
                    else:
                        await websocket.send_json({
                            "type": "audio_unavailable",
                            "provider": provider
                        })

                    session.state = "listening"
                    await websocket.send_json({
                        "type": "state_change",
                        "state": "listening"
                    })

            elif msg_type == "stop":
                session.state = "ended"
                await websocket.send_json({
                    "type": "state_change",
                    "state": "ended"
                })
                break

    except WebSocketDisconnect:
        logger.info(f"WebSocket client disconnected from session {session_id}")
    except Exception as e:
        logger.error(f"WebSocket error in session {session_id}: {e}")
    finally:
        voice_service.close_session(session_id)
