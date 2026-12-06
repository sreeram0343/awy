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


def test_speech_wav_cadence_generator():
    wav_bytes = voice_service.generate_speech_wav("Hello Apex Motors", sample_rate=16000)
    assert len(wav_bytes) > 44
    assert wav_bytes[:4] == b"RIFF"
    assert wav_bytes[8:12] == b"WAVE"


def test_split_text_for_tts_long_response():
    from app.services.elevenlabs_service import split_text_for_tts

    long_text = (
        "The Tata Nexon Fearless Plus S is priced at ₹13.49 Lakh ex-showroom. "
        "It features a 5-Star Global NCAP safety rating with 6 airbags. "
        "The Hyundai Creta SX (O) offers Level 2 ADAS and a panoramic sunroof. "
        "Both vehicles are available for test drives at Apex Motors Kochi."
    )
    chunks = split_text_for_tts(long_text, max_chars=120)
    assert len(chunks) >= 3
    assert all(len(c) <= 120 for c in chunks)
    assert "Tata Nexon" in chunks[0]


@pytest.mark.asyncio
async def test_consecutive_conversations_isolated():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        s1 = (await ac.post("/api/v1/voice/session", json={"language": "en"})).json()["data"]["session_id"]
        s2 = (await ac.post("/api/v1/voice/session", json={"language": "en"})).json()["data"]["session_id"]
        assert s1 != s2

        r1 = await ac.post("/api/v1/voice/text", json={
            "session_id": s1,
            "text": "Tell me about the Mahindra XUV700",
            "language": "en",
        })
        assert r1.status_code == 200
        assert r1.json()["data"]["recommended_vehicles"][0]["model"] == "XUV700"

        r2 = await ac.post("/api/v1/voice/text", json={
            "session_id": s2,
            "text": "What is its boot space?",
            "language": "en",
        })
        assert r2.status_code == 200
        # Session 2 must NOT inherit XUV700 from Session 1
        assert "XUV700" not in r2.json()["data"]["response_text"]


@pytest.mark.asyncio
async def test_elevenlabs_network_failure_graceful_fallback(monkeypatch):
    from app.services.elevenlabs_service import elevenlabs_service

    monkeypatch.setattr(elevenlabs_service, "is_configured", lambda: True)

    async def _fail_tts(*args, **kwargs):
        return None, "audio/mpeg", 42.0

    monkeypatch.setattr(elevenlabs_service, "synthesize_speech", _fail_tts)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        s1 = (await ac.post("/api/v1/voice/session", json={"language": "en"})).json()["data"]["session_id"]
        resp = await ac.post("/api/v1/voice/text", json={
            "session_id": s1,
            "text": "Hello",
            "language": "en",
        })
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert data["audio_provider"] == "elevenlabs_error"
        assert data["audio_base64"] is None
        assert len(data["response_text"]) > 0


def test_websocket_interrupt_and_chunked_audio(monkeypatch):
    from app.services.elevenlabs_service import elevenlabs_service

    monkeypatch.setattr(elevenlabs_service, "is_configured", lambda: True)

    async def _mock_tts(text, voice_id=None, model_id=None):
        return b"ID3MOCKAUDIOBYTES", "audio/mpeg", 15.0

    monkeypatch.setattr(elevenlabs_service, "synthesize_speech", _mock_tts)

    client = TestClient(app)
    session = client.post("/api/v1/voice/session", json={"language": "en"}).json()["data"]
    with client.websocket_connect(session["websocket_url"]) as socket:
        assert socket.receive_json()["state"] == "listening"

        socket.send_json({"type": "text_input", "text": "Tell me about Tata Nexon"})
        seen_audio = False
        for _ in range(15):
            msg = socket.receive_json()
            if msg.get("type") == "audio_chunk":
                seen_audio = True
                assert msg["provider"] == "elevenlabs"
                assert msg["mime_type"] == "audio/mpeg"
            if msg.get("type") == "state_change" and msg.get("state") == "listening":
                break
        assert seen_audio

        # Intentional interrupt
        socket.send_json({"type": "interrupt"})
        states = []
        for _ in range(5):
            msg = socket.receive_json()
            if msg.get("type") == "state_change":
                states.append(msg["state"])
            if "listening" in states:
                break
        assert "interrupted" in states
        assert "listening" in states

        socket.send_json({"type": "stop"})
        assert socket.receive_json()["state"] == "ended"
