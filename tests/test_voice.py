import pytest
import io
import wave
import base64
from fastapi.testclient import TestClient
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.services.voice_service import voice_service


def test_empty_audio_transcript_allows_retry_without_fabricating_speech():
    client = TestClient(app)
    session = client.post("/api/v1/voice/session", json={"language": "en"}).json()["data"]
    with client.websocket_connect(session["websocket_url"]) as socket:
        assert socket.receive_json()["state"] == "listening"
        socket.send_json({"type": "audio_chunk", "is_final": True, "transcript": " "})
        assert socket.receive_json()["code"] == "transcript_required"
        socket.send_json({"type": "stop"})
        assert socket.receive_json()["state"] == "ended"


@pytest.mark.asyncio
async def test_voice_session_creation():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post("/api/v1/voice/session", json={"language": "en", "dealership_id": "apex-kerala-01"})
        assert response.status_code == 200
        data = response.json()
        assert "data" in data
        assert "session_id" in data["data"]
        assert data["data"]["language"] == "en"
        assert "/api/v1/voice/stream/" in data["data"]["websocket_url"]


@pytest.mark.asyncio
async def test_voice_text_fallback_english():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # Create session first
        sess_resp = await ac.post("/api/v1/voice/session", json={"language": "en"})
        session_id = sess_resp.json()["data"]["session_id"]

        # Send typed query
        response = await ac.post("/api/v1/voice/text", json={
            "session_id": session_id,
            "text": "Hello, I am looking for a reliable petrol SUV with 5-star safety.",
            "language": "en"
        })
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["session_id"] == session_id
        assert len(data["response_text"]) > 10
        assert data["audio_provider"] == "unconfigured"
        assert data["audio_base64"] is None
        assert len(data["recommended_vehicles"]) > 0


@pytest.mark.asyncio
async def test_voice_text_fallback_malayalam():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        sess_resp = await ac.post("/api/v1/voice/session", json={"language": "ml"})
        session_id = sess_resp.json()["data"]["session_id"]

        response = await ac.post("/api/v1/voice/text", json={
            "session_id": session_id,
            "text": "നമസ്കാരം, എനിക്ക് നല്ലൊരു ഇലക്ട്രിക് കാർ വേണം",
            "language": "ml"
        })
        assert response.status_code == 200
        data = response.json()["data"]
        assert data["session_id"] == session_id
        assert len(data["response_text"]) > 0
        assert data["audio_provider"] == "unconfigured"
        assert data["audio_base64"] is None


def test_no_synthetic_wav_generator():
    assert not hasattr(voice_service, "generate_speech_wav")


def test_elevenlabs_verify_and_session_broker():
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)

    verify_resp = client.get("/api/v1/voice/elevenlabs/verify")
    assert verify_resp.status_code == 200
    verify_env = verify_resp.json()
    assert verify_env["status"] == "success"
    verify_data = verify_env["data"]
    assert "configured" in verify_data
    assert "voice_id" in verify_data
    assert "agent_id" in verify_data
    assert "model_id" in verify_data
    assert "convai_status" in verify_data
    assert "models_status" in verify_data
    assert "voice_status" in verify_data
    assert "tts_status" in verify_data
    assert "ready_for_agent_sdk" in verify_data
    assert "ready_for_tts" in verify_data

    session_resp = client.post("/api/v1/voice/elevenlabs/session")
    assert session_resp.status_code == 200
    session_env = session_resp.json()
    assert session_env["status"] == "success"
    session_data = session_env["data"]
    assert "agent_id" in session_data
    assert "provider_status" in session_data


def test_voice_agent_tool_and_ws_session_preservation():
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)

    tool_resp = client.post(
        "/api/v1/voice/agent-tool",
        json={
            "session_id": "voice_tool_test_1",
            "text": "Best family SUV under 15 lakhs",
            "language": "en",
        },
    )
    assert tool_resp.status_code == 200
    tool_env = tool_resp.json()
    assert tool_env["status"] == "success"
    tool_data = tool_env["data"]
    assert "response_text" in tool_data
    assert len(tool_data["response_text"]) > 0

    custom_sid = client.post("/api/v1/voice/session", json={}).json()["data"]["session_id"]
    with client.websocket_connect(f"/api/v1/voice/stream/{custom_sid}") as ws:
        ack = ws.receive_json()
        assert ack["type"] == "state_change"
        assert ack["state"] == "listening"
        assert ack["session_id"] == custom_sid

        ws.send_json({"type": "text_input", "text": "Compare Nexon and Brezza", "language": "en"})
        events = []
        for _ in range(12):
            msg = ws.receive_json()
            events.append(msg)
            if msg.get("type") == "state_change" and msg.get("state") == "listening":
                break

        transcript_events = [e for e in events if e.get("type") == "agent_transcript"]
        assert len(transcript_events) == 1
        assert len(transcript_events[0]["text"]) > 0
        audio_events = [e for e in events if e.get("type") in {"audio_chunk", "audio_unavailable"}]
        assert len(audio_events) == 1
