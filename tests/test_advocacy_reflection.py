import uuid

import pytest
from sqlalchemy import text as sa_text

from app.services.advocacy_reflection import (
    SelfMemState,
    UCBSkillLibrary,
    VERIFIED_FALLBACK_MESSAGE,
    build_advocacy_system_prompt,
    build_trajectory_record,
    run_grounding_critic,
    run_online_reflection_loop,
)
from app.services.sentence_aggregator import SentenceAggregator


def test_sentence_aggregator_protects_prosody_abbreviations_and_barge_in():
    agg = SentenceAggregator(min_chars=10, jitter_high=False)
    chunks = agg.aggregate(
        "### Top Pick 🚗\n- The V.I.N. is verified with a 2.5L engine at Rs 500000. Yes! It fits your daily commute."
    )
    assert chunks
    for c in chunks:
        assert len(c) >= 10
        assert "###" not in c
        assert "🚗" not in c
        assert "V.I.N." not in c
    joined = " ".join(chunks)
    assert "VIN" in joined
    assert "2.5L" in joined
    assert "5 lakh rupees" in joined

    # Barge-in purge drops queued incomplete buffer immediately
    agg.feed("Wait let me check that price for ")
    agg.purge()
    assert agg.flush() == []


def test_sentence_aggregator_lowers_flush_threshold_when_jitter_high():
    agg = SentenceAggregator(min_chars=10, jitter_high=True, jitter_flush_chars=20)
    ready = agg.feed("Since you want city comfort, ")
    assert ready == ["Since you want city comfort,"]


def test_ucb_skill_library_and_selfmem_actions(tmp_path):
    store = tmp_path / "skills.json"
    lib = UCBSkillLibrary(store_path=store)
    selected = lib.select_skill()
    assert selected["skill_id"].startswith("skill_")
    updated = lib.record_outcome(selected["skill_id"], won=True)
    assert updated is not None
    assert updated["pulls"] == 2
    assert updated["wins"] == 2

    reloaded = UCBSkillLibrary(store_path=store)
    match = next(s for s in reloaded.snapshot() if s["skill_id"] == selected["skill_id"])
    assert match["pulls"] == 2

    mem = SelfMemState(max_slots=3)
    state, actions = mem.update(
        {"budget": 1000000, "city": "Kochi", "color": "white"},
        {"extra_note": "family", "fuel_type": "petrol"},
        turn_count=6,
    )
    assert "write" in actions
    assert "compress" in actions
    assert "prune" in actions
    assert len(state) <= 3


@pytest.mark.asyncio
async def test_grounding_critic_and_reflection_loop_against_sql_catalog(test_db):
    # Create local vehicles/variants tables in memory SQLite to test real SQL grounding
    await test_db.execute(
        sa_text(
            "CREATE TABLE vehicles (id TEXT PRIMARY KEY, make TEXT, model TEXT)"
        )
    )
    await test_db.execute(
        sa_text(
            "CREATE TABLE variants (id TEXT PRIMARY KEY, vehicle_id TEXT, name TEXT)"
        )
    )
    vid = str(uuid.uuid4())
    await test_db.execute(
        sa_text("INSERT INTO vehicles (id, make, model) VALUES (:id, :make, :model)"),
        {"id": vid, "make": "Hyundai", "model": "Exter"},
    )
    await test_db.execute(
        sa_text("INSERT INTO variants (id, vehicle_id, name) VALUES (:id, :vid, :name)"),
        {"id": str(uuid.uuid4()), "vid": vid, "name": "SX AMT"},
    )
    await test_db.commit()

    # Verified SQL car passes
    ok = await run_grounding_critic(
        test_db, "The Hyundai Exter fits your budget cleanly and feels easy in traffic."
    )
    assert ok["pass"] is True
    assert ok["failed_entities"] == []
    assert ok["prosody_intelligibility_check"] == "clear"

    # Unverified hallucinated vehicle fails critic
    bad = await run_grounding_critic(
        test_db, "The Phantom X model is in stock today at our showroom."
    )
    assert bad["pass"] is False
    assert "phantom" in bad["failed_entities"]

    # Reviser fixes draft on iteration 1
    async def fix_once(_draft, _verdict):
        return "The Hyundai Exter fits your daily commute comfortably."

    fixed_text, meta = await run_online_reflection_loop(
        db=test_db,
        initial_draft="The Phantom X model is in stock today.",
        reviser_fn=fix_once,
        max_iterations=2,
    )
    assert fixed_text == "The Hyundai Exter fits your daily commute comfortably."
    assert meta["critic_iterations"] == 1
    assert meta["used_fallback"] is False

    # Stubborn unverified reviser hits max N = 2 and emits exact verified fallback
    async def never_grounded(_draft, _verdict):
        return "The Phantom X model is definitely verified."

    fallback_text, fb_meta = await run_online_reflection_loop(
        db=test_db,
        initial_draft="The Phantom X model is great.",
        reviser_fn=never_grounded,
        max_iterations=2,
    )
    assert fallback_text == VERIFIED_FALLBACK_MESSAGE
    assert fb_meta["critic_iterations"] == 2
    assert fb_meta["used_fallback"] is True


def test_prompt_builder_and_trajectory_schema():
    prompt = build_advocacy_system_prompt(
        skill={"skill_id": "skill_emi_clarity", "win_rate": 0.75, "strategy": "Explain EMI simply."},
        erl_heuristics=["Never skip web search before pricing."],
        selfmem_state={"budget": 1200000},
        db_query_results="Hyundai Exter SX AMT",
        jitter_high=True,
    )
    assert "skill_emi_clarity" in prompt
    assert "0.75" in prompt
    assert "Never skip web search before pricing." in prompt
    assert "Network Jitter Flag: true" in prompt

    traj = build_trajectory_record(
        stt_transcript="Compare Exter and Nexon",
        vad_barge_in_events=[],
        ucb_skill_id="skill_side_by_side_compare",
        erl_heuristics_used=["h1"],
        critic_iterations=1,
        critic_failures=[],
        selfmem_actions=["write"],
        customer_advocacy_outcome="comparison_completed",
    )
    assert set(traj.keys()) == {
        "stt_transcript",
        "vad_barge_in_events",
        "ucb_skill_id",
        "erl_heuristics_used",
        "critic_iterations",
        "critic_failures",
        "selfmem_actions",
        "customer_advocacy_outcome",
    }
    assert traj["customer_advocacy_outcome"] == "comparison_completed"
