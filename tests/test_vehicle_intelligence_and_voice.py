import pytest
import io
import wave
import base64
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.services.vehicle_knowledge import vehicle_knowledge


# Seed an isolated showroom catalog independently of the local pilot import.
pytestmark = pytest.mark.usefixtures("client")


@pytest.mark.asyncio
async def test_xuv700_grounded_specs():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        sess_resp = await ac.post("/api/v1/voice/session", json={"language": "en"})
        session_id = sess_resp.json()["data"]["session_id"]

        resp = await ac.post("/api/v1/voice/text", json={
            "session_id": session_id,
            "text": "What is the price and specs of Mahindra XUV700?",
            "language": "en"
        })
        assert resp.status_code == 200
        data = resp.json()["data"]
        # Grounded verification: ₹23.99 Lakh, 7-seater, 5-star NCAP
        assert "23.99" in data["response_text"]
        assert len(data["recommended_vehicles"]) == 1
        assert data["recommended_vehicles"][0]["model"] == "XUV700"
        assert data["recommended_vehicles"][0]["seating_capacity"] == 7
        assert data["recommended_vehicles"][0]["ncap_rating"] == 5


@pytest.mark.asyncio
async def test_grand_vitara_mileage_grounded():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        sess_resp = await ac.post("/api/v1/voice/session", json={"language": "en"})
        session_id = sess_resp.json()["data"]["session_id"]

        resp = await ac.post("/api/v1/voice/text", json={
            "session_id": session_id,
            "text": "What is the mileage of Grand Vitara?",
            "language": "en"
        })
        assert resp.status_code == 200
        data = resp.json()["data"]
        # Grounded verification: 27.97 km/l
        assert "27.97" in data["response_text"]
        assert len(data["recommended_vehicles"]) == 1
        assert data["recommended_vehicles"][0]["model"] == "Grand Vitara"
        assert data["recommended_vehicles"][0]["fuel_type"] == "Hybrid"


@pytest.mark.asyncio
async def test_nexon_ev_range_grounded():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        sess_resp = await ac.post("/api/v1/voice/session", json={"language": "en"})
        session_id = sess_resp.json()["data"]["session_id"]

        resp = await ac.post("/api/v1/voice/text", json={
            "session_id": session_id,
            "text": "What is the EV range of Tata Nexon EV?",
            "language": "en"
        })
        assert resp.status_code == 200
        data = resp.json()["data"]
        # Grounded verification: 465 km single charge range
        assert "465" in data["response_text"]
        assert len(data["recommended_vehicles"]) == 1
        assert data["recommended_vehicles"][0]["model"] == "Nexon EV"


@pytest.mark.asyncio
async def test_vehicle_comparison_matrix():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        sess_resp = await ac.post("/api/v1/voice/session", json={"language": "en"})
        session_id = sess_resp.json()["data"]["session_id"]

        resp = await ac.post("/api/v1/voice/text", json={
            "session_id": session_id,
            "text": "Compare Tata Nexon and Hyundai Creta",
            "language": "en"
        })
        assert resp.status_code == 200
        data = resp.json()["data"]
        assert len(data["recommended_vehicles"]) == 2
        models = [v["model"] for v in data["recommended_vehicles"]]
        assert "Nexon" in models
        assert "Creta" in models
        assert "Comparing" in data["response_text"]
        assert data["tool_executed"]["tool_name"] == "compare_vehicles_matrix"


@pytest.mark.asyncio
async def test_unsupported_vehicle_explicit_refusal():
    """
    Ensure the agent NEVER invents specs for vehicles not in inventory
    and explicitly states unavailability.
    """
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        sess_resp = await ac.post("/api/v1/voice/session", json={"language": "en"})
        session_id = sess_resp.json()["data"]["session_id"]

        resp = await ac.post("/api/v1/voice/text", json={
            "session_id": session_id,
            "text": "Tell me about the BMW 3 Series and its price",
            "language": "en"
        })
        assert resp.status_code == 200
        data = resp.json()["data"]
        # Must explicitly state it is not in verified inventory
        assert "not currently have" in data["response_text"].lower() or "not available" in data["response_text"].lower()
        # Must NOT attach arbitrary vehicle cards
        assert len(data["recommended_vehicles"]) == 0
        assert data["tool_executed"]["status"] == "not_in_inventory"


@pytest.mark.asyncio
async def test_multi_turn_context_resolution():
    """
    Ensure multi-turn conversation tracks the referent vehicle without contamination.
    """
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        sess_resp = await ac.post("/api/v1/voice/session", json={"language": "en"})
        session_id = sess_resp.json()["data"]["session_id"]

        # Turn 1: Inquire about XUV700
        t1 = await ac.post("/api/v1/voice/text", json={
            "session_id": session_id,
            "text": "Tell me about the Mahindra XUV700",
            "language": "en"
        })
        assert t1.status_code == 200
        assert t1.json()["data"]["recommended_vehicles"][0]["model"] == "XUV700"

        # Turn 2: Follow-up using pronoun "its boot space"
        t2 = await ac.post("/api/v1/voice/text", json={
            "session_id": session_id,
            "text": "What is its boot space?",
            "language": "en"
        })
        assert t2.status_code == 200
        data2 = t2.json()["data"]
        # Must resolve to XUV700 boot space: 450 litres
        assert "450" in data2["response_text"]
        assert data2["recommended_vehicles"][0]["model"] == "XUV700"

        # Turn 3: Follow-up on airbags
        t3 = await ac.post("/api/v1/voice/text", json={
            "session_id": session_id,
            "text": "How many airbags does it have?",
            "language": "en"
        })
        assert t3.status_code == 200
        data3 = t3.json()["data"]
        # XUV700 AX7 L has 7 airbags
        assert "7" in data3["response_text"]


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
        # recommended_vehicles should be empty for a general greeting
        assert len(data["recommended_vehicles"]) == 0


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
