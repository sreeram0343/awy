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


<<<<<<< HEAD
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
=======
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


def test_env_config_has_no_female_default_and_honors_voice_id(monkeypatch, tmp_path):
    from app.core.config import Settings

    env_file = tmp_path / ".env"
    env_file.write_text(
        "ELEVENLABS_VOICE_ID=jYKoHJcg5o6OhvDlMRt2\nELEVENLABS_MODEL_ID=eleven_multilingual_v2\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("ELEVENLABS_VOICE_ID", raising=False)
    monkeypatch.delenv("ELEVENLABS_MODEL_ID", raising=False)

    bare = Settings(_env_file=None)
    assert bare.ELEVENLABS_VOICE_ID is None
    assert "21m00Tcm4TlvDq8ikWAM" not in (bare.ELEVENLABS_VOICE_ID or "")
    assert bare.ELEVENLABS_MODEL_ID == "eleven_multilingual_v2"

    loaded = Settings(_env_file=str(env_file))
    assert loaded.ELEVENLABS_VOICE_ID == "jYKoHJcg5o6OhvDlMRt2"
    assert loaded.ELEVENLABS_MODEL_ID == "eleven_multilingual_v2"


@pytest.mark.asyncio
async def test_elevenlabs_tts_request_construction_and_audio_response(monkeypatch):
    from app.core.config import settings
    from app.services.elevenlabs_service import elevenlabs_service

    captured = {}

    class FakeResp:
        status_code = 200
        content = b"ID3\x03\x00fake-mpeg-frame"
        headers = {"content-type": "audio/mpeg"}

        def json(self):
            return {}

    class FakeHttpClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def post(self, url, json=None, headers=None):
            captured["url"] = url
            captured["json"] = json
            captured["headers"] = headers
            return FakeResp()

    monkeypatch.setattr(settings, "ELEVENLABS_API_KEY", "test-key")
    monkeypatch.setattr(settings, "ELEVENLABS_VOICE_ID", "jYKoHJcg5o6OhvDlMRt2")
    monkeypatch.setattr(settings, "ELEVENLABS_MODEL_ID", "eleven_multilingual_v2")
    monkeypatch.setattr("app.services.elevenlabs_service.httpx.AsyncClient", FakeHttpClient)
    elevenlabs_service.retry_after = 0.0

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        resp = await ac.post(
            "/api/v1/voice/elevenlabs/tts",
            json={"text": "Hello, I am AWY, your personal automotive companion. How can I help you today?"},
        )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert captured["url"].endswith("/text-to-speech/jYKoHJcg5o6OhvDlMRt2")
    assert captured["json"]["model_id"] == "eleven_multilingual_v2"
    assert data["provider"] == "elevenlabs"
    assert data["provider_status"] == "ok"
    assert base64.b64decode(data["audio_base64"]) == b"ID3\x03\x00fake-mpeg-frame"


@pytest.mark.asyncio
async def test_elevenlabs_missing_voice_id_and_quota_exceeded_without_fallback(monkeypatch):
    from app.core.config import settings
    from app.services.elevenlabs_service import elevenlabs_service

    monkeypatch.setattr(settings, "ELEVENLABS_API_KEY", "test-key")
    monkeypatch.setattr(settings, "ELEVENLABS_VOICE_ID", None)
    elevenlabs_service.retry_after = 0.0

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        missing_resp = await ac.post("/api/v1/voice/elevenlabs/tts", json={"text": "Test missing voice"})
        assert missing_resp.status_code == 200
        missing_data = missing_resp.json()["data"]
        assert missing_data["audio_base64"] is None
        assert missing_data["provider_status"] == "voice_id_missing"

        class QuotaResp:
            status_code = 401
            content = b'{"detail":{"status":"quota_exceeded"}}'
            headers = {"content-type": "application/json"}

            def json(self):
                return {"detail": {"status": "quota_exceeded"}}

        class FakeQuotaClient:
            def __init__(self, *args, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):
                return False

            async def post(self, url, json=None, headers=None):
                return QuotaResp()

        monkeypatch.setattr(settings, "ELEVENLABS_VOICE_ID", "jYKoHJcg5o6OhvDlMRt2")
        monkeypatch.setattr("app.services.elevenlabs_service.httpx.AsyncClient", FakeQuotaClient)
        elevenlabs_service.retry_after = 0.0

        quota_resp = await ac.post("/api/v1/voice/elevenlabs/tts", json={"text": "Test quota"})
        assert quota_resp.status_code == 200
        quota_data = quota_resp.json()["data"]
        assert quota_data["audio_base64"] is None
        assert quota_data["provider"] == "unconfigured"
        assert quota_data["provider_status"] == "quota_exceeded"


def test_frontend_has_no_browser_speech_synthesis_fallback():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "frontend"
    for rel in [
        "lib/voiceAudio.ts",
        "components/AutomotiveAssistant.tsx",
        "components/VoiceSettingsModal.tsx",
    ]:
        src = (root / rel).read_text(encoding="utf-8")
        assert "speechSynthesis.speak" not in src
        assert "speakBrowserFallback" not in src


def test_ws_interruption_muted_synthesis_and_session_cleanup():
    client = TestClient(app)
    session = client.post("/api/v1/voice/session", json={"language": "en"}).json()["data"]
    sid = session["session_id"]
    assert voice_service.get_session(sid) is not None

    with client.websocket_connect(session["websocket_url"]) as ws:
        assert ws.receive_json()["state"] == "listening"
        ws.send_json({"type": "text_input", "text": "Hello, who are you?", "synthesize_audio": False})
        events = []
        for _ in range(10):
            msg = ws.receive_json()
            events.append(msg)
            if msg.get("type") == "state_change" and msg.get("state") == "listening":
                break
        audio_events = [e for e in events if e.get("type") in {"audio_chunk", "audio_unavailable"}]
        assert len(audio_events) == 1
        assert audio_events[0]["provider"] == "muted"

        ws.send_json({"type": "interrupt"})
        assert ws.receive_json()["state"] == "interrupted"
        assert ws.receive_json()["state"] == "listening"

        ws.send_json({"type": "stop"})
        assert ws.receive_json()["state"] == "ended"

    assert voice_service.get_session(sid) is None


@pytest.mark.asyncio
async def test_voice_transcribe_endpoint_and_fallback_behavior(monkeypatch):
    audio_sample = base64.b64encode(b"RIFF" + b"\x00" * 512).decode("ascii")

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        unconf = await ac.post(
            "/api/v1/voice/transcribe",
            json={"audio_base64": audio_sample, "mime_type": "audio/webm", "language": "en"},
        )
        assert unconf.status_code == 503

        async def fake_transcribe(audio_bytes: bytes, mime_type: str = "audio/webm", language: str = "en"):
            assert len(audio_bytes) > 256
            assert language == "en"
            return "Find me an SUV under 15 lakhs", 42.5

        monkeypatch.setattr(voice_service, "transcribe_audio", fake_transcribe)
        ok = await ac.post(
            "/api/v1/voice/transcribe",
            json={"audio_base64": audio_sample, "mime_type": "audio/webm;codecs=opus", "language": "en"},
        )
        assert ok.status_code == 200
        assert ok.json()["data"]["transcript"] == "Find me an SUV under 15 lakhs"
>>>>>>> 80306066c20c0b2388586fda5305dea35c89143c
