"""Lightweight spoken-text normalizer for natural ElevenLabs TTS pronunciation.

Converts Indian currency symbols/shorthand (₹, Rs, Rs., INR), raw 5+ digit numbers,
automotive abbreviations (kmpl, AMT, AT, CVT, DCT), slashes, and markdown formatting
into natural spoken phrasing right before speech synthesis.
"""
from __future__ import annotations

import re

_MD_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)]+)\)")
_CITATION_RE = re.compile(r"\s*\[\d+\]")
_URL_RE = re.compile(r"https?://\S+")

# Currency prefix followed by a number + optional scale unit (lakh/crore/thousand)
_CURRENCY_WITH_UNIT_RE = re.compile(
    r"(?:₹|\bRs\.?\s*|\bINR\s*)(\d+(?:,\d+)*(?:\.\d+)?)\s*(crores?|lakhs?|lacs?|thousands?|k\b)",
    re.IGNORECASE,
)

# Currency prefix followed by a Malayalam scale unit (e.g., ₹9.40 ലക്ഷം)
_CURRENCY_ML_UNIT_RE = re.compile(
    r"(?:₹|\bRs\.?\s*|\bINR\s*)(\d+(?:,\d+)*(?:\.\d+)?)(?!\d|\.\d)\s*(ലക്ഷം|കോടി|ആയിരം)",
    re.IGNORECASE,
)

# Currency prefix followed by a raw number (e.g., Rs 500000, ₹8,50,000, ₹12,000, ₹25,202.23)
_CURRENCY_RAW_RE = re.compile(
    r"(?:₹|\bRs\.?\s*|\bINR\s*)(\d+(?:,\d+)*(?:\.\d+)?)(?!\d|\.\d)(?!\s*(?:crores?|lakhs?|lacs?|thousands?|rupees?|ലക്ഷം|കോടി|ആയിരം))",
    re.IGNORECASE,
)

# Bare large Indian currency/price integer/decimal (>= 10000 without currency symbol)
_RAW_LARGE_NUM_RE = re.compile(r"(?<![\w.])(\d{1,3}(?:,\d{2,3})+|\d{5,9})(?:\.\d{1,2})?(?![\w])")

_MALAYALAM_RE = re.compile(r"[\u0d00-\u0d7f]")


def _trim_num(val: float) -> str:
    if abs(val - round(val)) < 0.005:
        return str(int(round(val)))
    return f"{val:.2f}".rstrip("0").rstrip(".")


def _indian_spoken_amount(num: float) -> str:
    """Convert an INR figure into concise natural spoken phrasing."""
    if num >= 10_000_000:
        return f"{_trim_num(num / 10_000_000)} crore"
    if num >= 100_000:
        return f"{_trim_num(num / 100_000)} lakh"
    if num >= 1_000:
        thousands = int(num // 1000)
        rem = int(round(num % 1000))
        if rem == 0:
            return f"{thousands} thousand"
        if rem % 100 == 0:
            return f"{thousands} thousand {rem // 100} hundred"
        return f"{thousands} thousand {rem}"
    return _trim_num(num)


def _format_currency_with_unit(match: re.Match[str]) -> str:
    raw_num = match.group(1).replace(",", "")
    unit_raw = match.group(2).lower()
    if unit_raw.startswith("crore"):
        unit = "crore"
    elif unit_raw.startswith(("lakh", "lac")):
        unit = "lakh"
    else:
        unit = "thousand"
    try:
        val = float(raw_num)
        return f"{_trim_num(val)} {unit} rupees"
    except ValueError:
        return f"{raw_num} {unit} rupees"


def _format_currency_raw(match: re.Match[str]) -> str:
    raw_num = match.group(1).replace(",", "")
    try:
        val = float(raw_num)
    except ValueError:
        return f"{raw_num} rupees"
    return f"{_indian_spoken_amount(val)} rupees"


def _format_large_raw(match: re.Match[str]) -> str:
    token = match.group(0)
    raw = token.replace(",", "")
    try:
        val = float(raw)
    except ValueError:
        return token
    if val >= 10_000:
        return _indian_spoken_amount(val)
    return token


def format_for_tts(text: str) -> str:
    """Normalize display text into natural, pronunciation-safe text for ElevenLabs TTS."""
    if not text:
        return ""

    out = str(text)
    is_ml = bool(_MALAYALAM_RE.search(out))

    # 1. Strip markdown formatting, URLs, and inline numeric citations
    out = _MD_LINK_RE.sub(r"\1", out)
    out = _CITATION_RE.sub("", out)
    out = _URL_RE.sub("", out)
    out = re.sub(r"^#{1,6}\s*", "", out, flags=re.MULTILINE)
    out = re.sub(r"^\s*[•\-*]\s+", "", out, flags=re.MULTILINE)
    out = out.replace("**", "").replace("__", "").replace("`", "")

    # 2. Convert Indian currency expressions (Rs 500000, ₹8,50,000, ₹12,000, Rs. 9.40 lakh)
    out = _CURRENCY_WITH_UNIT_RE.sub(_format_currency_with_unit, out)
    out = _CURRENCY_ML_UNIT_RE.sub(lambda m: f"{m.group(1)} {m.group(2)}", out)
    out = _CURRENCY_RAW_RE.sub(_format_currency_raw, out)
    out = _RAW_LARGE_NUM_RE.sub(_format_large_raw, out)

    if is_ml:
        # Clean remaining symbols/slashes while preserving Malayalam text intact
        out = out.replace("₹", "രൂപ ").replace("—", ", ").replace("–", ", ")
        out = re.sub(r"\s+", " ", out).strip()
        return out

    # 3. Expand automotive units & rate expressions
    out = re.sub(r"\b(\d+(?:\.\d+)?)\s*(?:kmpl|km/l|km per l)\b", r"\1 kilometers per liter", out, flags=re.IGNORECASE)
    out = re.sub(r"\b(\d+(?:\.\d+)?)\s*km/day\b", r"\1 kilometers per day", out, flags=re.IGNORECASE)
    out = re.sub(r"\b(\d+(?:\.\d+)?)\s*km\b", r"\1 kilometers", out, flags=re.IGNORECASE)
    out = re.sub(r"/\s*(?:month|mo)\b", " per month", out, flags=re.IGNORECASE)
    out = re.sub(r"/\s*(?:year|yr)\b|\bp\.a\.", " per year", out, flags=re.IGNORECASE)
    out = re.sub(r"\b(?:Rs\.?|INR)\b", "rupees", out, flags=re.IGNORECASE)
    out = out.replace("₹", "rupees ")

    # 4. Expand gearbox acronyms cleanly for spoken delivery
    out = re.sub(r"\b(?:AMT|CVT|DCT|DCA|e-?CVT)\b", "automatic", out, flags=re.IGNORECASE)
    out = re.sub(r"\bAT\b", "automatic", out)
    out = re.sub(r"\bMT\b", "manual", out)
    out = re.sub(r"\bEst\.\s*", "estimated ", out, flags=re.IGNORECASE)

    # 5. Replace remaining slashes between words with " or " so TTS never reads "slash"
    out = re.sub(r"(?<=[A-Za-z])\s*/\s*(?=[A-Za-z])", " or ", out)
    out = re.sub(r"\b(automatic|manual)\s+or\s+\1\b", r"\1", out, flags=re.IGNORECASE)
    out = out.replace("—", ", ").replace("–", ", ")
    out = re.sub(r"\s*;\s*", ". ", out)
    out = re.sub(r"\s+", " ", out).strip()
    return out
