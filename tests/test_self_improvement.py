from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.config import settings
from app.models.self_improvement import InteractionTrace, PromptVersion, ReflectiveLesson
from app.services.self_improvement import (
    evaluateInteraction,
    format_guardrails_block,
    get_active_guardrails,
    optimizePromptFromLogs,
    rollback_prompt_version,
    run_frozen_sanity_checks,
)
from app.services.voice_service import voice_service


@pytest.mark.asyncio
async def test_trace_score_reflect_injects_guardrails_into_next_prompt(test_db):
    dealer = "si-test-dealer-1"
    try:
        trace = InteractionTrace(
            dealership_id=dealer,
            session_id="sess-fail-1",
            source="voice",
            language="en",
            user_input="Find an automatic SUV under 10 lakh rupees",
            assistant_text="Try the Hyundai Creta at ₹13.20 lakh ex-showroom.",
            spoken_text="Try the Hyundai Creta at Rs 1320000 ex-showroom.",
            tool_calls_json=[],
            used_web_search=False,
            budget_max_inr=1_000_000.0,
            latency_ms=420.0,
            interrupt_events_json=["echo_suppressed"],
        )
        test_db.add(trace)
        await test_db.commit()
        await test_db.refresh(trace)

        result = await evaluateInteraction(
            test_db,
            trace,
            previous_assistant_texts=["Try the Hyundai Creta at ₹13.20 lakh ex-showroom."],
            use_critic=False,
        )
        tags = set(result["failure_tags"])
        assert "missing_web_search" in tags
        assert "raw_tts_currency_or_number" in tags
        assert "budget_exceeded" in tags
        assert "echo_or_response_loop" in tags
        assert result["scores"]["deterministic"]["used_web_search"] is False
        assert result["scores"]["deterministic"]["tts_cleanliness"] is False
        assert result["scores"]["deterministic"]["budget_respected"] is False
        assert result["scores"]["deterministic"]["loop_detected"] is True

        lessons = await get_active_guardrails(test_db, dealership_id=dealer, limit=5)
        assert len(lessons) == 4
        block = format_guardrails_block(lessons)
        assert "# Learned Guardrails (From Past Sessions)" in block
        assert "web_search" in block
        assert "tts_format" in block

        # Confirm VoiceService injects the learned guardrails into future session prompts
        assert "# Learned Guardrails (From Past Sessions)" in voice_service.get_learned_guardrails_block()
        injected = voice_service._with_guardrails("Base AWY advisor prompt.")
        assert injected.startswith("Base AWY advisor prompt.")
        assert "# Learned Guardrails (From Past Sessions)" in injected
    finally:
        voice_service.set_learned_guardrails_block("")


@pytest.mark.asyncio
async def test_critic_scores_below_7_persist_actionable_lesson(test_db, monkeypatch):
    dealer = "si-test-dealer-2"
    try:
        critic_json = (
            '{"scores":{"persuasiveness":5,"brevity_voice_pacing":6,"qualification_efficiency":8},'
            '"failure_tags":["weak_sales_pitch"],'
            '"actionable_lesson":"Lead with one top pick tied to the buyer commute and ask an EMI follow-up."}'
        )
        fake_generate = AsyncMock(return_value=SimpleNamespace(text=critic_json))
        monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-key")
        monkeypatch.setattr(settings, "GEMINI_FALLBACK_MODEL", "gemini-3.5-flash-lite")
        monkeypatch.setattr(
            voice_service,
            "gemini_client",
            SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=fake_generate))),
        )

        trace = InteractionTrace(
            dealership_id=dealer,
            session_id="sess-critic-1",
            source="voice",
            language="en",
            user_input="Automatic car under 12 lakh",
            assistant_text="Here is a spec sheet list.",
            spoken_text="Here is a spec sheet list.",
            used_web_search=True,
            budget_max_inr=1_200_000.0,
        )
        test_db.add(trace)
        await test_db.commit()
        await test_db.refresh(trace)

        result = await evaluateInteraction(test_db, trace, use_critic=True, auto_optimize_threshold=99)
        assert fake_generate.await_args.kwargs["model"] == "gemini-3.5-flash-lite"
        assert result["scores"]["critic_status"] == "ok"
        assert result["scores"]["qualitative"]["persuasiveness"] == 5.0
        assert "low_persuasiveness" in result["failure_tags"]
        assert "verbose_voice_pacing" in result["failure_tags"]
        assert any("commute" in l["lesson_text"] for l in result["lessons_saved"])
    finally:
        voice_service.set_learned_guardrails_block("")


@pytest.mark.asyncio
async def test_optimizer_promotes_versioned_patch_and_rolls_back_cleanly(test_db, monkeypatch):
    dealer = "si-test-dealer-3"
    try:
        # Simulate a recurring failure seen 3 times
        test_db.add(
            ReflectiveLesson(
                dealership_id=dealer,
                category="web_search",
                failure_tag="missing_web_search",
                lesson_text="Run live web search before citing any vehicle price.",
                occurrence_count=3,
                active=True,
            )
        )
        await test_db.commit()

        # Disable Gemini so optimizer deterministically applies lesson patch
        monkeypatch.setattr(voice_service, "gemini_client", None)

        opt = await optimizePromptFromLogs(
            test_db,
            dealership_id=dealer,
            failure_tag="missing_web_search",
            min_occurrences=3,
        )
        assert opt["promoted"] is True
        assert opt["version_tag"] == "v1.1"
        assert opt["rollback_to"] == "v1.0"
        assert opt["sanity_checks"]["passed"] is True
        assert "missing_web_search" in (voice_service._active_prompt_override or "")

        # Roll back to v1.0 rollback pointer
        reverted = await rollback_prompt_version(test_db, dealership_id=dealer)
        assert reverted is not None
        assert reverted.version_tag == "v1.0"
        assert reverted.status == "active"

        # Regression check: unsafe prompt missing required rules must fail sanity checks
        bad_sanity = run_frozen_sanity_checks("Be a generic chatbot with no rules.")
        assert bad_sanity["passed"] is False
        assert bad_sanity["checks"]["requires_web_search"] is False
        assert bad_sanity["checks"]["enforces_spoken_numbers"] is False
    finally:
        voice_service.set_active_prompt_override(None)


@pytest.mark.asyncio
async def test_self_improvement_endpoints_require_staff_auth(client):
    assert (await client.get("/api/v1/operations/self-improvement/traces")).status_code == 401
    assert (await client.get("/api/v1/operations/self-improvement/lessons")).status_code == 401
    assert (await client.get("/api/v1/operations/self-improvement/prompts")).status_code == 401
    assert (
        await client.post("/api/v1/operations/self-improvement/optimize", json={})
    ).status_code == 401
