"""Online customer-advocacy reflection loop, UCB skill library, and SelfMem state.

Implements:
- UCB1 Skill Strategy selection & outcome tracking persisted in JSON.
- SelfMem working-state slot tracking emitting write / compress / prune actions.
- Deterministic SQL grounding critic against the local vehicles / variants catalog
  (anti-coherence trap) with prosody intelligibility scoring.
- Bounded Generator -> Critic -> Reviser loop (max N = 2) with verified fallback.
- Structured post-turn trajectory telemetry record.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

from sqlalchemy import text as sa_text
from sqlalchemy.ext.asyncio import AsyncSession

VERIFIED_FALLBACK_MESSAGE = (
    "I want to make sure I give you exact, verified details on that vehicle—"
    "let me check our current spec sheet or connect you with a dealership specialist."
)

DEFAULT_SKILL_STORE_PATH = Path(__file__).resolve().parents[2] / "data" / "ucb_skills.json"

SEED_SKILLS: List[Dict[str, Any]] = [
    {
        "skill_id": "skill_slot_fill",
        "strategy": "Clarify missing budget, body style, and fuel type in one short, calm question.",
        "pulls": 1,
        "wins": 1,
    },
    {
        "skill_id": "skill_side_by_side_compare",
        "strategy": "Compare two verified options fairly on price, safety, mileage, and one candid trade-off.",
        "pulls": 1,
        "wins": 1,
    },
    {
        "skill_id": "skill_emi_clarity",
        "strategy": "Lead with exact spoken monthly EMI plus stated down payment, tenure, and interest assumptions.",
        "pulls": 1,
        "wins": 1,
    },
    {
        "skill_id": "skill_tradeoff_advocacy",
        "strategy": "Pitch one best-fit verified option tied to the shopper's daily use, plus one honest downside.",
        "pulls": 1,
        "wins": 1,
    },
    {
        "skill_id": "skill_zero_match_pivot",
        "strategy": "When nothing matches under budget, give the closest verified price and ask whether to adjust budget or explore pre-owned.",
        "pulls": 1,
        "wins": 1,
    },
]

_KNOWN_MAKES_MODELS = (
    "hyundai", "tata", "maruti", "suzuki", "mahindra", "kia", "toyota", "honda",
    "skoda", "volkswagen", "mg", "nissan", "renault", "jeep", "citroen", "byd",
    "exter", "nexon", "brezza", "creta", "baleno", "swift", "punch", "venue",
    "sonet", "fronx", "elevate", "innova", "fortuner", "city", "amaze", "ignis",
    "seltos", "harrier", "safari", "scorpio", "xuv700", "xuv3xo", "thar", "tiago",
    "altroz", "dzire", "ertiga", "grand vitara", "curvv", "kylaq", "taigun", "kushaq",
    "phantom", "cyberster", "veloster",
)
_VEHICLE_MENTION_RE = re.compile(
    r"\b(" + "|".join(re.escape(w) for w in _KNOWN_MAKES_MODELS) + r")\b",
    re.IGNORECASE,
)
_VIN_RE = re.compile(r"\b[A-HJ-NPR-Z0-9]{17}\b")
_MARKDOWN_NOISE_RE = re.compile(r"(^#{1,6}\s|^\s*[-*•]\s|\*\*|__|```|[\U0001F300-\U0001FAFF])", re.MULTILINE)


class UCBSkillLibrary:
    """Lightweight JSON-backed UCB1 skill selector for customer-advocacy strategies."""

    def __init__(self, store_path: Optional[Path] = None, exploration_c: float = 0.7) -> None:
        self.store_path = Path(store_path) if store_path else DEFAULT_SKILL_STORE_PATH
        self.exploration_c = float(exploration_c)
        self._skills: List[Dict[str, Any]] = self._load()

    def _load(self) -> List[Dict[str, Any]]:
        if self.store_path.exists():
            try:
                data = json.loads(self.store_path.read_text(encoding="utf-8"))
                if isinstance(data, list) and data:
                    return data
            except Exception:
                pass
        return [dict(s) for s in SEED_SKILLS]

    def _save(self) -> None:
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        self.store_path.write_text(json.dumps(self._skills, indent=2), encoding="utf-8")

    def select_skill(self) -> Dict[str, Any]:
        total_pulls = sum(max(1, int(s.get("pulls", 1))) for s in self._skills)
        best: Optional[Dict[str, Any]] = None
        best_score = -1.0
        for skill in self._skills:
            pulls = max(1, int(skill.get("pulls", 1)))
            wins = max(0, int(skill.get("wins", 0)))
            win_rate = wins / pulls
            ucb = win_rate + self.exploration_c * math.sqrt(math.log(total_pulls + 1) / pulls)
            if ucb > best_score:
                best_score = ucb
                best = {
                    **skill,
                    "win_rate": round(win_rate, 3),
                    "ucb_score": round(ucb, 3),
                }
        return best or dict(SEED_SKILLS[0], win_rate=1.0, ucb_score=1.0)

    def record_outcome(self, skill_id: str, won: bool) -> Optional[Dict[str, Any]]:
        for skill in self._skills:
            if skill.get("skill_id") == skill_id:
                skill["pulls"] = int(skill.get("pulls", 0)) + 1
                if won:
                    skill["wins"] = int(skill.get("wins", 0)) + 1
                self._save()
                pulls = max(1, skill["pulls"])
                return {**skill, "win_rate": round(skill["wins"] / pulls, 3)}
        return None

    def snapshot(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for s in self._skills:
            pulls = max(1, int(s.get("pulls", 1)))
            wins = max(0, int(s.get("wins", 0)))
            out.append({**s, "win_rate": round(wins / pulls, 3)})
        return out


class SelfMemState:
    """Bounded working-state slot memory emitting write / compress / prune actions."""

    def __init__(self, max_slots: int = 8) -> None:
        self.max_slots = max(3, int(max_slots))

    def update(
        self,
        prior_state: Optional[Dict[str, Any]],
        new_slots: Optional[Dict[str, Any]],
        *,
        turn_count: int = 0,
    ) -> Tuple[Dict[str, Any], List[str]]:
        state = {k: v for k, v in (prior_state or {}).items() if v is not None and k != "pending"}
        actions: List[str] = []

        if new_slots:
            wrote = False
            for k, v in new_slots.items():
                if k == "pending" or v is None or v == "":
                    continue
                if state.get(k) != v:
                    state[k] = v
                    wrote = True
            if wrote:
                actions.append("write")

        if turn_count >= 6 and len(state) > 4:
            actions.append("compress")

        if len(state) > self.max_slots:
            # Prune oldest non-core keys deterministically while keeping budget/body/fuel/transmission.
            core = {"max_price", "budget", "body_type", "fuel_type", "transmission", "city", "payment"}
            for key in list(state.keys()):
                if len(state) <= self.max_slots:
                    break
                if key not in core:
                    state.pop(key, None)
            actions.append("prune")

        return state, actions or ["write"]


def build_advocacy_system_prompt(
    *,
    skill: Dict[str, Any],
    erl_heuristics: List[str],
    selfmem_state: Dict[str, Any],
    db_query_results: str,
    jitter_high: bool = False,
) -> str:
    """Assemble the runtime context + streaming + reflection prompt block."""
    heuristics_str = "; ".join(erl_heuristics[:5]) if erl_heuristics else "none yet"
    return (
        "SYSTEM ROLE: AWY ('Agent with YOU') — Self-Improving Voice Customer Advocate\n"
        f"- Active UCB Skill Strategy (ID: {skill.get('skill_id')}, Win Rate: {skill.get('win_rate', 0):.2f}): "
        f"{skill.get('strategy', '')}\n"
        f"- ERL Transferable Heuristics (Top-K Relevant): {heuristics_str}\n"
        f"- SelfMem Working State: {json.dumps(selfmem_state, ensure_ascii=False)}\n"
        f"- Verified Local Catalog Context: {db_query_results or 'none'}\n"
        f"- Network Jitter Flag: {str(bool(jitter_high)).lower()}\n"
        "VOICE CONSTRAINTS:\n"
        "- No markdown, bullets, numbered lists, tables, headers, or emojis.\n"
        "- Short conversational sentences >= 10 characters with natural contractions.\n"
        "- Avoid mid-sentence periods in abbreviations (write VIN instead of V.I.N.).\n"
        "- Never repeat cut-off barge-in text; pivot directly to the shopper's new intent.\n"
        "- Never recommend or price a vehicle from memory alone — only from verified SQL or web search evidence."
    )


async def _load_catalog_tokens(db: Optional[AsyncSession]) -> Tuple[set[str], List[str]]:
    """Query local vehicles + variants tables safely for deterministic grounding."""
    if db is None:
        return set(), []
    try:
        rows = (
            await db.execute(
                sa_text(
                    "SELECT v.make, v.model, COALESCE(va.name, '') "
                    "FROM vehicles v LEFT JOIN variants va ON va.vehicle_id = v.id"
                )
            )
        ).fetchall()
    except Exception:
        return set(), []

    tokens: set[str] = set()
    samples: List[str] = []
    for make, model, variant in rows:
        make_s = str(make or "").strip()
        model_s = str(model or "").strip()
        if make_s:
            tokens.add(make_s.lower())
        if model_s:
            tokens.add(model_s.lower())
        if make_s and model_s and len(samples) < 8:
            entry = f"{make_s} {model_s}" + (f" {variant}" if variant else "")
            if entry not in samples:
                samples.append(entry)
    return tokens, samples


async def run_grounding_critic(
    db: Optional[AsyncSession],
    draft: str,
    *,
    verified_web_text: str = "",
) -> Dict[str, Any]:
    """Step 2 Critic: deterministic SQL catalog + prosody validation (anti-coherence trap)."""
    catalog_tokens, catalog_samples = await _load_catalog_tokens(db)
    web_low = (verified_web_text or "").lower()

    mentions = list({m.group(0).lower() for m in _VEHICLE_MENTION_RE.finditer(draft or "")})
    failed_entities: List[str] = []

    for entity in mentions:
        in_sql = entity in catalog_tokens
        in_web = bool(web_low and entity in web_low)
        if not in_sql and not in_web:
            failed_entities.append(entity)

    # Check any VIN claims exist verbatim in verified evidence or catalog.
    for vin in _VIN_RE.findall(draft or ""):
        if vin.lower() not in web_low:
            failed_entities.append(vin)

    # Prosody / intelligibility check for ElevenLabs Flash streaming
    has_markdown = bool(_MARKDOWN_NOISE_RE.search(draft or ""))
    sentence_parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", (draft or "").strip()) if p.strip()]
    too_short_sentence = any(0 < len(p) < 10 for p in sentence_parts) if len(sentence_parts) > 1 else False
    too_many_sentences = len(sentence_parts) > 5
    prosody = "too_dense" if (has_markdown or too_short_sentence or too_many_sentences) else "clear"

    passed = len(failed_entities) == 0 and prosody == "clear"
    evidence = (
        f"sql_catalog_matches={len(catalog_tokens)} web_verified={bool(web_low)}"
        + (f" sample={', '.join(catalog_samples[:3])}" if catalog_samples else "")
    )
    return {
        "pass": passed,
        "failed_entities": sorted(set(failed_entities)),
        "sql_evidence": evidence,
        "prosody_intelligibility_check": prosody,
    }


async def run_online_reflection_loop(
    *,
    db: Optional[AsyncSession],
    initial_draft: str,
    verified_web_text: str = "",
    reviser_fn: Optional[Callable[[str, Dict[str, Any]], Awaitable[str]]] = None,
    max_iterations: int = 2,
) -> Tuple[str, Dict[str, Any]]:
    """Execute Generator -> Critic -> Reviser (bounded max N = 2) with safe fallback."""
    draft = (initial_draft or "").strip()
    iterations = 0
    all_failures: List[str] = []
    verdict = await run_grounding_critic(db, draft, verified_web_text=verified_web_text)

    while not verdict["pass"] and iterations < max_iterations:
        iterations += 1
        all_failures.extend(verdict["failed_entities"])
        if verdict["prosody_intelligibility_check"] != "clear":
            all_failures.append(f"prosody:{verdict['prosody_intelligibility_check']}")

        if reviser_fn is not None:
            draft = (await reviser_fn(draft, verdict)).strip()
        else:
            # No reviser supplied — cannot safely invent replacement facts.
            break
        verdict = await run_grounding_critic(db, draft, verified_web_text=verified_web_text)

    used_fallback = False
    if not verdict["pass"]:
        all_failures.extend(verdict["failed_entities"])
        draft = VERIFIED_FALLBACK_MESSAGE
        used_fallback = True

    return draft, {
        "critic_iterations": iterations,
        "critic_failures": sorted(set(all_failures)),
        "verdict": verdict,
        "used_fallback": used_fallback,
    }


def build_trajectory_record(
    *,
    stt_transcript: str,
    vad_barge_in_events: Optional[List[str]] = None,
    ucb_skill_id: str,
    erl_heuristics_used: Optional[List[str]] = None,
    critic_iterations: int = 0,
    critic_failures: Optional[List[str]] = None,
    selfmem_actions: Optional[List[str]] = None,
    customer_advocacy_outcome: str = "resolved",
) -> Dict[str, Any]:
    """Emit structured post-turn trajectory telemetry for offline self-improvement jobs."""
    allowed_outcomes = {"resolved", "comparison_completed", "handoff_ready", "dropped"}
    outcome = customer_advocacy_outcome if customer_advocacy_outcome in allowed_outcomes else "resolved"
    return {
        "stt_transcript": stt_transcript,
        "vad_barge_in_events": list(vad_barge_in_events or []),
        "ucb_skill_id": ucb_skill_id,
        "erl_heuristics_used": list(erl_heuristics_used or []),
        "critic_iterations": max(0, min(2, int(critic_iterations))),
        "critic_failures": list(critic_failures or []),
        "selfmem_actions": list(selfmem_actions or []),
        "customer_advocacy_outcome": outcome,
    }


ucb_skill_library = UCBSkillLibrary()
selfmem_state = SelfMemState()
