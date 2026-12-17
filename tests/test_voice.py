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
        assert "recommended_vehicles" not in data
        assert "budget" in data["response_text"]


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
            "text": "I need an SUV",
            "language": "en",
        })
        assert r1.status_code == 200
        assert "budget" in r1.json()["data"]["response_text"]

        r2 = await ac.post("/api/v1/voice/text", json={
            "session_id": s2,
            "text": "Hello",
            "language": "en",
        })
        assert r2.status_code == 200
        assert "kind of vehicle" in r2.json()["data"]["response_text"]


@pytest.mark.asyncio
async def test_elevenlabs_network_failure_graceful_fallback(monkeypatch):
    from app.services.elevenlabs_service import elevenlabs_service

    monkeypatch.setattr(elevenlabs_service, "is_configured", lambda: True)

    async def _fail_tts(*args, **kwargs):
        return None, "audio/mpeg", 42.0, "network_error", "Provider unavailable."

    monkeypatch.setattr(elevenlabs_service, "synthesize_speech_detailed", _fail_tts)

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
        assert data["provider_status"] == "network_error"
        assert data["audio_base64"] is None
        assert len(data["response_text"]) > 0


def test_websocket_interrupt_and_chunked_audio(monkeypatch):
    from app.services.elevenlabs_service import elevenlabs_service

    monkeypatch.setattr(elevenlabs_service, "is_configured", lambda: True)

    async def _mock_tts(text, **kwargs):
        yield b"ID3MOCKAUDIOBYTES"

    monkeypatch.setattr(elevenlabs_service, "stream_audio", _mock_tts)

    client = TestClient(app)
    session = client.post("/api/v1/voice/session", json={"language": "en"}).json()["data"]
    with client.websocket_connect(session["websocket_url"]) as socket:
        assert socket.receive_json()["state"] == "listening"

        socket.send_json({"type": "text_input", "text": "I need an automatic SUV"})
        seen_audio = False
        for _ in range(15):
            msg = socket.receive_json()
            assert msg.get("type") != "vehicle_cards"
            assert msg.get("state") != "searching_vehicles"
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


@pytest.mark.asyncio
async def test_configured_voice_provider_contracts(monkeypatch):
    import httpx
    from app.core.config import settings

    monkeypatch.setattr(settings, "ELEVENLABS_API_KEY", "test-key")
    monkeypatch.setattr(settings, "ELEVENLABS_AGENT_ID", "test-agent")
    monkeypatch.setattr(settings, "ELEVENLABS_VOICE_ID", "test-voice")

    def provider(req):
        assert req.headers["xi-api-key"] == "test-key"
        path = req.url.path
        if path.endswith("/text-to-speech/test-voice/stream"):
            return httpx.Response(200, content=b"ID3-test", headers={"Content-Type": "audio/mpeg"})
        if path.endswith("/models"):
            return httpx.Response(200, json=[{"model_id": settings.ELEVENLABS_MODEL_ID, "can_do_text_to_speech": True}])
        if path.endswith("/voices/test-voice"):
            return httpx.Response(200, json={"voice_id": "test-voice", "name": "Custom"})
        if path.endswith("/user/subscription"):
            return httpx.Response(200, json={"character_count": 10, "character_limit": 20})
        if path.endswith("/convai/agents/test-agent"):
            return httpx.Response(200, json={"conversation_config": {"tts": {"voice_id": "test-voice"}}})
        assert req.url.params["agent_id"] == "test-agent"
        if path.endswith("/conversation/token"):
            return httpx.Response(200, json={"token": "ephemeral-token"})
        assert path.endswith("/conversation/get-signed-url")
        return httpx.Response(200, json={"signed_url": "wss://example.invalid/session"})

    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: AsyncClient(transport=httpx.MockTransport(provider), **kw))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        tts = (await client.post("/api/v1/voice/elevenlabs/tts", json={"text": "നമസ്കാരം"})).json()["data"]
        assert tts["provider_status"] == "ok"
        assert base64.b64decode(tts["audio_base64"]) == b"ID3-test"
        session = (await client.post("/api/v1/voice/elevenlabs/session")).json()["data"]
        assert session["conversation_token"] == "ephemeral-token"
        assert session["signed_url"] == "wss://example.invalid/session"
        diagnostics = (await client.get("/api/v1/voice/elevenlabs/verify")).json()["data"]
        assert diagnostics["ready_for_tts"] and diagnostics["ready_for_agent_sdk"]
        assert "ephemeral-token" not in str(diagnostics)
        assert diagnostics["voice_status"] == "ok"


@pytest.mark.asyncio
async def test_recorded_malayalam_transcription(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock
    from app.core.config import settings

    audio_bytes = b"RIFF" + bytes(512)
    generate = AsyncMock(side_effect=[SimpleNamespace(text="നമസ്കാരം"), SimpleNamespace(text="__EMPTY__")])
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(voice_service, "gemini_client", SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate))))
    payload = {"audio_base64": base64.b64encode(audio_bytes).decode(), "mime_type": "audio/wav", "language": "ml"}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        for transcript in ("നമസ്കാരം", ""):
            response = await client.post("/api/v1/voice/transcribe", json=payload)
            assert response.status_code == 200
            assert response.json()["data"]["transcript"] == transcript
        part, instruction = generate.await_args.kwargs["contents"]
        assert part.inline_data.data == audio_bytes
        assert part.inline_data.mime_type == "audio/wav"
        assert "Malayalam" in instruction
        monkeypatch.setattr(voice_service, "gemini_client", None)
        assert (await client.post("/api/v1/voice/transcribe", json=payload)).status_code == 503


@pytest.mark.asyncio
async def test_tts_rejects_non_audio_provider_success(monkeypatch):
    import httpx
    from app.core.config import settings

    monkeypatch.setattr(settings, "ELEVENLABS_API_KEY", "test-key")
    monkeypatch.setattr(settings, "ELEVENLABS_VOICE_ID", "test-voice")
    transport = httpx.MockTransport(lambda request: httpx.Response(200, json={"status": "unexpected"}))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: AsyncClient(transport=transport, **kw))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/api/v1/voice/elevenlabs/tts", json={"text": "Hello"})
    assert response.status_code == 200
    assert response.json()["data"]["audio_base64"] is None
    assert response.json()["data"]["provider_status"] == "invalid_audio"


@pytest.mark.asyncio
async def test_transcription_rejects_unsupported_format_and_reports_timeout(monkeypatch):
    from unittest.mock import AsyncMock

    transcribe = AsyncMock(side_effect=TimeoutError)
    monkeypatch.setattr(voice_service, "transcribe_audio", transcribe)
    payload = {"audio_base64": base64.b64encode(bytes(512)).decode(), "mime_type": "text/plain"}
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        unsupported = await client.post("/api/v1/voice/transcribe", json=payload)
        assert unsupported.status_code == 415
        transcribe.assert_not_awaited()
        payload["mime_type"] = "audio/webm;codecs=opus"
        timeout = await client.post("/api/v1/voice/transcribe", json=payload)
        assert timeout.status_code == 504
        transcribe.assert_awaited_once()


@pytest.mark.asyncio
async def test_live_stream_locks_voice_across_connections(monkeypatch):
    import json
    from contextlib import asynccontextmanager
    from importlib import import_module
    from app.core.config import settings

    module = import_module("app.services.elevenlabs_service")
    svc = module.elevenlabs_service
    monkeypatch.setattr(settings, "ELEVENLABS_API_KEY", "unit-test-secret")
    monkeypatch.setattr(settings, "ELEVENLABS_VOICE_ID", "only-voice")
    frames = []

    class Socket:
        async def send(self, data):
            frames.append(json.loads(data))

        async def recv(self):
            return json.dumps({"audio": "AQI=", "isFinal": True})

    @asynccontextmanager
    async def connect(url, additional_headers, **kwargs):
        assert url.endswith("/only-voice/stream-input?model_id=eleven_multilingual_v2&output_format=pcm_24000")
        assert additional_headers["xi-api-key"] == "unit-test-secret"
        yield Socket()

    monkeypatch.setattr(module, "connect", connect)
    for text in ("Which vehicle?", "What budget?", "Full payment or EMI?"):
        assert [chunk async for chunk in svc.stream_audio(text, pcm=True)] == [b"\x01\x02"]
        assert frames[-3]["voice_settings"] == {
            "stability": .45, "similarity_boost": .85, "style": .2,
            "use_speaker_boost": True, "speed": 1.0
        }
        assert frames[-2] == {"text": text + " ", "flush": True}
        assert frames[-1] == {"text": ""}
    for override in ({"voice_id": "other"}, {"model_id": "other"}):
        audio, _, _, code, _ = await svc.synthesize_speech_detailed("Hello", **override)
        assert audio is None and code == "override_forbidden"

    async def denied(self):
        return json.dumps({"error": "permission_denied", "message": "Denied unit-test-secret"})

    monkeypatch.setattr(Socket, "recv", denied)
    with pytest.raises(module.SpeechError, match="permission_denied") as exc:
        await anext(svc.stream_audio("Hello", pcm=True))
    assert "unit-test-secret" not in str(exc.value)


@pytest.mark.asyncio
async def test_agent_refuses_different_or_overridable_voice(monkeypatch):
    from app.services.elevenlabs_service import elevenlabs_service as svc
    from app.core.config import settings

    monkeypatch.setattr(settings, "ELEVENLABS_VOICE_ID", "configured")
    monkeypatch.setattr(settings, "ELEVENLABS_AGENT_ID", "test-agent")
    tts = {"voice_id": "other"}
    override = {"voice_id": True}

    async def agent(path):
        return {"conversation_config": {"tts": tts}, "platform_settings": {
            "overrides": {"conversation_config_override": {"tts": override}}}}

    monkeypatch.setattr(svc, "_get", agent)
    assert await svc.check_agent() == "agent_voice_mismatch"
    tts["voice_id"] = "configured"
    assert await svc.check_agent() == "agent_voice_override_enabled"
    override["voice_id"] = False
    assert await svc.check_agent() == "ok"


@pytest.mark.asyncio
async def test_name_mismatch_blocks_stream_before_synthesis(monkeypatch):
    from app.core.config import settings
    from app.services.elevenlabs_service import ElevenLabsService, SpeechError

    service = ElevenLabsService()
    monkeypatch.setattr(settings, "ELEVENLABS_API_KEY", "test-key")
    monkeypatch.setattr(settings, "ELEVENLABS_VOICE_ID", "configured")
    monkeypatch.setattr(settings, "ELEVENLABS_VOICE_NAME", "Expected")
    requests = []

    async def metadata(path):
        requests.append(path)
        return {"voice_id": "configured", "name": "Different" if len(requests) == 1 else "Expected"}

    monkeypatch.setattr(service, "_get", metadata)
    with pytest.raises(SpeechError, match="voice name"):
        await anext(service.stream_audio("Hello"))
    await service.verify_identity()
    await service.verify_identity()
    assert requests == ["voices/configured", "voices/configured"]


def test_production_voice_origins(monkeypatch):
    from starlette.websockets import WebSocketDisconnect
    from app.core.config import settings

    origin = "https://awy.example.com"
    monkeypatch.setattr(settings, "APP_ENV", "production")
    monkeypatch.setattr(settings, "ALLOWED_ORIGINS", origin)
    client = TestClient(app)
    path = "/api/v1/voice/stream/origin-test"
    with client.websocket_connect(path, headers={"Origin": origin}) as socket:
        assert socket.receive_json()["state"] == "listening"
    for headers in ({}, {"Origin": origin + ".invalid"}):
        with pytest.raises(WebSocketDisconnect) as closed:
            with client.websocket_connect(path, headers=headers):
                pytest.fail("Unexpected origin accepted")
        assert closed.value.code == 1008
