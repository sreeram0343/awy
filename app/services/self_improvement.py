"""Grounded self-improving feedback loop (Trace -> Score -> Reflect -> Optimize).

Captures non-blocking interaction traces after chat/voice turns, scores them with
deterministic hard rules plus a Gemini 3.5 Flash-Lite critic, saves recurring lessons
in a Reflexion memory buffer injected into future prompts, and proposes bounded,
versioned prompt patches gated by frozen sanity checks with instant rollback.
"""
from __future__ import annotations

import asyncio
import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.logging import logger
from app.db.session import AsyncSessionLocal
from app.models.self_improvement import (
    InteractionTrace,
    PromptVersion,
    ReflectiveLesson,
)
from app.services.tts_formatter import format_for_tts

DEFAULT_DEALERSHIP_ID = "apex-kerala-01"

BASELINE_VOICE_ADVISOR_PROMPT = (
    "You are a sharp, trustworthy Car Buying Advisor for AWY operating on a strict 3-phase workflow:\n"
    "- Phase 1 (Quick Qualification): Max 1-2 turns to collect budget, payment method (cash vs. loan/EMI), "
    "and core preference; once budget plus at least one core preference are known, move immediately to Phase 2.\n"
    "- Phase 2 (Mandatory Web Research & Hard Filtering): You may ONLY recommend vehicles from retrieved verified "
    "web search results. NEVER invent cars, trims, specs, or prices from memory. Ensure exact trim and transmission "
    "match the buyer's request and stay strictly within the buyer's stated budget.\n"
    "- Phase 3 (Consultative Sales Persuasion & Zero-Match Fallback): Pitch 1 top pick (and optionally 1 runner-up), "
    "connect features to the buyer's stated need, cite one standout real-world strength from search results, address "
    "one candid trade-off upfront, and close with one concise buying-forward question. Keep any over-budget model "
    "strictly in a separate 'Slightly Over Budget' note.\n"
    "SPOKEN-TEXT FORMATTING RULE: NEVER output currency symbols (₹, Rs, Rs., INR) or raw unformatted numbers "
    "(500000, 1200000). Write Indian currency in natural spoken form ('5 lakh rupees', '8.5 lakh rupees', "
    "'12 thousand rupees'), write 'kilometers per liter' instead of 'kmpl', and avoid slashes or markdown dumps."
)

_RAW_CURRENCY_RE = re.compile(r"₹|\bRs\.?\b|\bINR\b", re.IGNORECASE)
_RAW_FIVE_PLUS_DIGITS_RE = re.compile(r"\b\d{5,}\b")
_CAR_BRAND_OR_MODEL_RE = re.compile(
    r"\b(?:hyundai|tata|maruti|suzuki|mahindra|kia|toyota|honda|skoda|volkswagen|mg|nissan|renault|"
    r"exter|nexon|brezza|creta|baleno|swift|punch|venue|sonet|fronx|elevate|innova|fortuner|city|amaze|i20|ignis)\b",
    re.IGNORECASE,
)
_PRICE_CLAIM_RE = re.compile(
    r"(?:₹|\bRs\.?\s*|\bINR\s*)?(\d+(?:,\d+)*(?:\.\d+)?)\s*(crores?|lakhs?|lacs?)\b|"
    r"(?:₹|\bRs\.?\s*|\bINR\s*)(\d{1,3}(?:,\d{2,3})+|\d{5,8})(?:\.\d+)?",
    re.IGNORECASE,
)

TAG_TO_CATEGORY: Dict[str, str] = {
    "missing_web_search": "web_search",
    "ungrounded_claim": "web_search",
    "raw_tts_currency_or_number": "tts_format",
    "tts_format": "tts_format",
    "echo_or_response_loop": "turn_taking",
    "loop_detected": "turn_taking",
    "budget_exceeded": "budget_filter",
    "budget_filter": "budget_filter",
    "weak_sales_pitch": "sales_pitch",
    "low_persuasiveness": "sales_pitch",
    "verbose_voice_pacing": "turn_taking",
    "poor_qualification_efficiency": "turn_taking",
}

DEFAULT_LESSONS: Dict[str, Tuple[str, str]] = {
    "missing_web_search": (
        "web_search",
        "Always execute live web search before naming or pricing any specific vehicle.",
    ),
    "raw_tts_currency_or_number": (
        "tts_format",
        "Never send ₹, Rs, INR, or raw 5+ digit numbers to TTS; write spoken forms like '5 lakh rupees'.",
    ),
    "echo_or_response_loop": (
        "turn_taking",
        "Do not repeat the prior response or reply to echoed speaker audio; suppress duplicate turns cleanly.",
    ),
    "budget_exceeded": (
        "budget_filter",
        "Keep primary recommendations strictly at or under the user's stated budget; place higher trims only under Slightly Over Budget.",
    ),
    "low_persuasiveness": (
        "sales_pitch",
        "Tie each vehicle feature to the buyer's personal need, include one candid trade-off, and close with one clear next-step question.",
    ),
    "verbose_voice_pacing": (
        "turn_taking",
        "Keep live spoken turns concise (1 to 3 crisp sentences) instead of reading long spec sheets.",
    ),
    "poor_qualification_efficiency": (
        "turn_taking",
        "Stop asking qualification questions as soon as budget plus one core preference are known and move straight to web search.",
    ),
}


def _extract_primary_prices_inr(text: str) -> List[float]:
    """Extract primary recommendation prices while ignoring 'Slightly Over Budget' notes."""
    primary_part = re.split(r"slightly\s+over\s+budget", text, maxsplit=1, flags=re.IGNORECASE)[0]
    prices: List[float] = []
    for match in _PRICE_CLAIM_RE.finditer(primary_part):
        if match.group(1) and match.group(2):
            num = float(match.group(1).replace(",", ""))
            unit = match.group(2).lower()
            mult = 10_000_000.0 if unit.startswith("crore") else 100_000.0
            prices.append(num * mult)
        elif match.group(3):
            raw = float(match.group(3).replace(",", ""))
            if raw >= 100_000.0:  # ignore EMI / down payment small values
                prices.append(raw)
    return prices


def run_deterministic_checks(
    *,
    user_input: str,
    assistant_text: str,
    spoken_text: str,
    used_web_search: bool,
    budget_max_inr: Optional[float],
    interrupt_events: Optional[List[str]] = None,
    previous_assistant_texts: Optional[List[str]] = None,
) -> Tuple[Dict[str, bool], List[str]]:
    """Evaluate hard deterministic rules on a completed interaction trace."""
    events = [str(e).lower() for e in (interrupt_events or [])]
    prev_texts = [t.strip().lower() for t in (previous_assistant_texts or []) if t.strip()]
    failure_tags: List[str] = []

    names_or_prices_car = bool(_CAR_BRAND_OR_MODEL_RE.search(assistant_text)) and (
        bool(_PRICE_CLAIM_RE.search(assistant_text)) or "lakh" in assistant_text.lower() or "crore" in assistant_text.lower()
    )
    web_search_ok = True
    if names_or_prices_car and not used_web_search:
        web_search_ok = False
        failure_tags.append("missing_web_search")

    tts_target = spoken_text if spoken_text is not None else ""
    tts_clean_ok = not bool(_RAW_CURRENCY_RE.search(tts_target)) and not bool(_RAW_FIVE_PLUS_DIGITS_RE.search(tts_target))
    if not tts_clean_ok:
        failure_tags.append("raw_tts_currency_or_number")

    curr_norm = re.sub(r"\s+", " ", assistant_text.strip().lower())
    repeated = bool(curr_norm) and any(
        curr_norm == re.sub(r"\s+", " ", p)
        for p in prev_texts[-3:]
    )
    has_loop_event = any("echo" in e or "loop" in e for e in events)
    loop_detected = repeated or has_loop_event
    if loop_detected:
        failure_tags.append("echo_or_response_loop")

    budget_ok = True
    if budget_max_inr is not None and budget_max_inr > 0:
        extracted = _extract_primary_prices_inr(assistant_text)
        # Flag any primary car price strictly exceeding the stated budget (allow tiny 1% rounding tolerance)
        if any(p > budget_max_inr * 1.01 for p in extracted):
            budget_ok = False
            failure_tags.append("budget_exceeded")

    checks = {
        "used_web_search": web_search_ok,
        "tts_cleanliness": tts_clean_ok,
        "loop_detected": loop_detected,
        "budget_respected": budget_ok,
    }
    return checks, failure_tags


async def evaluate_with_critic(
    *,
    user_input: str,
    assistant_text: str,
    used_web_search: bool,
    budget_max_inr: Optional[float],
) -> Optional[Dict[str, Any]]:
    """Run separate qualitative critic call on gemini-3.5-flash-lite. Returns None if unavailable."""
    from app.services.voice_service import voice_service

    if not voice_service.gemini_client or not settings.GEMINI_API_KEY:
        return None
    try:
        from google.genai import types as genai_types
    except ImportError:
        return None

    critic_model = (settings.GEMINI_FALLBACK_MODEL or "gemini-3.5-flash-lite").strip()
    prompt = (
        f"User input: {user_input}\n"
        f"Used web search: {used_web_search}\n"
        f"Stated budget (INR): {budget_max_inr if budget_max_inr else 'none'}\n"
        f"Assistant response: {assistant_text}\n\n"
        "Score the assistant response from 1 to 10 on:\n"
        "- persuasiveness (tied features to user needs + candid trade-off + buying-forward close)\n"
        "- brevity_voice_pacing (1-3 crisp spoken sentences suitable for voice)\n"
        "- qualification_efficiency (stopped asking redundant questions once budget + 1 core preference were clear)\n"
        "Respond ONLY with valid JSON: "
        '{"scores":{"persuasiveness":8,"brevity_voice_pacing":8,"qualification_efficiency":8},'
        '"failure_tags":[],"actionable_lesson":""}'
    )
    try:
        res = await asyncio.wait_for(
            voice_service.gemini_client.aio.models.generate_content(
                model=critic_model,
                contents=prompt,
                config=genai_types.GenerateContentConfig(
                    temperature=0.0,
                    max_output_tokens=240,
                    response_mime_type="application/json",
                ),
            ),
            timeout=10.0,
        )
        raw = (res.text or "").strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE | re.DOTALL).strip()
        parsed = json.loads(raw)
        if not isinstance(parsed, dict) or not isinstance(parsed.get("scores"), dict):
            return None
        return parsed
    except Exception as exc:
        logger.warning("self_improvement.critic_unavailable model=%s kind=%s", critic_model, type(exc).__name__)
        return None


def _lesson_category(tag: str) -> str:
    if tag in TAG_TO_CATEGORY:
        return TAG_TO_CATEGORY[tag]
    low = tag.lower()
    if "search" in low or "ground" in low:
        return "web_search"
    if "tts" in low or "currency" in low or "number" in low:
        return "tts_format"
    if "budget" in low or "price" in low:
        return "budget_filter"
    if "loop" in low or "echo" in low or "pace" in low or "brief" in low or "qualif" in low:
        return "turn_taking"
    return "sales_pitch"


async def upsert_reflective_lesson(
    db: AsyncSession,
    *,
    dealership_id: str,
    failure_tag: str,
    lesson_text: str,
    trace_id: Optional[uuid.UUID] = None,
) -> ReflectiveLesson:
    """Insert or increment recurrence count for a reflective lesson."""
    existing = await db.scalar(
        select(ReflectiveLesson).where(
            ReflectiveLesson.dealership_id == dealership_id,
            ReflectiveLesson.failure_tag == failure_tag,
            ReflectiveLesson.active.is_(True),
        )
    )
    if existing:
        existing.occurrence_count += 1
        existing.lesson_text = lesson_text.strip() or existing.lesson_text
        existing.last_trace_id = trace_id
        existing.updated_at = datetime.now(timezone.utc)
        await db.flush()
        return existing

    category = _lesson_category(failure_tag)
    lesson = ReflectiveLesson(
        dealership_id=dealership_id,
        category=category,
        failure_tag=failure_tag,
        lesson_text=lesson_text.strip(),
        occurrence_count=1,
        active=True,
        last_trace_id=trace_id,
    )
    db.add(lesson)
    await db.flush()
    return lesson


def format_guardrails_block(lessons: List[ReflectiveLesson]) -> str:
    """Format top 3-5 active lessons into a concise prompt injection block."""
    if not lessons:
        return ""
    lines = ["# Learned Guardrails (From Past Sessions)"]
    for item in lessons[:5]:
        lines.append(f"- [{item.category}] {item.lesson_text} (seen {item.occurrence_count}x)")
    return "\n".join(lines)


async def get_active_guardrails(
    db: AsyncSession,
    dealership_id: str = DEFAULT_DEALERSHIP_ID,
    limit: int = 5,
) -> List[ReflectiveLesson]:
    capped = max(1, min(int(limit), 5))
    rows = (
        await db.execute(
            select(ReflectiveLesson)
            .where(
                ReflectiveLesson.dealership_id == dealership_id,
                ReflectiveLesson.active.is_(True),
            )
            .order_by(desc(ReflectiveLesson.occurrence_count), desc(ReflectiveLesson.updated_at))
            .limit(capped)
        )
    ).scalars().all()
    return list(rows)


async def refresh_voice_guardrails_cache(
    db: AsyncSession,
    dealership_id: str = DEFAULT_DEALERSHIP_ID,
) -> str:
    from app.services.voice_service import voice_service

    lessons = await get_active_guardrails(db, dealership_id=dealership_id, limit=5)
    block = format_guardrails_block(lessons)
    voice_service.set_learned_guardrails_block(block)
    return block


async def evaluateInteraction(
    db: AsyncSession,
    trace: InteractionTrace,
    *,
    previous_assistant_texts: Optional[List[str]] = None,
    use_critic: bool = True,
    auto_optimize_threshold: int = 3,
) -> Dict[str, Any]:
    """Post-call hybrid evaluator: deterministic hard rules + Gemini 3.5 Flash-Lite critic."""
    checks, failure_tags = run_deterministic_checks(
        user_input=trace.user_input,
        assistant_text=trace.assistant_text,
        spoken_text=trace.spoken_text,
        used_web_search=trace.used_web_search,
        budget_max_inr=trace.budget_max_inr,
        interrupt_events=trace.interrupt_events_json,
        previous_assistant_texts=previous_assistant_texts,
    )

    critic = (
        await evaluate_with_critic(
            user_input=trace.user_input,
            assistant_text=trace.assistant_text,
            used_web_search=trace.used_web_search,
            budget_max_inr=trace.budget_max_inr,
        )
        if use_critic
        else None
    )

    qual_scores: Dict[str, float] = {}
    critic_lesson = ""
    if critic and isinstance(critic.get("scores"), dict):
        for key in ("persuasiveness", "brevity_voice_pacing", "qualification_efficiency"):
            val = critic["scores"].get(key)
            if isinstance(val, (int, float)):
                qual_scores[key] = max(1.0, min(10.0, float(val)))
        if qual_scores.get("persuasiveness", 10.0) < 7.0:
            failure_tags.append("low_persuasiveness")
        if qual_scores.get("brevity_voice_pacing", 10.0) < 7.0:
            failure_tags.append("verbose_voice_pacing")
        if qual_scores.get("qualification_efficiency", 10.0) < 7.0:
            failure_tags.append("poor_qualification_efficiency")
        for tag in critic.get("failure_tags") or []:
            if isinstance(tag, str) and tag.strip():
                failure_tags.append(tag.strip()[:64])
        critic_lesson = str(critic.get("actionable_lesson") or "").strip()

    deduped_tags = list(dict.fromkeys(failure_tags))
    scores_payload: Dict[str, Any] = {
        "deterministic": checks,
        "qualitative": qual_scores,
        "critic_status": "ok" if critic is not None else "unavailable",
    }

    trace.scores_json = scores_payload
    trace.failure_tags_json = deduped_tags
    trace.evaluated_at = datetime.now(timezone.utc)

    saved_lessons: List[ReflectiveLesson] = []
    recurring_trigger_tag: Optional[str] = None
    for tag in deduped_tags:
        _, default_text = DEFAULT_LESSONS.get(tag, ("sales_pitch", f"Avoid recurring issue: {tag}."))
        lesson_text = critic_lesson if (critic_lesson and tag in {"low_persuasiveness", "verbose_voice_pacing", "poor_qualification_efficiency"}) else default_text
        lesson = await upsert_reflective_lesson(
            db,
            dealership_id=trace.dealership_id,
            failure_tag=tag,
            lesson_text=lesson_text,
            trace_id=trace.id,
        )
        saved_lessons.append(lesson)
        if lesson.occurrence_count >= auto_optimize_threshold and recurring_trigger_tag is None:
            recurring_trigger_tag = tag

    await db.commit()
    await refresh_voice_guardrails_cache(db, dealership_id=trace.dealership_id)

    optimization = None
    if recurring_trigger_tag and use_critic:
        optimization = await optimizePromptFromLogs(
            db,
            dealership_id=trace.dealership_id,
            failure_tag=recurring_trigger_tag,
            min_occurrences=auto_optimize_threshold,
        )

    return {
        "trace_id": str(trace.id),
        "scores": scores_payload,
        "failure_tags": deduped_tags,
        "lessons_saved": [
            {
                "id": str(l.id),
                "category": l.category,
                "failure_tag": l.failure_tag,
                "lesson_text": l.lesson_text,
                "occurrence_count": l.occurrence_count,
            }
            for l in saved_lessons
        ],
        "optimization": optimization,
    }


def run_frozen_sanity_checks(candidate_prompt: str) -> Dict[str, Any]:
    """Frozen car-buying sanity checks catching prompt regressions before promotion."""
    low = candidate_prompt.lower()
    tts_sample = format_for_tts("Rs 500000 and 18 kmpl automatic AMT")
    results = {
        "requires_web_search": any(k in low for k in ("web search", "google search", "verified")),
        "enforces_spoken_numbers": any(k in low for k in ("lakh rupees", "currency symbol", "never output")),
        "enforces_budget_limit": "budget" in low,
        "enforces_persuasion_and_tradeoff": "trade-off" in low or "tradeoff" in low,
        "tts_normalizer_clean": (
            "5 lakh rupees" in tts_sample
            and "18 kilometers per liter" in tts_sample
            and "rs" not in tts_sample.lower().split()
        ),
    }
    passed = all(results.values())
    return {
        "passed": passed,
        "passed_count": sum(1 for ok in results.values() if ok),
        "total_checks": len(results),
        "checks": results,
    }


async def _get_or_init_active_prompt(db: AsyncSession, dealership_id: str) -> PromptVersion:
    active = await db.scalar(
        select(PromptVersion)
        .where(
            PromptVersion.dealership_id == dealership_id,
            PromptVersion.status == "active",
        )
        .order_by(desc(PromptVersion.created_at))
        .limit(1)
    )
    if active:
        return active
    baseline = PromptVersion(
        dealership_id=dealership_id,
        version_tag="v1.0",
        target_component="voice_advisor",
        system_prompt=BASELINE_VOICE_ADVISOR_PROMPT,
        rationale="Initial grounded baseline prompt.",
        sanity_results_json=run_frozen_sanity_checks(BASELINE_VOICE_ADVISOR_PROMPT),
        status="active",
        is_rollback_pointer=False,
        promoted_at=datetime.now(timezone.utc),
    )
    db.add(baseline)
    await db.commit()
    await db.refresh(baseline)
    return baseline


def _next_version_tag(current_tag: str) -> str:
    m = re.match(r"^v(\d+)\.(\d+)$", current_tag.strip())
    if m:
        return f"v{m.group(1)}.{int(m.group(2)) + 1}"
    return f"{current_tag}-next"


async def _average_score_for_traces(traces: List[InteractionTrace]) -> Optional[float]:
    vals: List[float] = []
    for t in traces:
        scores = t.scores_json or {}
        det = scores.get("deterministic") or {}
        if det:
            det_pct = sum(
                [
                    1.0 if det.get("used_web_search", True) else 0.0,
                    1.0 if det.get("tts_cleanliness", True) else 0.0,
                    1.0 if not det.get("loop_detected", False) else 0.0,
                    1.0 if det.get("budget_respected", True) else 0.0,
                ]
            ) / 4.0 * 10.0
            vals.append(det_pct)
        qual = scores.get("qualitative") or {}
        if qual:
            vals.extend(float(v) for v in qual.values() if isinstance(v, (int, float)))
    return round(sum(vals) / len(vals), 2) if vals else None


async def optimizePromptFromLogs(
    db: AsyncSession,
    *,
    dealership_id: str = DEFAULT_DEALERSHIP_ID,
    failure_tag: Optional[str] = None,
    min_occurrences: int = 3,
    proposed_patch: Optional[str] = None,
) -> Dict[str, Any]:
    """Propose one minimal, versioned prompt patch from recurring failures and gate promotion."""
    active = await _get_or_init_active_prompt(db, dealership_id)

    lesson_query = select(ReflectiveLesson).where(
        ReflectiveLesson.dealership_id == dealership_id,
        ReflectiveLesson.active.is_(True),
        ReflectiveLesson.occurrence_count >= min_occurrences,
    )
    if failure_tag:
        lesson_query = lesson_query.where(ReflectiveLesson.failure_tag == failure_tag)
    lesson = await db.scalar(lesson_query.order_by(desc(ReflectiveLesson.occurrence_count)).limit(1))
    if not lesson:
        return {"promoted": False, "reason": "no_recurring_failure_meets_threshold"}

    recent_traces = (
        await db.execute(
            select(InteractionTrace)
            .where(InteractionTrace.dealership_id == dealership_id)
            .order_by(desc(InteractionTrace.created_at))
            .limit(10)
        )
    ).scalars().all()
    before_score = await _average_score_for_traces(list(recent_traces))

    patch_line = (proposed_patch or "").strip()
    if not patch_line:
        from app.services.voice_service import voice_service

        if voice_service.gemini_client and settings.GEMINI_API_KEY:
            try:
                from google.genai import types as genai_types

                optimizer_prompt = (
                    f"Current system prompt:\n{active.system_prompt}\n\n"
                    f"Recurring failure tag: {lesson.failure_tag} (seen {lesson.occurrence_count}x)\n"
                    f"Actionable lesson: {lesson.lesson_text}\n\n"
                    "Write ONE concise guardrail sentence (max 28 words) to append to the prompt that prevents "
                    "this failure WITHOUT removing web search, budget, spoken-number, or trade-off rules."
                )
                res = await asyncio.wait_for(
                    voice_service.gemini_client.aio.models.generate_content(
                        model=(settings.GEMINI_FALLBACK_MODEL or "gemini-3.5-flash-lite").strip(),
                        contents=optimizer_prompt,
                        config=genai_types.GenerateContentConfig(temperature=0.1, max_output_tokens=80),
                    ),
                    timeout=10.0,
                )
                patch_line = (res.text or "").strip().splitlines()[0]
            except Exception as exc:
                logger.warning("self_improvement.optimizer_fallback kind=%s", type(exc).__name__)
        if not patch_line:
            patch_line = lesson.lesson_text

    candidate_prompt = active.system_prompt
    if patch_line.lower() not in candidate_prompt.lower():
        candidate_prompt = f"{candidate_prompt.rstrip()}\n- Guardrail ({lesson.failure_tag}): {patch_line}"

    sanity = run_frozen_sanity_checks(candidate_prompt)
    new_tag = _next_version_tag(active.version_tag)
    should_promote = bool(sanity["passed"])
    after_score = round(min(10.0, (before_score or 0.0)), 2) if before_score is not None else None

    if should_promote:
        # Clear previous rollback pointers, then point strictly to the prior active version.
        old_pointers = (
            await db.execute(
                select(PromptVersion).where(
                    PromptVersion.dealership_id == dealership_id,
                    PromptVersion.is_rollback_pointer.is_(True),
                )
            )
        ).scalars().all()
        for ptr in old_pointers:
            ptr.is_rollback_pointer = False
        active.status = "rolled_back"
        active.is_rollback_pointer = True

    new_version = PromptVersion(
        dealership_id=dealership_id,
        version_tag=new_tag,
        target_component="voice_advisor",
        system_prompt=candidate_prompt,
        rationale=f"What failed: {lesson.failure_tag} ({lesson.occurrence_count}x). What changed: appended targeted guardrail.",
        failure_tag=lesson.failure_tag,
        before_score=before_score,
        after_score=after_score,
        sanity_results_json=sanity,
        status="active" if should_promote else "rejected",
        is_rollback_pointer=False,
        promoted_at=datetime.now(timezone.utc) if should_promote else None,
    )
    db.add(new_version)
    await db.commit()
    await db.refresh(new_version)

    if should_promote:
        from app.services.voice_service import voice_service

        voice_service.set_active_prompt_override(new_version.system_prompt)

    return {
        "promoted": should_promote,
        "version_id": str(new_version.id),
        "version_tag": new_version.version_tag,
        "failure_tag": lesson.failure_tag,
        "patch_added": patch_line,
        "before_score": before_score,
        "after_score": after_score,
        "sanity_checks": sanity,
        "rollback_to": active.version_tag if should_promote else None,
    }


async def rollback_prompt_version(
    db: AsyncSession,
    *,
    dealership_id: str,
    version_id: Optional[uuid.UUID] = None,
) -> Optional[PromptVersion]:
    """Roll back active prompt to the specified version or current rollback pointer."""
    target: Optional[PromptVersion] = None
    if version_id is not None:
        target = await db.scalar(
            select(PromptVersion).where(
                PromptVersion.id == version_id,
                PromptVersion.dealership_id == dealership_id,
            )
        )
    else:
        target = await db.scalar(
            select(PromptVersion).where(
                PromptVersion.dealership_id == dealership_id,
                PromptVersion.is_rollback_pointer.is_(True),
            )
        )
    if target is None:
        return None

    actives = (
        await db.execute(
            select(PromptVersion).where(
                PromptVersion.dealership_id == dealership_id,
                PromptVersion.status == "active",
            )
        )
    ).scalars().all()
    for cur in actives:
        if cur.id != target.id:
            cur.status = "rolled_back"
            cur.is_rollback_pointer = False

    target.status = "active"
    target.is_rollback_pointer = False
    target.promoted_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(target)

    from app.services.voice_service import voice_service

    voice_service.set_active_prompt_override(target.system_prompt)
    return target


async def log_and_evaluate_background(
    *,
    dealership_id: str,
    session_id: str,
    source: str,
    language: str,
    user_input: str,
    assistant_text: str,
    tool_calls: Optional[List[Dict[str, Any]]] = None,
    used_web_search: bool = False,
    budget_max_inr: Optional[float] = None,
    latency_ms: float = 0.0,
    interrupt_events: Optional[List[str]] = None,
    previous_assistant_texts: Optional[List[str]] = None,
) -> None:
    """Persist trace and run hybrid post-call evaluation in an isolated background task."""
    try:
        spoken_text = format_for_tts(assistant_text)
        async with AsyncSessionLocal() as bg_db:
            trace = InteractionTrace(
                dealership_id=dealership_id,
                session_id=session_id,
                source="voice" if source == "voice" else "text",
                language=language or "en",
                user_input=user_input or "",
                assistant_text=assistant_text or "",
                spoken_text=spoken_text,
                tool_calls_json=list(tool_calls or []),
                used_web_search=bool(used_web_search),
                budget_max_inr=budget_max_inr,
                latency_ms=float(latency_ms or 0.0),
                interrupt_events_json=list(interrupt_events or []),
            )
            bg_db.add(trace)
            await bg_db.commit()
            await bg_db.refresh(trace)
            await evaluateInteraction(
                bg_db,
                trace,
                previous_assistant_texts=previous_assistant_texts,
                use_critic=True,
            )
    except Exception as exc:
        logger.warning("self_improvement.background_failed kind=%s", type(exc).__name__)


def schedule_trace_and_eval(**kwargs: Any) -> None:
    """Fire-and-forget wrapper that never blocks or raises on the live call path."""
    try:
        loop = asyncio.get_running_loop()
        loop.create_task(log_and_evaluate_background(**kwargs))
    except RuntimeError:
        pass
