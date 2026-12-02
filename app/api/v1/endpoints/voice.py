import json
import base64
import asyncio
from typing import Optional, Dict, Any
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException, status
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
from app.core.logging import logger

router = APIRouter()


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
async def text_query_fallback(payload: VoiceTextRequest):
    """
    Typed endpoint that processes query with verified vehicle intelligence,
    multi-turn memory tracking, tool traces, and adaptive speech audio synthesis.
    """
    response_text, recommended_vehicles, tool_trace, memory = await voice_service.process_user_intent(
        text=payload.text,
        language=payload.language,
        session_id=payload.session_id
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
async def record_feedback(payload: FeedbackCreate):
    """
    Records customer evaluation feedback (thumbs up/down, reasons) for self-improving agent performance.
    """
    saved_record = voice_service.add_feedback(payload.model_dump())
    return APIEnvelope[dict](data=saved_record)


@router.get("/evaluation", response_model=APIEnvelope[dict])
async def get_agent_evaluation():
    """
    Returns real-time agent evaluation metrics, benchmark scores, CSAT, and guardrails.
    """
    metrics = voice_service.get_evaluation_metrics()
    return APIEnvelope[dict](data=metrics)


@router.post("/evaluate-benchmark", response_model=APIEnvelope[dict])
async def run_benchmark_evaluation():
    """
    Executes automated synthetic evaluation suite comparing intent accuracy, latency, and tool invocations.
    """
    results = voice_service.run_benchmark_suite()
    return APIEnvelope[dict](data=results)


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

                # Process automotive reasoning with tool execution & memory
                response_text, vehicles, tool_trace, memory = await voice_service.process_user_intent(
                    user_text, language=lang, session_id=session.session_id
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

                    response_text, vehicles, tool_trace, memory = await voice_service.process_user_intent(
                        client_transcript, language=lang, session_id=session.session_id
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
