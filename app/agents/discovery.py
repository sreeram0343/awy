"""Conversation policy for purchase planning. State lives in the SQL checkpoint."""
import re
from typing import Optional

from app.agents.advisor import extract_city_and_price_basis
from app.services.financial.emi_engine import EMIEngine


QUESTIONS = {
    "body_type": ("What kind of vehicle would suit you best, an SUV, hatchback, sedan or something else?",
                  "What kind of vehicle would suit you best, an SUV, hatchback, sedan or something else?"),
    "max_price": ("What on-road budget would you be comfortable with?", "What on-road budget would you be comfortable with?"),
    "fuel_type": ("Which fuel would you prefer, or are you open to suggestions?", "Which fuel would you prefer, or are you open to suggestions?"),
    "transmission": ("Would you prefer manual or automatic?", "Would you prefer manual or automatic?"),
    "usage": ("How would you use it most, for city commutes, family trips or highway driving?",
              "How would you use it most, for city commutes, family trips or highway driving?"),
    "payment": ("Would you like to pay in full or use EMI?", "Would you like to pay in full or use EMI?"),
    "down_payment": ("How much would you like to put down upfront?", "How much would you like to put down upfront?"),
    "monthly_limit": ("What monthly EMI would feel comfortable?", "What monthly EMI would feel comfortable?"),
    "tenure_months": ("How long would you like the loan to run, in years or months?", "How long would you like the loan to run, in years or months?"),
}

NUMBERS = dict(zip(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split(),
    range(21),
))
NUMBERS.update(thirty=30, forty=40, fifty=50, sixty=60, seventy=70, eighty=80, ninety=90)
AMOUNT = re.compile(r"(?<![\d.])(-?\d+(?:\.\d+)?)\s*(lakhs?|lacs?|l|thousand|k|crores?)?(?![a-z])")
SCALES = {"thousand": 1000, "k": 1000, "crore": 10000000, "crores": 10000000}


def _numbers(text: str) -> str:
    def replace(match):
        return str(sum(NUMBERS[word] for word in match[0].split()))

    words = "|".join(NUMBERS)
    # Only normalize ASR homophones in an explicit rupee amount, never "door lock".
    cleaned = re.sub(r"(?<=\d),(?=\d)", "", text).replace("₹", "")
    cleaned = re.sub(r"\b(?:rs\.?|inr)\s*", " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(rf"\b(?:{words})(?: (?:one|two|three|four|five|six|seven|eight|nine))?\b",
                     replace, cleaned)
    cleaned = re.sub(r"(?<=\d)\s+(?:locks?|lacks?|laks?)\s+(?=rupees?\b)", " lakh ", cleaned)
    return re.sub(r"\brupees?\b", "", cleaned)


def needs_budget_unit(text: str, previous: dict) -> bool:
    normalized = _numbers(text.lower()).strip()
    if "budget" not in normalized and previous.get("pending") != "max_price":
        return False
    return bool(re.search(
        r"(?:^|\bbudget\s+(?:(?:to|is|of|around|under)\s+)?)"
        r"\d{1,3}(?:\.\d+)?\s*(?:locks?|lacks?)?\s*[?.!]*$", normalized
    ))


def _finance(text: str, req: dict) -> None:
    """Bind labelled amounts before interpreting a short answer to the pending question."""
    pending = req.get("pending")
    t = _numbers(text)
    if t.strip(".!?") in {"full", "upfront"} or re.search(r"\b(cash|outright|full payment|in full|pay full|full amount|all at once|no (?:emi|loan)|upfront payment)\b", t):
        req["payment"] = "full"
        for key in ("down_payment", "monthly_limit", "tenure_months", "rate"):
            req.pop(key, None)
    elif re.search(r"\b(emi|e m i|loan|financ(?:e|ing)|down ?payment|instalments?)\b", t):
        req["payment"] = "emi"

    if re.search(r"\b(no down ?payment|nothing down)\b", t):
        req["down_payment"] = 0
    for m in AMOUNT.finditer(t):
        before, after = t[:m.start()].rstrip(), t[m.end():].lstrip()
        unit = m[2]
        value = float(m[1]) * (SCALES.get(unit, 100000) if unit else 1)
        if re.match(r"(km|kilomet|star|-star|seater|-seater|people|passengers)", after):
            continue
        if re.match(r"(%|percent|per cent)", after) and (
            "down" in after.split(",")[0] or before.endswith("down payment") or
            (pending == "down_payment" and not re.search(r"interest|rate|annual|apr", t))
        ):
            req["down_payment"] = round(req["max_price"] * value / 100, 2) if req.get("max_price") and 0 <= value < 100 else None
            req["payment"] = "emi"
            continue
        if re.match(r"(%|percent|per cent)", after) or (req.get("rate", 0) is None and not unit):
            if 0 <= value <= 50:
                req["rate"] = value
            else:
                req["rate"] = None
            continue
        years = re.match(r"(years?|yrs?)", after)
        if years or re.match(r"(months?\b|mos?\b)", after) or (
            pending == "tenure_months" and not unit and not after.strip(".!?")
        ):
            months = value * (12 if years or (not after.strip(".!?") and value <= 10) else 1)
            req["tenure_months"] = int(months) if 1 <= months <= 120 and months.is_integer() else None
            continue
        down = r"(?:down(?: ?payment)?|dp|upfront)"
        monthly = r"(?:monthly(?: emi)?|emi|per month|a month|/month)"
        link = r"(?:\s+(?:of|is|around|about|up to|to|at|would be))?\s*[:=]?$"
        if re.search(r"(?:budget|price|cost)" + link, before) or after.startswith("budget"):
            key = "max_price"
        elif re.match(down, after) or re.search(down + link, before):
            key = "down_payment"
        elif re.match(monthly, after) or re.search(monthly + r"(?: under| below)?" + link, before):
            key = "monthly_limit"
        elif pending in ("down_payment", "monthly_limit") and (unit or value >= 1000 or not after.strip(".!? ")):
            key = pending
        elif pending == "max_price" and not after.strip(".!? "):
            key = pending
        elif unit or value >= 10000:
            key = "max_price"
        else:
            continue
        if key == "max_price" and not unit and 0 < value < 1000:
            # Never replace a vehicle budget with a bare number missing its scale.
            continue
        if key in ("monthly_limit", "down_payment"):
            req["payment"] = "emi"
        req[key] = value if 0 <= value <= 1e10 and (value or key == "down_payment") else None


def collect(text: str, previous: dict) -> dict:
    t = text.lower().strip()
    t = re.sub(r"\bnot (?:an? )?(?:petrol|diesel|manual|automatic|suv|sedan|hatchback)\b", "", t)
    req = dict(previous)
    for key, choices in {
        "body_type": {"SUV": "suvs?|s u v", "Sedan": "sedans?", "Hatchback": "hatchbacks?|hatch",
                      "MPV": "mpv|muv|minivan", "Crossover": "crossover", "Motorcycle": "bikes?|motorcycles?", "Scooter": "scooter"},
        "fuel_type": {"Hybrid": "hybrid", "Electric": "ev|electric",
                      "Petrol": "petrol|gasoline", "Diesel": "diesel", "CNG": "cng"},
        "transmission": {"Automatic": "automatic|amt|cvt|dct", "Manual": "manual"},
    }.items():
        for label, pattern in choices.items():
            if re.search(rf"(?<![a-z])(?:{pattern})(?![a-z])", t):
                req[key] = label
                break
    if re.search(r"family", t):
        req["family_use"] = True
    km = re.search(r"(\d{1,4})\s*(?:km|kilomet)", t)
    if km and re.search(r"daily|day", t):
        req["daily_km"] = int(km[1])
    usage = [label for label, pattern in (
        ("city", "city|traffic|urban"), ("highway", "highway|long (?:trip|drive)"),
        ("commuting", "commut|office|work|daily|every day"), ("family", "family"),
        ("weekends", "weekend"), ("business", "commercial|business"),
    ) if re.search(pattern, t)]
    if usage:
        req["usage"] = ", ".join(usage)
    pending = req.get("pending")
    if pending in ("body_type", "fuel_type", "transmission", "usage") and re.search(
        r"\b(any|either|open|unsure|not sure|no preference|flexible)\b", t
    ):
        req[pending] = "Open"
    if pending == "usage" and not usage and re.search(r"school|errands|shopping|short trips|road trips|rural|village|mountain|off.road", t):
        req["usage"] = "local trips"
    _finance(t, req)
    req = extract_city_and_price_basis(text, req)
    return req


def respond(req: dict, ml: bool = False) -> str:
    """Return the next question, or advice using the customer's on-road ceiling."""
    if req.get("payment") == "emi" and req.get("rate", 9.5) is None:
        return "What annual rate should I use, between 0 and 50%?"
    if req.get("max_price") and (req.get("down_payment") or 0) >= req["max_price"]:
        req.pop("down_payment", None)
        req["pending"] = "down_payment"
        return ("That covers the whole budget. What smaller down payment should I use for EMI?")
    previous = req.get("pending")
    for key, questions in QUESTIONS.items():
        if key == "down_payment" and req["payment"] == "full":
            break
        if req.get(key) is None:
            req["pending"] = key
            question = questions[int(ml)]
            if ml or previous == key:
                return question
            if key == "fuel_type":
                return f"I’ll keep the total within ₹{req['max_price']:,.0f}. {question}"
            if key == "monthly_limit":
                return f"That leaves ₹{req['max_price'] - req['down_payment']:,.0f} to finance at your budget. {question}"
            return question

    req.pop("pending", None)
    price = req["max_price"]
    profile = " ".join(req[k] for k in ("fuel_type", "transmission", "body_type") if req[k] != "Open")
    if req["fuel_type"] == "Electric":
        advice = "Check reliable charging near home and along your usual route."
    elif "city" in req["usage"]:
        advice = "In city traffic, test low-speed comfort and parking visibility."
    elif "highway" in req["usage"]:
        advice = "For highway trips, check seat support and crash safety ratings."
    elif "family" in req["usage"]:
        advice = "Bring your family to check rear-seat comfort and luggage space."
    else:
        advice = "Try your usual route and check passenger comfort and running costs."
    if req["payment"] == "full":
        return (f"For your {profile or 'vehicle'} paid in full, keep registration and insurance within ₹{price:,.0f}. {advice}")
    months, rate = req["tenure_months"], req.get("rate", 9.5)
    result = EMIEngine.calculate_emi(price, down_payment=req["down_payment"], tenure_months=months, annual_interest_rate=rate)
    emi, principal = result["monthly_emi"], result["principal_loan_amount"]
    gap = emi - req["monthly_limit"]
    fit = (f"That's ₹{gap:,.2f} above your monthly limit. Consider a lower on-road price."
           if gap > 0 else "That fits your monthly limit. Leave room for running costs.")
    return (f"At your {profile or 'vehicle'} budget of ₹{price:,.0f}, you'd borrow ₹{principal:,.0f}. "
            f"Assuming {rate:g}% annually for {months} months, estimated EMI is ₹{emi:,.2f}. {fit} {advice}")


def is_greeting_only(text: str) -> bool:
    """Detect greetings or small-talk queries without specific vehicle criteria."""
    t = re.sub(r"[^\w\s\u0d00-\u0d7f]", "", text.lower()).strip()
    if not t:
        return True
    greetings = (
        r"^(hi+|hello+|hey+|good (?:morning|afternoon|evening)|namaste|namaskaram|"
        r"how are you(?: today)?|whats up|what's up|who are you|what can you do|"
        r"help me|hello awy|hi awy)$"
    )
    if re.match(greetings, t):
        return True
    if re.match(r"^(?:thanks|thank you|ok thanks|okay thanks|cheers)$", t):
        return True
    # Short greeting + "how are you" phrases
    if re.match(r"^(?:hi|hello|hey)\b", t) and len(t.split()) <= 6 and not re.search(
        r"\b(suv|sedan|hatchback|car|bike|ev|electric|petrol|diesel|emi|lakh|budget|price|service|test drive)\b",
        t,
    ):
        return True
    return False


def is_recommendation_or_comparison(text: str) -> bool:
    """Detect open-ended recommendation, comparison, vehicle list, or model-specific queries."""
    t = text.lower().strip()
    if t == "show matching vehicles":
        return False
    if re.search(r"\b(compare|vs\.?|versus|difference between|better between)\b", t):
        return True
    has_vehicle_noun = bool(
        re.search(
            r"\b(car|cars|suv|suvs|sedan|sedans|hatchback|hatchbacks|bike|bikes|scooter|scooters|"
            r"ev|evs|electric|hybrid|vehicle|vehicles|venhicles|vehciles|vehicals|models?|"
            r"nexon|punch|creta|seltos|brezza|swift|baleno|fronx|elevate|city|verna|harrier|"
            r"safari|xuv|scorpio|thar|tiago|altroz|innova|carens|ertiga|fortuner|victoris|classic|hunter|activa)\b"
            r"",
            t,
        )
    )
    if not has_vehicle_noun:
        return False
    if re.search(
        r"\b(which|what|best|top|suggest|recommend|shortlist|list|options|available|tell me about|"
        r"pros and cons|worth buying|review of|can i have|can you show|give me|cars under|vehicles (?:under|of|around|in))\b",
        t,
    ):
        return True
    return False


def build_recommendation_search_query(text: str, reqs: dict) -> str:
    """Normalize conversational or typo-prone queries into clean Indian automotive search queries."""
    t = re.sub(r"\b(venhicles|vehciles|vehicals)\b", "vehicles", text.lower().strip())
    if re.search(r"\b(list|options|suggest|recommend|best|top|cars|vehicles)\b", t) and reqs.get("max_price") and not re.search(
        r"\b(nexon|punch|creta|seltos|brezza|swift|baleno|fronx|elevate|city|verna|harrier|safari|xuv|scorpio|thar|tiago|altroz|innova|carens|ertiga|fortuner)\b",
        t,
    ):
        lakhs = reqs["max_price"] / 100000
        price_str = f"{int(lakhs)} lakh" if lakhs.is_integer() else f"{lakhs:.1f} lakh"
        body = reqs.get("body_type") or "cars"
        fuel = f"{reqs['fuel_type']} " if reqs.get("fuel_type") and reqs["fuel_type"] != "Open" else ""
        return f"best {fuel}{body} under {price_str} in India".strip()
    if "india" not in t:
        return f"{t} India"
    return t


def is_direct_finance_query(text: str, prior: Optional[dict] = None) -> bool:
    """Detect standalone on-road price or EMI estimation questions outside an active EMI step."""
    t = text.lower().strip()
    prior = prior or {}
    if prior.get("max_price") and re.search(r"\b(down payment|monthly|tenure|years?|months?)\b", t):
        return False
    has_on_road = bool(re.search(r"\b(on[- ]?road|rto)\b", t))
    has_amount = bool(AMOUNT.search(_numbers(t)))
    return bool(has_on_road and has_amount)


def greeting_reply(req: dict, ml: bool = False) -> str:
    """Respond warmly like a human advisor while guiding the conversation naturally."""
    if not req.get("body_type"):
        req["pending"] = "body_type"
        return "Hi there! I'm doing great, thanks for asking. I'm AWY, your automotive advisor—I can help you compare cars or bikes, estimate on-road prices and EMIs, or arrange a test drive. What kind of vehicle would suit you best, an SUV, hatchback, sedan or something else?"
    return respond(req, ml)


def is_fact_question(text: str) -> bool:
    """Limit background grounding to factual automotive questions, never preference turns."""
    t = text.lower()
    if re.search(r"@|\d[\d -]{8,}|\b(emi|down payment|my budget|phone|email)\b", t):
        return False
    if re.search(r"\b(show|list|find|recommend|shortlist)\b", t):
        return False
    topic = re.search(
        r"\b(mileage|airbags?|boot space|ncap|ev range|charging time|road tax|ex[- ]showroom|"
        r"fuel prices?|petrol prices?|diesel prices?|car prices?|vehicle specs?)\b", t
    )
    pricing = re.search(r"\b(price|cost|specs?)\b", t) and re.search(
        r"\b(car|suv|bike|sedan|hatchback|scooter|motorcycle|vehicle|ev|hybrid|diesel|petrol)\b", t
    )
    return bool((topic or pricing) and re.search(
        r"^(what|how|does|is |are |can you|check|search|look up)|\b(latest|current)\b", t
    ))
