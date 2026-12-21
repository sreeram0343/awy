"""Reviewed regional price references. These are never stock or dealer quotes."""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Car:
    body: str
    name: str
    manual: tuple[str, int]
    automatic: tuple[str, int]
    source: str
    check: str


AUTO = "https://www.autocarindia.com/cars/"
CARS = (
    Car("Sedan", "Maruti Suzuki Dzire", ("LXi MT", 747000), ("VXi AMT", 914000),
        AUTO + "maruti-suzuki/dzire/price-in-kochi/",
        "382 L boot. Try loading your usual bags and check rear legroom."),
    Car("Sedan", "Honda Amaze", ("V MT", 912000), ("V CVT", 1037000),
        "https://www.carwale.com/honda-cars/amaze/price-in-kochi/",
        "416 L boot. Check whether the extra luggage room is worth the premium."),
    Car("SUV", "Hyundai Exter", ("HX2 MT", 685000), ("HX3 AMT", 823000),
        AUTO + "hyundai/exter/price-in-kochi", "Check rear-seat width with everyone aboard."),
    Car("SUV", "Tata Punch", ("Smart MT", 684000), ("Pure Plus AMT", 919000),
        AUTO + "tata/punch/price-in-kochi/", "Try the ride over speed bumps with rear passengers."),
    Car("Hatchback", "Maruti Suzuki Swift", ("LXi MT", 688000), ("VXi AMT", 840000),
        AUTO + "maruti-suzuki/swift/price-in-kochi", "Try parking in a tight space and check the boot with bags."),
    Car("Hatchback", "Hyundai i20", ("Era MT", 707000), ("Sportz IVT", 1044000),
        AUTO + "hyundai/i20/price-in-ernakulam", "Check visibility and rear knee room with the driver's seat set."),
)


def matches(req: dict) -> list[dict]:
    budget = req.get("max_price")
    if (not budget or req.get("fuel_type") not in (None, "Open", "Petrol")
            or req.get("price_basis") == "ex-showroom"
            or req.get("city") not in (None, "Kerala", "Kochi")):
        return []
    rows = []
    for car in CARS:
        if car.body != req.get("body_type"):
            continue
        variant, price = car.automatic if req.get("transmission") == "Automatic" else car.manual
        if price > budget:
            continue
        rows.append(dict(name=car.name, variant=variant, price=price, source=car.source,
                         check=car.check, headroom=round(budget - price)))
    return sorted(rows, key=lambda row: row["price"])


def follow_up(text: str) -> bool:
    return bool(re.fullmatch(
        r"(?:compare (?:them|these|both|the two|these two)|which (?:one|is better|would you pick)"
        r"|too expensive|cheaper|show (?:me )?(?:my |the )?(?:cars|options|shortlist)|suggest cars|which car should i buy"
        r"|what should i ask the dealer|dealer checklist|which is cheaper)[?.!]*",
        text.strip(), re.I))


def advise(req: dict, text: str, question: str, ml: bool) -> tuple[str, list]:
    rows = matches(req)
    follow = follow_up(text)
    if not rows:
        if req.get("body_type") and req.get("max_price") and (follow or req.get("payment") == "full"):
            return (("ഈ നിബന്ധനകൾക്ക് ഉറപ്പുള്ള വില ലഭ്യമല്ല. വെബ് തിരയൽ ഉപയോഗിച്ച് പ്രാദേശിക വില പരിശോധിക്കാം."
                     if ml else "I have no verified local price matching all those preferences. Keep your limit. "
                     "Use Web Search with your city for local options, or ask for a written on-road quote."), [])
        return question, []
    first, *rest = rows
    name = first["name"]
    other = rest[0]["name"] if rest else ""
    gap = rest[0]["price"] - first["price"] if rest else 0
    stage = req.get("pending")
    if ml:
        intro = f"ആദ്യം {name} നോക്കാം. കൊച്ചിയിലെ ഏകദേശ ഓൺ റോഡ് വില ₹{first['price']:,}."
        if other:
            intro += f" {other} കൂടി താരതമ്യം ചെയ്യാം."
        return f"{intro} {question}", rows
    if re.search(r"dealer|checklist", text, re.I):
        return (f"For the {name}, ask for a written cash price with registration, insurance and optional "
                "extras separated. Compare insurance independently. Confirm the build month and refundable "
                "booking terms in writing before paying."), rows
    if re.search(r"cheaper|too expensive", text, re.I):
        return (f"The lowest estimate here is the {name} {first['variant']} at ₹{first['price']:,} on-road "
                "in Kochi. Skip optional accessories. What lower all-in limit should I use?"), rows
    if stage in ("down_payment", "monthly_limit", "tenure_months") and not follow:
        return question, []
    if req.get("payment") == "emi" and not follow:
        return question, rows
    if stage in ("fuel_type", "transmission") and not follow:
        if stage == "transmission":
            return question, []
        return (f"I’d start with the {name}" + (f" and {other}" if other else "") +
                f". These are petrol examples using Kochi on-road estimates. {question}"), rows
    family = req.get("family_use") or "family" in (req.get("usage") or "")
    automatic = req.get("transmission") == "Automatic"
    if other and req["body_type"] == "Sedan" and (family or follow):
        reason = (f"The {other} gives you 34 litres more boot space than the {name} for about ₹{gap/100000:.2f} lakh extra. "
                  "Try your luggage and check rear-seat comfort before paying the difference.")
    elif other and automatic and req["body_type"] in ("Sedan", "Hatchback"):
        reason = (f"Compare the {name} AMT with the {other} {rest[0]['variant'].split()[-1]} "
                  "in slow traffic. Check how smooth each feels when pulling away.")
    elif other:
        reason = f"Compare it with the {other}, about ₹{gap:,} more. {rest[0]['check']}"
    else:
        reason = first["check"]
    lead = f"I’d test the {name} {first['variant']} first, around ₹{first['price']:,} on-road in Kochi. "
    if follow:
        return lead + reason, rows
    if req.get("payment") == "full":
        if "highway" in (req.get("usage") or ""):
            reason += " Check seat support at highway speeds."
        return (lead + f"That leaves ₹{first['headroom']/100000:.2f} lakh of your budget. " +
                reason + " For a car paid in full, get an itemised cash quote and remove unwanted add-ons."), rows
    if stage == "payment":
        return reason + " If you’d like a cost comparison, would you pay in full or use EMI?", rows
    return lead + reason + " " + question, rows
