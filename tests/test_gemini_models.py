from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.config import Settings, settings
from app.services.voice_service import voice_service


@pytest.mark.asyncio
async def test_live_transcription_tries_lite_first_and_recovers(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "offline-test")
    generate = AsyncMock(side_effect=[TimeoutError(), SimpleNamespace(text="Petrol automatic")])
    monkeypatch.setattr(voice_service, "gemini_client",
                        SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate))))
    monkeypatch.setattr(settings, "GEMINI_MODEL", "primary")
    monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODEL", "lite")
    transcript, _ = await voice_service.transcribe_audio(b"sample", "audio/wav", "en")
    assert transcript == "Petrol automatic"
    assert [call.kwargs["model"] for call in generate.await_args_list] == ["lite", "primary"]


def test_default_gemini_models_are_active_text_models():
    fresh = Settings(_env_file=None)
    assert fresh.GEMINI_MODEL == "gemini-3.8-flash"
    assert fresh.GEMINI_FALLBACK_MODEL == "gemini-3.5-flash-lite"
    diag = fresh.get_diagnostics()["services"]["gemini_llm"]
    assert diag["model"] == "gemini-3.8-flash"
    assert diag["fallback_model"] == "gemini-3.5-flash-lite"
    assert "api_key" not in diag


@pytest.mark.asyncio
async def test_generate_content_retries_and_falls_back_on_429(monkeypatch):
    calls = []

    async def fake_generate(**kwargs):
        calls.append(kwargs["model"])
        if kwargs["model"] == "gemini-3.8-flash":
            raise RuntimeError("429 RESOURCE_EXHAUSTED: rate limit exceeded")
        return SimpleNamespace(text="Fallback answer in natural spoken form.")

    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-3.8-flash")
    monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")
    monkeypatch.setattr(
        voice_service,
        "gemini_client",
        SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=fake_generate))),
    )
    # Speed up backoff in unit test
    sleeps = []

    async def fast_sleep(seconds):
        sleeps.append(seconds)

    monkeypatch.setattr("app.services.voice_service.asyncio.sleep", fast_sleep)

    result = await voice_service._generate_content(contents="Find automatic cars under 10 lakh")
    assert result.text == "Fallback answer in natural spoken form."
    assert calls == ["gemini-3.8-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite"]
    assert len(sleeps) == 2


@pytest.mark.asyncio
async def test_generate_content_does_not_retry_non_429_errors(monkeypatch):
    calls = []

    async def fake_generate(**kwargs):
        calls.append(kwargs["model"])
        raise ValueError("invalid request payload")

    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-3.8-flash")
    monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")
    monkeypatch.setattr(
        voice_service,
        "gemini_client",
        SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=fake_generate))),
    )

    with pytest.raises(ValueError):
        await voice_service._generate_content(contents="hello")
    assert calls == ["gemini-3.8-flash"]


@pytest.mark.asyncio
async def test_generate_content_falls_back_immediately_on_503_or_timeout(monkeypatch):
    calls = []

    async def fake_generate(**kwargs):
        calls.append(kwargs["model"])
        if kwargs["model"] == "gemini-3.8-flash":
            raise RuntimeError("503 UNAVAILABLE: high demand")
        return SimpleNamespace(text="Fast lite fallback.")

    async def fast_sleep(_seconds):
        return None

    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-3.8-flash")
    monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")
    monkeypatch.setattr("app.services.voice_service.asyncio.sleep", fast_sleep)
    monkeypatch.setattr(
        voice_service,
        "gemini_client",
        SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=fake_generate))),
    )

    result = await voice_service._generate_content(contents="Compare Nexon and Brezza")
    assert result.text == "Fast lite fallback."
    assert calls == ["gemini-3.8-flash", "gemini-3.5-flash-lite"]


@pytest.mark.asyncio
async def test_automotive_fact_lookup_uses_primary_model_with_google_search(monkeypatch):
    response = SimpleNamespace(
        text="The Nexon EV claims around 489 kilometers per charge.",
        candidates=[SimpleNamespace(grounding_metadata=SimpleNamespace(grounding_chunks=[object()]))],
    )
    generate = AsyncMock(return_value=response)
    monkeypatch.setattr(settings, "GEMINI_MODEL", "gemini-3.8-flash")
    monkeypatch.setattr(
        voice_service,
        "gemini_client",
        SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate))),
    )

    answer = await voice_service.answer_automotive_fact("What is the Nexon EV range?", ml=False)
    assert answer == response.text
    assert generate.await_args.kwargs["model"] == "gemini-3.8-flash"
    assert generate.await_args.kwargs["config"].tools[0].google_search is not None
    assert "Google Search" in generate.await_args.kwargs["config"].system_instruction
