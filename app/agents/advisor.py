"""Three-phase Car Buying Advisor grounded in live web search results.

Phase 1: Concise minimum-viable requirement gathering (budget + price basis,
         payment method, core preferences: transmission / body type / use case).
         Transitions immediately once budget + at least one core preference exist.
Phase 2: Mandatory web search with segment, transmission, budget, city/region,
         and current year, followed by strict hard-budget and transmission filtering.
Phase 3: Structured 2-3 option recommendation output (or explicit zero-match fallback).
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from app.services.financial.emi_engine import EMIEngine

_INDIAN_CITIES: Tuple[Tuple[str, str], ...] = (
    ("kochi", "Kochi"),
    ("cochin", "Kochi"),
    ("ernakulam", "Kochi"),
    ("thiruvananthapuram", "Thiruvananthapuram"),
    ("trivandrum", "Thiruvananthapuram"),
    ("kozhikode", "Kozhikode"),
    ("calicut", "Kozhikode"),
    ("thrissur", "Thrissur"),
    ("bengaluru", "Bengaluru"),
    ("bangalore", "Bengaluru"),
    ("chennai", "Chennai"),
    ("hyderabad", "Hyderabad"),
    ("mumbai", "Mumbai"),
    ("pune", "Pune"),
    ("delhi", "Delhi"),
    ("kolkata", "Kolkata"),
    ("ahmedabad", "Ahmedabad"),
    ("jaipur", "Jaipur"),
    ("kerala", "Kerala"),
    ("karnataka", "Karnataka"),
    ("tamil nadu", "Tamil Nadu"),
    ("maharashtra", "Maharashtra"),
)

_PRICE_LAKH_RE = re.compile(
    r"(?:₹|rs\.?|inr)?\s*(\d{1,2}(?:\.\d{1,2})?)\s*(?:lakhs?|lacs?|l\b)",
    re.IGNORECASE,
)
_AUTO_TX_RE = re.compile(
    r"(?i:\b(?:amt|cvt|dct|dca|e-?cvt|automatic|torque converter)\b)|\bAT\b"
)
_MANUAL_TX_RE = re.compile(r"(?i:\b(?:manual|imt|clutch)\b)|\bMT\b")

# Matches explicit "Make Model [Trim]" fragments appearing near a price in web snippets.
_KNOWN_MAKES = (
    "Maruti Suzuki", "Maruti", "Hyundai", "Tata", "Mahindra", "Kia", "Honda",
    "Toyota", "Volkswagen", "Skoda", "MG", "Renault", "Nissan", "Citroen", "Jeep",
)
_MODEL_PRICE_RE = re.compile(
    r"\b("
    + "|".join(re.escape(m) for m in _KNOWN_MAKES)
    + r")\s+([A-Z][A-Za-z0-9]+(?:\s+[A-Z0-9][A-Za-z0-9.+()/\-]*){0,4})",
)

_NOISE_TAIL_WORDS = {
    "price", "in", "india", "ex", "on", "road", "starts", "starting", "at", "is",
    "under", "from", "to", "with", "offers", "gets", "and", "or", "the", "for",
    "while", "which", "available", "features", "mileage", "safety", "specs", "review",
}


def extract_city_and_price_basis(text: str, req: Dict[str, Any]) -> Dict[str, Any]:
    """Extract city/region and ex-showroom vs on-road price basis without overwriting unrelated fields."""
    updated = dict(req)
    low = text.lower()
    if re.search(r"\bex[- ]?showroom\b|\bbase price\b", low):
        updated["price_basis"] = "ex-showroom"
    elif re.search(r"\bon[- ]?road\b|\ball[- ]?in\b|ഓൺ റോഡ്", low):
        updated["price_basis"] = "on-road"

    for token, canonical in _INDIAN_CITIES:
        if re.search(rf"\b{re.escape(token)}\b", low):
            updated["city"] = canonical
            break
    return updated


def has_minimum_advisor_criteria(reqs: Dict[str, Any]) -> bool:
    """Transition rule: budget + at least one core preference (e.g. transmission or body type)."""
    has_budget = bool(reqs.get("max_price") and float(reqs["max_price"]) > 0)
    has_core = any(
        reqs.get(key) and reqs.get(key) != "Open"
        for key in ("transmission", "body_type", "fuel_type")
    )
    return has_budget and has_core


def phase1_questions_prompt(reqs: Dict[str, Any], ml: bool = False) -> str:
    """Phase 1 concise request for missing minimum-viable buying criteria."""
    missing_en: List[str] = []
    missing_ml: List[str] = []

    if not reqs.get("max_price"):
        missing_en.append("1. **Total budget** (and whether it is on-road or ex-showroom)")
        missing_ml.append("1. **ആകെ ബജറ്റ്** (ഓൺ റോഡ് ആണോ എക്സ്-ഷോറൂം ആണോ)")
    if not reqs.get("payment"):
        idx = len(missing_en) + 1
        missing_en.append(f"{idx}. **Payment method** (cash/full payment vs. loan/EMI)")
        missing_ml.append(f"{idx}. **പേയ്‌മെന്റ് രീതി** (ഒരുമിച്ച് കാശ് നൽകണോ EMI/ലോൺ വേണോ)")
    if not reqs.get("transmission") or not reqs.get("body_type"):
        idx = len(missing_en) + 1
        missing_en.append(
            f"{idx}. **Core preferences** (Manual vs. Automatic; SUV/Hatchback/Sedan and main use case)"
        )
        missing_ml.append(
            f"{idx}. **പ്രധാന ആവശ്യങ്ങൾ** (മാനുവൽ/ഓട്ടോമാറ്റിക്; SUV/ഹാച്ച്ബാക്ക്/സെഡാൻ, ഉപയോഗരീതി)"
        )

    if ml:
        return "കൃത്യമായ കാർ നിർദ്ദേശങ്ങൾ ലൈവ് വെബ് തിരയലിലൂടെ കണ്ടെത്താൻ ദയവായി താഴെ പറയുന്നവ പങ്കിടൂ:\n" + "\n".join(missing_ml)
    return (
        "To research real-world options strictly within your budget, please share:\n"
        + "\n".join(missing_en)
    )


def build_advisor_search_query(
    reqs: Dict[str, Any],
    fallback_text: str = "",
    current_year: Optional[int] = None,
) -> str:
    """Phase 2 query builder: [Segment], [Transmission], price under [Budget], [City], [Current Year]."""
    year = current_year or datetime.now(timezone.utc).year
    body = reqs.get("body_type")
    segment = body if (body and body != "Open") else "car"
    fuel = reqs.get("fuel_type")
    fuel_part = f"{fuel} " if (fuel and fuel != "Open") else ""
    tx = reqs.get("transmission")
    tx_part = f"{tx} " if (tx and tx != "Open") else ""
    city = reqs.get("city") or "India"
    basis = reqs.get("price_basis") or "on-road"

    max_price = reqs.get("max_price")
    if max_price:
        lakhs = float(max_price) / 100000.0
        price_str = f"{int(lakhs)} lakh" if lakhs.is_integer() else f"{lakhs:.1f} lakh"
        budget_part = f"{basis} price under {price_str}"
    else:
        budget_part = f"{basis} price"

    parts = [f"{fuel_part}{segment}".strip(), tx_part.strip(), budget_part, city, str(year)]
    query = " ".join(p for p in parts if p).strip()
    return re.sub(r"\s+", " ", query) or f"{fallback_text.strip()} {year}"


def _clean_variant_name(make: str, tail: str) -> str:
    words = tail.split()
    kept: List[str] = []
    for w in words:
        bare = re.sub(r"[^a-zA-Z0-9.+()/\-]", "", w)
        if not bare:
            break
        if bare.lower() in _NOISE_TAIL_WORDS and bare != "AT":
            break
        kept.append(bare.rstrip(".,;:"))
        if len(kept) >= 4:
            break
    if not kept:
        return make
    return f"{make} {' '.join(kept)}"


def _detect_transmission(text: str) -> Optional[str]:
    has_auto = bool(_AUTO_TX_RE.search(text))
    has_manual = bool(_MANUAL_TX_RE.search(text))
    if has_auto and not has_manual:
        return "Automatic"
    if has_manual and not has_auto:
        return "Manual"
    if has_auto and has_manual:
        return "Both"
    return None


def _detect_price_basis(text: str, default_basis: str) -> str:
    low = text.lower()
    if re.search(r"\bon[- ]?road\b", low):
        return "on-road"
    if re.search(r"\bex[- ]?showroom\b", low):
        return "ex-showroom"
    return default_basis


def extract_vehicle_candidates(
    results: List[Dict[str, Any]],
    reqs: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """Extract only verifiable make/model/trim + price + transmission mentions from search results."""
    default_basis = reqs.get("price_basis") or "ex-showroom"
    candidates: List[Dict[str, Any]] = []
    seen_names: set[str] = set()

    for idx, item in enumerate(results, start=1):
        title = str(item.get("title") or "")
        snippet = str(item.get("snippet") or "")
        source_name = str(item.get("source_name") or "Web")
        url = str(item.get("url") or "")
        combined = f"{title}. {snippet}"

        # Split on sentence boundaries without breaking decimal prices (₹9.40) or "Rs."
        clauses = re.split(r"(?<!\bRs)(?<!\brs)\.(?=\s+[A-Z₹]|\s*$)|[;\n]+|\s+\|\s+|\s+•\s+", combined)
        for clause in clauses:
            clause = clause.strip()
            if not clause:
                continue
            price_matches = list(_PRICE_LAKH_RE.finditer(clause))
            if not price_matches:
                continue
            model_matches = list(_MODEL_PRICE_RE.finditer(clause))
            if not model_matches:
                continue

            for m_match in model_matches:
                make, tail = m_match.group(1), m_match.group(2)
                name = _clean_variant_name(make, tail)
                if name == make or name.lower() in seen_names:
                    continue

                # Pick the closest price appearing after the model name (or closest overall in clause)
                after_prices = [pm for pm in price_matches if pm.start() >= m_match.end() - 2]
                chosen_pm = after_prices[0] if after_prices else price_matches[0]
                price_lakhs = float(chosen_pm.group(1))
                if price_lakhs <= 0.5 or price_lakhs > 200:
                    continue

                local_window = clause[max(0, m_match.start() - 12): min(len(clause), chosen_pm.end() + 40)]
                tx = _detect_transmission(local_window) or _detect_transmission(name)
                basis = _detect_price_basis(local_window, default_basis)

                seen_names.add(name.lower())
                candidates.append({
                    "name": name,
                    "price_inr": round(price_lakhs * 100000.0, 2),
                    "price_lakhs": price_lakhs,
                    "price_basis": basis,
                    "transmission": tx,
                    "source_name": source_name,
                    "url": url,
                    "citation_idx": idx,
                    "evidence": clause[:220],
                })
    return candidates


def filter_advisor_candidates(
    candidates: List[Dict[str, Any]],
    reqs: Dict[str, Any],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Apply hard budget filter and strict transmission matching.

    Returns (primary_matches, slightly_over_budget, discarded).
    """
    max_price = float(reqs["max_price"]) if reqs.get("max_price") else None
    wanted_tx = reqs.get("transmission")
    if wanted_tx == "Open":
        wanted_tx = None

    primary: List[Dict[str, Any]] = []
    slightly_over: List[Dict[str, Any]] = []
    discarded: List[Dict[str, Any]] = []

    for c in candidates:
        c_tx = c.get("transmission")
        if wanted_tx in ("Automatic", "Manual"):
            # Reject explicit mismatches (e.g., Manual trim when Automatic requested)
            if c_tx and c_tx != wanted_tx and c_tx != "Both":
                discarded.append(c)
                continue
            # Also require explicit matching transmission when verified from the variant/snippet
            if c_tx != wanted_tx and c_tx != "Both":
                discarded.append(c)
                continue

        price = float(c["price_inr"])
        if max_price is not None:
            if price <= max_price:
                primary.append(c)
            elif price <= max_price * 1.15:
                slightly_over.append(c)
            else:
                discarded.append(c)
        else:
            primary.append(c)

    primary.sort(key=lambda x: x["price_inr"], reverse=True)
    slightly_over.sort(key=lambda x: x["price_inr"])
    return primary, slightly_over, discarded


def _emi_summary_for_price(price_inr: float, reqs: Dict[str, Any]) -> Tuple[str, str]:
    """Compute a deterministic EMI note from a retrieved vehicle price with stated assumptions."""
    if reqs.get("down_payment") is not None:
        dp = min(float(reqs["down_payment"]), price_inr * 0.99)
        dp_note = f"₹{dp:,.0f} down payment"
    else:
        dp = round(price_inr * 0.20, 2)
        dp_note = f"20% down payment (₹{dp:,.0f}, assumed)"
    tenure = int(reqs.get("tenure_months") or 60)
    rate = float(reqs.get("rate") if reqs.get("rate") is not None else 9.5)
    calc = EMIEngine.calculate_emi(
        total_price=price_inr,
        down_payment=dp,
        tenure_months=tenure,
        annual_interest_rate=rate,
    )
    en = (
        f"Est. EMI: ₹{calc['monthly_emi']:,.0f}/month "
        f"(assuming {dp_note}, {rate:g}% p.a., {tenure} months)."
    )
    ml = (
        f"കണക്കാക്കിയ EMI: പ്രതിമാസം ₹{calc['monthly_emi']:,.0f} "
        f"({dp_note}, {rate:g}% വാർഷിക പലിശ, {tenure} മാസം)."
    )
    return en, ml


def format_advisor_recommendations(
    primary: List[Dict[str, Any]],
    slightly_over: List[Dict[str, Any]],
    search_query: str,
    reqs: Dict[str, Any],
    ml: bool = False,
) -> str:
    """Phase 3 structured recommendation output (2-3 options) or Zero-Match Fallback."""
    wanted_tx = reqs.get("transmission")
    tx_label = wanted_tx if (wanted_tx and wanted_tx != "Open") else "requested transmission"
    payment = reqs.get("payment")
    usage = reqs.get("usage") or "everyday driving"
    budget_val = float(reqs["max_price"]) if reqs.get("max_price") else 0.0
    budget_str = f"₹{budget_val / 100000:.2f} lakh".rstrip("0").rstrip(".") if budget_val else "your budget"

    if not primary:
        closest = slightly_over[0] if slightly_over else None
        if ml:
            base = (
                f'"{search_query}" എന്ന് വെബ് തിരയൽ നടത്തിയെങ്കിലും ₹{budget_val:,.0f} ബജറ്റിനുള്ളിൽ '
                f"{tx_label} ട്രാൻസ്മിഷനുള്ള വെരിഫൈഡ് കാറുകൾ കണ്ടെത്താനായില്ല."
            )
            if closest:
                base += (
                    f"\n\nഏറ്റവും അടുത്ത ഓപ്ഷൻ: **{closest['name']}** — "
                    f"₹{closest['price_lakhs']:.2f} ലക്ഷം ({closest['price_basis']}, {closest['source_name']} [{closest['citation_idx']}])."
                )
            return base + "\n\nബജറ്റ് അൽപ്പം ഉയർത്തണോ, പ്രീ-ഓൺഡ്/യൂസ്ഡ് കാറുകൾ നോക്കണോ, അതോ ട്രാൻസ്മിഷൻ നിബന്ധന മാറ്റണോ?"

        lines = [
            f'No verified **{tx_label}** cars were found strictly under **{budget_str}** from live search (`{search_query}`).'
        ]
        if closest:
            lines.append(
                f"\n**Closest available option:** {closest['name']} — "
                f"₹{closest['price_lakhs']:.2f} lakh ({closest['price_basis']}, source: {closest['source_name']} [{closest['citation_idx']}])."
            )
        lines.append(
            "\nWould you like to:\n"
            "- Slightly increase your budget?\n"
            "- Consider used / pre-owned options?\n"
            "- Relax the transmission requirement (e.g., include Manual)?"
        )
        return "\n".join(lines)

    top_options = primary[:3]
    sections: List[str] = []
    for idx, item in enumerate(top_options):
        source_label = f"{item['source_name']} [{item['citation_idx']}]"
        if item.get("url"):
            source_label = f"[{item['source_name']}]({item['url']}) [{item['citation_idx']}]"
        price_line = f"₹{item['price_lakhs']:.2f} lakh ({item['price_basis']})"
        rank_tag_en = "Top Pick" if idx == 0 else ("Runner-Up" if idx == 1 else "Alternative")
        rank_tag_ml = "മികച്ച തിരഞ്ഞെടുപ്പ്" if idx == 0 else ("രണ്ടാമത്തെ ഓപ്ഷൻ" if idx == 1 else "മറ്റൊരു ഓപ്ഷൻ")
        verified_tx = item.get("transmission") or tx_label

        if payment == "emi":
            emi_en, emi_ml = _emi_summary_for_price(item["price_inr"], reqs)
            pay_bullet_en = f"Keeps monthly financing comfortable within your {budget_str} ceiling: {emi_en}"
            pay_bullet_ml = f"ബജറ്റിനുള്ളിലെ ലോൺ കണക്ക്: {emi_ml}"
        else:
            pay_bullet_en = f"Stays within your {budget_str} full-payment ceiling so you avoid stretching cash (check local RTO & insurance if listed ex-showroom)."
            pay_bullet_ml = f"{budget_str} ഫുൾ പേയ്‌മെന്റ് ബജറ്റിനുള്ളിൽ (എക്സ്-ഷോറൂം വിലയാണെങ്കിൽ RTO/ഇൻഷുറൻസ് പ്രത്യേകം ചേർക്കുക)."

        tx_bullet_en = (
            f"Since you want {verified_tx.lower()} for {usage}, this exact trim fits your daily driving without stretching past {price_line}."
        )
        tx_bullet_ml = f"{usage} യാത്രയ്ക്ക് {verified_tx} വേരിയന്റ് തിരയുന്നതിനാൽ, {price_line} വിലയിൽ ഇത് നല്ലൊരു ചോയ്സാണ്."

        tradeoff_en = (
            "On-road cost varies with city RTO and insurance — still a smart pick because the core trim stays under budget; compare its exact safety and warranty kit before booking."
            if item["price_basis"] == "ex-showroom"
            else "Entry/mid trims at this price can skip top-end cabin tech — still a practical call for getting a verified match strictly inside your budget."
        )
        tradeoff_ml = (
            "നഗരം അനുസരിച്ച് RTO/ഇൻഷുറൻസ് ചെലവ് മാറാം; എങ്കിലും ബജറ്റിനുള്ളിൽ വിശ്വസനീയമായ ഓപ്ഷനായതിനാൽ ബുക്ക് ചെയ്യുന്നതിന് മുൻപ് കൃത്യമായ വേരിയന്റ് ഫീച്ചറുകൾ ഉറപ്പാക്കാം."
        )

        if ml:
            sections.append(
                f"### {rank_tag_ml}: {item['name']}\n"
                f"- **വിലയും സ്രോതസ്സും:** {price_line} — {source_label}\n"
                f"- **അനുയോജ്യത:**\n"
                f"  - {tx_bullet_ml}\n"
                f"  - {pay_bullet_ml}\n"
                f"- **ഒരു പരിമിതി:** {tradeoff_ml}"
            )
        else:
            sections.append(
                f"### {rank_tag_en}: {item['name']}\n"
                f"- **Price & Source:** {price_line} — {source_label}\n"
                f"- **Why it fits:**\n"
                f"  - {tx_bullet_en}\n"
                f"  - {pay_bullet_en}\n"
                f"- **One trade-off:** {tradeoff_en}"
            )

    if slightly_over:
        alt = slightly_over[0]
        if ml:
            sections.append(
                f"\n**Slightly Over Budget (പരിധിക്കപ്പുറമുള്ളത്):** {alt['name']} — "
                f"₹{alt['price_lakhs']:.2f} ലക്ഷം ({alt['price_basis']}, {alt['source_name']} [{alt['citation_idx']}])."
            )
        else:
            sections.append(
                f"\n**Slightly Over Budget:** {alt['name']} — "
                f"₹{alt['price_lakhs']:.2f} lakh ({alt['price_basis']}, source: {alt['source_name']} [{alt['citation_idx']}])."
            )

    header = (
        f"ലൈവ് വെബ് തിരയൽ (`{search_query}`) അടിസ്ഥാനമാക്കി നിങ്ങളുടെ ആവശ്യത്തിന് ഏറ്റവും ചേരുന്ന ഓപ്ഷൻ:"
        if ml
        else f"Based on live search (`{search_query}`), here is my top verified pick under {budget_str}:"
    )
    if ml:
        closing = (
            "മികച്ച ഓപ്ഷന്റെ പ്രതിമാസ EMI കണക്കാക്കണോ, അതോ രണ്ടാമത്തെ മോഡലുമായി താരതമ്യം ചെയ്യണോ?"
            if len(top_options) > 1
            else "ഈ വേരിയന്റിന്റെ പ്രതിമാസ EMI കണക്കാക്കണോ, അതോ ടെസ്റ്റ് ഡ്രൈവ് ക്രമീകരിക്കണോ?"
        )
    else:
        closing = (
            "Would you like me to calculate the monthly EMI for the top pick, or compare it side-by-side with the runner-up?"
            if len(top_options) > 1
            else "Would you like me to calculate the monthly EMI for this trim, or check test-drive availability?"
        )
    return f"{header}\n\n" + "\n\n".join(sections) + f"\n\n{closing}"
