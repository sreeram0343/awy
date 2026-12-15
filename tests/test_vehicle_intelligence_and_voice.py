import pytest
import io
import wave
import base64
from httpx import AsyncClient, ASGITransport
from app.main import app
pytestmark = pytest.mark.usefixtures("client")

@pytest.mark.asyncio
async def test_non_vehicle_greeting_does_not_attach_nexon():
    """
    Ensure general greetings or non-automotive tasks do NOT contaminate
    responses with arbitrary Nexon recommendations.
    """
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        sess_resp = await ac.post("/api/v1/voice/session", json={"language": "en"})
        session_id = sess_resp.json()["data"]["session_id"]

        resp = await ac.post("/api/v1/voice/text", json={
            "session_id": session_id,
            "text": "Hello, how are you today?",
            "language": "en"
        })
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert "recommended_vehicles" not in data
        assert "kind of vehicle" in data["response_text"]


@pytest.mark.asyncio
async def test_elevenlabs_endpoints():
    """
    Verify ElevenLabs configuration and session brokering endpoints.
    """
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # Config status
        cfg_resp = await ac.get("/api/v1/voice/elevenlabs/config")
        assert cfg_resp.status_code == 200
        cfg_data = cfg_resp.json()["data"]
        assert "has_api_key" in cfg_data
        assert "voice_id" in cfg_data

        # Session brokering
        sess_resp = await ac.post("/api/v1/voice/elevenlabs/session")
        assert sess_resp.status_code == 200
        sess_data = sess_resp.json()["data"]
        assert "status" in sess_data

        # TTS endpoint reports unconfigured honestly instead of generating artificial tones
        tts_resp = await ac.post("/api/v1/voice/elevenlabs/tts", json={
            "text": "Testing ElevenLabs voice integration pipeline."
        })
        assert tts_resp.status_code == 200
        tts_data = tts_resp.json()["data"]
        assert tts_data["provider"] == "unconfigured"
        assert tts_data["audio_base64"] is None
