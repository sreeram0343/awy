import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.checkpointer import sql_checkpoint_store
from app.agents import discovery
from app.agents.state import AWYGraphState
from app.core.logging import logger
from app.models.agent_ops import AgentRun
from app.models.customer import Customer
from app.services.catalog_service import catalog_service
from app.services.memory_service import memory_service
from app.services.ownership_service import ownership_service
from app.services.query_parser import QueryParser
from app.tools.registry import ExecutionContext, sanitize_untrusted_text, tool_executor


def _is_malayalam(text: str, language: str) -> bool:
    return language == "ml" or any("\u0d00" <= ch <= "\u0d7f" for ch in text)


def _extract_requirements(text: str, prev_reqs: Dict[str, Any]) -> Dict[str, Any]:
    """Deterministic English + Malayalam constraint and financial parameter extractor."""
    reqs = dict(prev_reqs or {})
    parsed = QueryParser.parse_query(text)
    t = text.lower()

    if re.search(r"\b(?:motorcycles?|bikes?|2w)\b|ബൈക്ക്", t) and reqs.get("category") == "4W":
        reqs = {}
    if re.search(r"\b(?:cars?|suvs?|4w)\b|കാർ", t) and reqs.get("category") == "2W":
        reqs = {}
    if parsed.max_price is not None:
        reqs["max_price"] = parsed.max_price
    if parsed.min_price is not None:
        reqs["min_price"] = parsed.min_price
    if parsed.fuel_type:
        reqs["fuel_type"] = parsed.fuel_type
    if parsed.body_type:
        reqs["body_type"] = parsed.body_type
    if parsed.min_ncap_rating is not None:
        reqs["min_ncap"] = parsed.min_ncap_rating

    # Malayalam / English price extraction ("15 ലക്ഷം രൂപയ്ക്ക് താഴെ", "under 15 lakh")
    ml_price = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*(?:ലക്ഷം|ലക്ഷ)", text)
    if ml_price and ("താഴെ" in text or "കുറവ" in text or "ബജറ്റ്" in text or "under" in t):
        reqs["max_price"] = float(ml_price.group(1)) * 100000.0

    # Transmission detection (English + Malayalam)
    if re.search(r"\b(?:automatic|amt|cvt|dct|dca)\b", t) or re.search(r"\bAT\b", text) or "ഓട്ടോമാറ്റിക്" in text:
        reqs["transmission"] = "Automatic"
    elif "manual" in t or "മാനുവൽ" in text:
        reqs["transmission"] = "Manual"

    # Body type / safety Malayalam cues
    if "suv" in t or "എസ്‌യുവി" in text or "എസ്യുവി" in text:
        reqs["body_type"] = "SUV"
    if any(k in t for k in ["safety", "safe", "ncap"]) or "സുരക്ഷ" in text:
        reqs.setdefault("min_ncap", 4)
    if any(k in t for k in ["mileage", "efficient", "fuel economy"]) or "മൈലേജ്" in text:
        reqs["prefer_mileage"] = True

    # Category / usage cues
    if any(k in t for k in ["motorcycle", "bike", "two wheeler", "two-wheeler", "2w", "ബൈക്ക്"]):
        reqs["category"] = "2W"
    elif any(k in t for k in ["car", "suv", "hatchback", "sedan", "family car", "കാർ"]):
        reqs["category"] = "4W"

    if "family" in t or "കുടുംബം" in text:
        reqs["family_use"] = True

    km_match = re.search(r"([0-9]+(?:\.[0-9]+)?)\s*(?:km|kms|kilometres?|kilometers?|കിലോമീറ്റർ)\s*(?:a\s*day|per\s*day|every\s*day|daily)?", t)
    if km_match:
        reqs["daily_km"] = float(km_match.group(1))

    # Finance parameter extraction ("3 lakh down payment for 5 years", "three lakh down payment")
    word_nums = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "ten": 10}
    dp_match = re.search(
        r"([0-9]+(?:\.[0-9]+)?|one|two|three|four|five|six|seven|ten)\s*(?:lakh|lakhs|lac|l|ലക്ഷം)\s*(?:down\s*payment|dp)?",
        t,
    )
    if dp_match and ("down" in t or "payment" in t or "ഡൗൺ" in text):
        raw = dp_match.group(1)
        val = float(word_nums.get(raw, raw)) * 100000.0
        reqs["down_payment"] = val

    yr_match = re.search(r"([0-9]+|one|two|three|four|five|six|seven)\s*(?:years?|yrs?|വർഷം)", t)
    if yr_match:
        raw_y = yr_match.group(1)
        reqs["tenure_months"] = int(word_nums.get(raw_y, raw_y)) * 12

    return reqs


def _classify_intent(text: str) -> str:
    t = text.lower()
    if any(k in t for k in ["complaint", "poor service", "poor dealership", "bad service", "billing issue", "defect", "dispute", "പരാതി"]):
        return "customer_resolution"
    if any(k in t for k in ["service appointment", "book service", "schedule service", "test drive", "book a drive", "schedule a drive", "appointment", "slot", "ടെസ്റ്റ് ഡ്രൈവ്"]):
        return "appointment_coordination"
    if any(k in t for k in ["service due", "next service", "when should i service", "service my vehicle", "maintenance", "warranty", "recall", "brake fail", "airbag warning", "smoke from", "സർവീസ്", "വാറന്റി"]):
        return "ownership_support"
    if any(k in t for k in ["human", "advisor", "agent", "representative", "manager", "call me", "talk to someone", "staff"]):
        return "human_handoff"
    if any(k in t for k in ["emi", "loan", "finance", "on-road", "on road", "down payment", "installment", "ഇഎംഐ", "ലോൺ"]):
        return "finance"
    if any(k in t for k in ["compare", " vs ", "versus", "difference", "താരതമ്യം"]):
        return "vehicle_comparison"
    if any(k in t for k in ["quote", "callback", "contact me", "buy within", "lead"]):
        return "lead_qualification"
    if any(k in t for k in ["should i buy", "worth it", "pros and cons", "suitable", "recommend between", "advice"]):
        return "customer_advocacy"
    if any(k in t for k in ["under", "below", "budget", "looking for", "need an", "need a", "show me", "find", "recommend a", "daily commut", "automatic", "ഓട്ടോമാറ്റിക്", "വേണം", "താഴെ"]):
        return "vehicle_discovery"
    if any(k in t for k in ["price", "mileage", "range", "ncap", "safety", "boot", "specs", "feature", "creta", "nexon", "xuv700", "punch", "vitara", "വില", "മൈലേജ്"]):
        return "vehicle_knowledge"
    return "general"


class AWYOrchestrator:
    """
    Real LangGraph multi-agent orchestrator coordinating 10 specialist nodes
    via the typed, permission-checked ToolExecutor.
    """

    def __init__(self):
        self._memory_saver = MemorySaver()

    def _build_graph(self, db: AsyncSession, ctx: ExecutionContext):
        async def supervisor_node(state: AWYGraphState) -> Dict[str, Any]:
            step = state.get("step_count", 0) + 1
            max_steps = state.get("max_steps", 8)
            if step > max_steps:
                return {
                    "step_count": step,
                    "active_agent": "verification_handoff",
                    "route_target": "verification_handoff",
                    "needs_handoff": True,
                    "error_info": "Execution step budget reached; escalating safely.",
                }

            text = state.get("user_input", "")
            intent = _classify_intent(text)
            prior = state.get("customer_requirements") or {}
            t = text.lower()
            explicit_matches = bool(re.search(r"\b(show|list|find) (?:me )?(?:matching vehicles|matches|matching cars)\b", t))
            if explicit_matches and intent in {"vehicle_discovery", "general", "vehicle_knowledge", "finance"}:
                intent = "vehicle_discovery"
            elif intent in {"general", "vehicle_discovery", "finance", "customer_advocacy", "vehicle_knowledge"}:
                selected = state.get("selected_vehicles")
                specific = (
                    (intent == "finance" and selected and re.search(r"calculate|estimate|on.road", t))
                    or (intent == "customer_advocacy" and selected)
                    or (intent == "vehicle_knowledge" and re.search(r"creta|nexon|xuv700|punch|vitara", t))
                )
                if not specific:
                    reqs = discovery.collect(text, prior)
                    ml = _is_malayalam(text, state.get("language", "en"))
                    reply = discovery.respond(reqs, ml)
                    if re.search(r"\b(web search|search (?:the )?(?:web|internet|online)|google it|look online)\b", t):
                        reply = ("ലൈവ് വെബ് തിരയൽ ലഭ്യമല്ല. " if ml else "Live web search isn't available here. ") + reply
                    return {
                        "step_count": step, "current_intent": "vehicle_discovery",
                        "customer_requirements": reqs, "budget": reqs.get("max_price"),
                        "active_agent": "vehicle_discovery", "route_target": "verification_handoff",
                        "selected_vehicles": [], "final_response": reply,
                    }
            reqs = _extract_requirements(text, prior) if intent in {"vehicle_discovery", "finance"} else prior
            if intent == "vehicle_discovery":
                reqs = {k: v for k, v in reqs.items() if v != "Open"}
            budget = reqs.get("max_price") or state.get("budget")

            route_map = {
                "vehicle_discovery": "vehicle_discovery",
                "vehicle_comparison": "vehicle_knowledge",
                "vehicle_knowledge": "vehicle_knowledge",
                "finance": "finance",
                "lead_qualification": "lead_qualification",
                "appointment_coordination": "appointment_coordination",
                "customer_advocacy": "customer_advocacy",
                "ownership_support": "ownership_support",
                "customer_resolution": "customer_resolution",
                "human_handoff": "verification_handoff",
                "general": "vehicle_knowledge",
            }
            target = route_map.get(intent, "vehicle_knowledge")
            return {
                "step_count": step,
                "current_intent": intent,
                "customer_requirements": reqs,
                "budget": budget,
                "active_agent": target,
                "route_target": target,
                "needs_handoff": intent == "human_handoff",
            }

        async def vehicle_discovery_node(state: AWYGraphState) -> Dict[str, Any]:
            reqs = state.get("customer_requirements") or {}
            tool_args: Dict[str, Any] = {
                "dealership_id": state["dealership_id"],
                "max_price": reqs.get("max_price"),
                "min_price": reqs.get("min_price"),
                "fuel_type": reqs.get("fuel_type"),
                "body_type": reqs.get("body_type"),
                "min_ncap": reqs.get("min_ncap"),
                "category": reqs.get("category"),
                "limit": 50,
                "transmission": reqs.get("transmission"),
                "min_seating": 5 if reqs.get("family_use") else None,
            }
            res = await tool_executor.execute(db, "search_vehicles", tool_args, ctx)
            tool_results = list(state.get("tool_results") or [])
            tool_results.append(res.model_dump())

            candidates = (res.data or {}).get("vehicles", []) if res.status == "success" else []
            exact_matches = list(candidates)

            # Rank by NCAP safety + mileage/EV range (weight efficiency higher when daily commute is high)
            daily_km = float(reqs.get("daily_km") or 0.0)
            exact_matches.sort(
                key=lambda v: (
                    v.get("ncap_rating") or 0,
                    (v.get("ev_range_km") or 0) / 15.0 if daily_km >= 40 else 0,
                    v.get("mileage_kpl") or (v.get("ev_range_km") or 0) / 20.0,
                ),
                reverse=True,
            )

            advocacy_notes = list(state.get("advocacy_notes") or [])
            if daily_km >= 35 and exact_matches:
                monthly_km = round(daily_km * 26)
                advocacy_notes.append(
                    f"For ~{int(daily_km)} km/day (~{monthly_km:,} km/month), compare running-cost efficiency: "
                    "EV or strong-hybrid/high-mileage trims reduce monthly fuel spend compared to heavier turbo-petrol options."
                )
            if reqs.get("family_use") and exact_matches:
                advocacy_notes.append(
                    "Prioritizing 5-seat safety ratings, airbags, and automatic ease for daily family commuting; compare rear-seat comfort and service proximity rather than paying extra for cosmetic trim packages."
                )

            return {
                "active_agent": "vehicle_discovery",
                "selected_vehicles": exact_matches[:5],
                "retrieved_evidence": [
                    {
                        "source": v.get("verified_source", "Catalog"),
                        "vehicle_id": v["id"],
                        "summary": sanitize_untrusted_text(f"{v['make']} {v['model']} {v['variant']}"),
                    }
                    for v in exact_matches[:5]
                ],
                "tool_results": tool_results,
                "advocacy_notes": advocacy_notes,
            }

        async def vehicle_knowledge_node(state: AWYGraphState) -> Dict[str, Any]:
            text = state.get("user_input", "")
            selected = list(state.get("selected_vehicles") or [])
            tool_results = list(state.get("tool_results") or [])

            # If comparing previously referenced vehicles ("compare the first two vehicles")
            if state.get("current_intent") == "vehicle_comparison" and len(selected) >= 2:
                ids = [v["id"] for v in selected[:2]]
                res = await tool_executor.execute(
                    db,
                    "compare_vehicles",
                    {"vehicle_ids": ids, "dealership_id": state["dealership_id"]},
                    ctx,
                )
                tool_results.append(res.model_dump())
                compared = (res.data or {}).get("vehicles", selected[:2]) if res.status == "success" else selected[:2]
                return {
                    "active_agent": "vehicle_knowledge",
                    "selected_vehicles": compared,
                    "tool_results": tool_results,
                }

            # Otherwise look up matching vehicles from authoritative catalog
            all_rows = await catalog_service.list_vehicles(db, dealership_id=state["dealership_id"], limit=50)
            t = text.lower()
            matched = [
                v for v in all_rows
                if v["model"].lower() in t or f"{v['make']} {v['model']}".lower() in t
            ]
            if state.get("current_intent") == "vehicle_comparison" and len(matched) < 2:
                return {"active_agent": "vehicle_knowledge", "selected_vehicles": [], "tool_results": tool_results}
            if matched:
                selected = matched[:3]
                res = await tool_executor.execute(
                    db,
                    "get_vehicle_details",
                    {"vehicle_id": selected[0]["id"], "dealership_id": state["dealership_id"]},
                    ctx,
                )
                tool_results.append(res.model_dump())

            return {
                "active_agent": "vehicle_knowledge",
                "selected_vehicles": selected,
                "tool_results": tool_results,
            }

        async def finance_node(state: AWYGraphState) -> Dict[str, Any]:
            reqs = state.get("customer_requirements") or {}
            selected = list(state.get("selected_vehicles") or [])
            tool_results = list(state.get("tool_results") or [])

            down_payment = float(reqs.get("down_payment") or 0)
            tenure_months = int(reqs.get("tenure_months") or 60)
            estimates: List[Dict[str, Any]] = []

            for veh in selected[:2]:
                res = await tool_executor.execute(
                    db,
                    "generate_finance_estimate",
                    {
                        "vehicle_id": veh["id"],
                        "state_code": "KL",
                        "down_payment": down_payment,
                        "tenure_months": tenure_months,
                        "annual_interest_rate": reqs.get("rate", 9.5),
                        "dealership_id": state["dealership_id"],
                    },
                    ctx,
                )
                tool_results.append(res.model_dump())
                if res.status == "success" and res.data:
                    estimates.append(res.data)

            return {
                "active_agent": "finance",
                "selected_vehicles": selected,
                "retrieved_evidence": estimates,
                "tool_results": tool_results,
            }

        async def lead_qualification_node(state: AWYGraphState) -> Dict[str, Any]:
            reqs = state.get("customer_requirements") or {}
            selected = list(state.get("selected_vehicles") or [])
            profile = state.get("customer_profile") or {}
            tool_results = list(state.get("tool_results") or [])

            score = 35
            reasons = []
            if state.get("budget") or reqs.get("max_price"):
                score += 20
                reasons.append("budget specified")
            if selected:
                score += 20
                reasons.append("vehicle selected")
            if profile.get("timeline"):
                score += 15
                reasons.append(f"timeline={profile['timeline']}")
            if state.get("consent_given") and profile.get("phone"):
                score += 10
                reasons.append("consented contact details provided")

            if state.get("consent_given") and profile.get("name") and profile.get("phone") and selected:
                res = await tool_executor.execute(
                    db,
                    "create_or_update_lead",
                    {
                        "variant_id": selected[0]["id"],
                        "user_name": profile["name"],
                        "user_email": profile.get("email", "customer@example.com"),
                        "user_phone": profile["phone"],
                        "state_code": "KL",
                        "dealership_id": state["dealership_id"],
                        "computed_on_road_price": selected[0]["ex_showroom_price"] * 1.15,
                        "consent_given": True,
                        "vehicle_name": f"{selected[0]['make']} {selected[0]['model']}",
                        "qualification_score": score,
                        "qualification_reason": ", ".join(reasons),
                        "budget_inr": state.get("budget"),
                    },
                    ctx,
                )
                tool_results.append(res.model_dump())

            return {
                "active_agent": "lead_qualification",
                "tool_results": tool_results,
                "advocacy_notes": [f"Lead qualification score: {score}/100 ({', '.join(reasons) or 'initial inquiry'})."],
            }

        async def appointment_coordination_node(state: AWYGraphState) -> Dict[str, Any]:
            apt_req = state.get("appointment_request") or {}
            selected = list(state.get("selected_vehicles") or [])
            tool_results = list(state.get("tool_results") or [])
            text_low = (state.get("user_input") or "").lower()
            is_service = apt_req.get("appointment_type") == "service" or "service" in text_low

            vehicle_label = apt_req.get("vehicle_model") or apt_req.get("vehicle_label") or (
                f"{selected[0]['make']} {selected[0]['model']}" if selected else "Tata Nexon"
            )
            pref_date = apt_req.get("preferred_date", "2027-02-20")
            pref_slot = apt_req.get("preferred_time_slot", "11:00 AM")

            if is_service:
                if state.get("consent_given") and apt_req.get("customer_name") and apt_req.get("customer_phone"):
                    req_res = await tool_executor.execute(
                        db,
                        "request_service_appointment",
                        {
                            "dealership_id": state["dealership_id"],
                            "customer_name": apt_req["customer_name"],
                            "customer_phone": apt_req["customer_phone"],
                            "customer_email": apt_req.get("customer_email"),
                            "customer_id": state.get("customer_id"),
                            "owned_vehicle_id": apt_req.get("owned_vehicle_id"),
                            "vehicle_label": vehicle_label,
                            "service_type": apt_req.get("service_type", "routine_service"),
                            "reported_issue": apt_req.get("reported_issue"),
                            "odometer_km": apt_req.get("odometer_km"),
                            "preferred_date": pref_date,
                            "preferred_time_slot": pref_slot,
                            "consent_given": True,
                        },
                        ctx,
                    )
                    tool_results.append(req_res.model_dump())
                return {
                    "active_agent": "appointment_coordination",
                    "tool_results": tool_results,
                }

            avail = await tool_executor.execute(
                db,
                "check_test_drive_availability",
                {
                    "vehicle_model": vehicle_label,
                    "preferred_date": pref_date,
                    "preferred_time_slot": pref_slot,
                    "dealership_id": state["dealership_id"],
                },
                ctx,
            )
            tool_results.append(avail.model_dump())

            if state.get("consent_given") and apt_req.get("customer_name") and apt_req.get("customer_phone"):
                req_res = await tool_executor.execute(
                    db,
                    "request_test_drive",
                    {
                        "customer_name": apt_req["customer_name"],
                        "customer_phone": apt_req["customer_phone"],
                        "customer_email": apt_req.get("customer_email"),
                        "vehicle_model": vehicle_label,
                        "dealership_id": state["dealership_id"],
                        "preferred_date": pref_date,
                        "preferred_time_slot": pref_slot,
                        "consent_given": True,
                    },
                    ctx,
                )
                tool_results.append(req_res.model_dump())

            return {
                "active_agent": "appointment_coordination",
                "tool_results": tool_results,
            }

        async def customer_advocacy_node(state: AWYGraphState) -> Dict[str, Any]:
            reqs = state.get("customer_requirements") or {}
            selected = list(state.get("selected_vehicles") or [])
            daily_km = float(reqs.get("daily_km") or 0.0)
            notes = []
            if daily_km > 0:
                notes.append(
                    f"Commute suitability check (~{int(daily_km)} km/day, ~{int(daily_km * 26):,} km/month): "
                    "EV or high-efficiency petrol/hybrid trims typically save operating cost over high-trim turbo accessories."
                )
            for v in selected[:2]:
                pros = []
                cons = []
                if (v.get("ncap_rating") or 0) >= 5:
                    pros.append("5-star NCAP safety")
                if v.get("mileage_kpl") and v["mileage_kpl"] >= 20:
                    pros.append(f"strong fuel economy ({v['mileage_kpl']} km/l)")
                if v.get("ev_range_km"):
                    pros.append(f"{v['ev_range_km']} km EV range")
                    cons.append("requires home/public charging access")
                if (v.get("airbags_count") or 0) < 6:
                    cons.append(f"only {v.get('airbags_count', 2)} airbags")
                notes.append(
                    f"{v['make']} {v['model']}: Pros ({', '.join(pros) or 'balanced package'}); "
                    f"Considerations ({', '.join(cons) or 'verify variant features in person'})."
                )
            notes.append(
                "Advocacy disclosure: recommendations weigh safety, operating cost, and needs over dealer margin incentives."
            )
            return {
                "active_agent": "customer_advocacy",
                "selected_vehicles": selected,
                "advocacy_notes": notes,
            }

        async def ownership_support_node(state: AWYGraphState) -> Dict[str, Any]:
            text = state.get("user_input", "")
            tool_results = list(state.get("tool_results") or [])
            reqs = state.get("customer_requirements") or {}

            if ownership_service.is_safety_critical(text):
                return {
                    "active_agent": "ownership_support",
                    "needs_handoff": True,
                    "error_info": "Safety-critical vehicle symptom reported; avoiding DIY diagnosis and escalating to a qualified technician.",
                    "tool_results": tool_results,
                }

            cat = reqs.get("category", "4W")
            fuel = reqs.get("fuel_type", "Petrol")
            t_low = text.lower()
            is_warranty = "warranty" in t_low or "വാറന്റി" in text

            sched_res = await tool_executor.execute(
                db,
                "get_vehicle_service_schedule",
                {
                    "dealership_id": state["dealership_id"],
                    "customer_id": state.get("customer_id"),
                    "category": cat,
                    "fuel_type": fuel,
                },
                ctx,
            )
            tool_results.append(sched_res.model_dump())

            evidence: List[Dict[str, Any]] = []
            if sched_res.status == "success" and sched_res.data:
                evidence.append({"kind": "service_schedule", "data": sched_res.data})

            if is_warranty or "recall" in t_low:
                war_res = await tool_executor.execute(
                    db,
                    "get_warranty_information",
                    {
                        "dealership_id": state["dealership_id"],
                        "customer_id": state.get("customer_id"),
                        "category": cat,
                        "fuel_type": fuel,
                    },
                    ctx,
                )
                tool_results.append(war_res.model_dump())
                if war_res.status == "success" and war_res.data:
                    evidence.append({"kind": "warranty", "data": war_res.data})

            return {
                "active_agent": "ownership_support",
                "retrieved_evidence": evidence,
                "tool_results": tool_results,
            }

        async def customer_resolution_node(state: AWYGraphState) -> Dict[str, Any]:
            text = state.get("user_input", "")
            profile = dict(state.get("customer_profile") or {})
            tool_results = list(state.get("tool_results") or [])
            evidence: List[Dict[str, Any]] = []

            if state.get("customer_id") and (not profile.get("name") or not profile.get("phone")):
                try:
                    cust = await db.get(Customer, uuid.UUID(str(state["customer_id"])))
                    if cust:
                        profile.setdefault("name", cust.name)
                        if cust.phone:
                            profile.setdefault("phone", cust.phone)
                        if cust.email:
                            profile.setdefault("email", cust.email)
                except ValueError:
                    pass

            if "status" in text.lower() and (state.get("customer_id") or profile.get("phone")):
                st_res = await tool_executor.execute(
                    db,
                    "get_complaint_status",
                    {
                        "dealership_id": state["dealership_id"],
                        "customer_id": state.get("customer_id"),
                        "customer_phone": profile.get("phone"),
                    },
                    ctx,
                )
                tool_results.append(st_res.model_dump())
                if st_res.status == "success" and st_res.data:
                    evidence.append({"kind": "complaint_status", "data": st_res.data})
            elif profile.get("name") and profile.get("phone"):
                sev = "high" if any(k in text.lower() for k in ["poor", "unacceptable", "unsafe", "defect"]) else "medium"
                c_res = await tool_executor.execute(
                    db,
                    "create_customer_complaint",
                    {
                        "dealership_id": state["dealership_id"],
                        "customer_name": profile["name"],
                        "customer_phone": profile["phone"],
                        "customer_email": profile.get("email"),
                        "customer_id": state.get("customer_id"),
                        "category": "service_quality" if "service" in text.lower() else "other",
                        "severity": sev,
                        "title": sanitize_untrusted_text(text[:120]),
                        "description": sanitize_untrusted_text(text),
                    },
                    ctx,
                )
                tool_results.append(c_res.model_dump())
                if c_res.status == "success" and c_res.data:
                    evidence.append({"kind": "complaint_created", "data": c_res.data})

            return {
                "active_agent": "customer_resolution",
                "retrieved_evidence": evidence,
                "tool_results": tool_results,
            }

        async def verification_handoff_node(state: AWYGraphState) -> Dict[str, Any]:
            ml = _is_malayalam(state.get("user_input", ""), state.get("language", "en"))
            intent = state.get("current_intent", "general")
            selected = state.get("selected_vehicles") or []
            evidence = state.get("retrieved_evidence") or []
            tool_results = list(state.get("tool_results") or [])
            advocacy = state.get("advocacy_notes") or []

            if state.get("needs_handoff"):
                handoff_res = await tool_executor.execute(
                    db,
                    "request_human_handoff",
                    {
                        "dealership_id": state["dealership_id"],
                        "conversation_id": state["conversation_id"],
                        "reason": state.get("error_info") or f"Customer requested staff assistance: {state.get('user_input', '')[:120]}",
                    },
                    ctx,
                )
                tool_results.append(handoff_res.model_dump())
                if state.get("active_agent") == "ownership_support":
                    msg = (
                        "Safety-critical vehicle warning detected: do not attempt DIY repairs. Please pull over safely if driving, and I have escalated this immediately for qualified service engineer inspection."
                    )
                else:
                    msg = (
                        "നിങ്ങളുടെ അഭ്യർത്ഥന ഞങ്ങളുടെ ഡീലർഷിപ്പ് സ്റ്റാഫിന് കൈമാറിയിട്ടുണ്ട്. ഉടൻ തന്നെ ഒരാൾ ബന്ധപ്പെടുന്നതാണ്."
                        if ml
                        else "I have escalated your request to an authorized dealership advisor. A team member will follow up with you shortly."
                    )
                return {
                    "execution_status": "escalated",
                    "final_response": msg,
                    "tool_results": tool_results,
                }

            if intent == "vehicle_discovery" and state.get("final_response"):
                return {"execution_status": "completed"}
            if intent == "vehicle_discovery":
                if not selected:
                    msg = (
                        "ക്ഷമിക്കണം, നിങ്ങൾ നൽകിയ നിബന്ധനകൾക്ക് അനുയോജ്യമായ വാഹനങ്ങൾ നിലവിലെ കാറ്റലോഗിൽ കണ്ടെത്താനായില്ല. ബജറ്റ് അല്ലെങ്കിൽ ട്രാൻസ്മിഷൻ ക്രമീകരിച്ച് വീണ്ടും ശ്രമിക്കാം."
                        if ml
                        else "I could not find vehicles matching every mandatory constraint in the current catalog. Let me know if you would like to relax the budget or transmission filter."
                    )
                else:
                    names = ", ".join(
                        f"{v['make']} {v['model']} {v['variant']} (₹{v['ex_showroom_price']/100000:.2f} Lakh, {v['transmission']}, {str(v['ncap_rating']) + '-Star NCAP' if v.get('ncap_rating') is not None else 'NCAP unavailable'})"
                        for v in selected[:3]
                    )
                    adv_suffix = (" " + " ".join(advocacy)) if advocacy else ""
                    msg = (
                        f"നിങ്ങളുടെ ആവശ്യങ്ങൾക്ക് അനുയോജ്യമായ വെരിഫൈഡ് വാഹനങ്ങൾ: {names}.{adv_suffix}"
                        if ml
                        else f"Based on your constraints, here are the verified matching vehicles: {names}.{adv_suffix}"
                    )
            elif intent == "vehicle_comparison" and len(selected) >= 2:
                v1, v2 = selected[0], selected[1]
                msg = (
                    f"{v1['make']} {v1['model']} (₹{v1['ex_showroom_price']/100000:.2f} Lakh, {v1.get('ncap_rating', 'N/A')}-Star NCAP) vs "
                    f"{v2['make']} {v2['model']} (₹{v2['ex_showroom_price']/100000:.2f} Lakh, {v2.get('ncap_rating', 'N/A')}-Star NCAP)."
                )
            elif intent == "vehicle_comparison":
                msg = "രണ്ട് മോഡലുകൾ പറയാമോ?" if ml else "Which two vehicles would you like to compare?"
            elif intent == "finance" and evidence:
                lines = []
                for est in evidence:
                    on_road = est.get("on_road_breakdown", {})
                    emi = est.get("emi_summary", {})
                    lines.append(
                        f"{est.get('vehicle')}: indicative on-road ₹{on_road.get('total_on_road_price', 0):,.0f}, "
                        f"estimated EMI ₹{emi.get('monthly_emi', 0):,.0f}/month ({emi.get('tenure_months')} months @ {emi.get('annual_interest_rate')}% p.a., indicative estimate only)"
                    )
                msg = " | ".join(lines)
            elif intent == "appointment_coordination":
                srv_sub = next((t for t in tool_results if t["tool_name"] == "request_service_appointment" and t["status"] == "success"), None)
                td_sub = next((t for t in tool_results if t["tool_name"] == "request_test_drive" and t["status"] == "success"), None)
                if srv_sub:
                    sa = srv_sub["data"]["service_appointment"]
                    msg = (
                        f"Service request submitted (status: {sa['status']}) for {sa['vehicle_label']} on {sa['preferred_date']} at {sa['preferred_time_slot']}. "
                        "A dealership service advisor will confirm your bay slot."
                    )
                elif td_sub:
                    apt = td_sub["data"]["appointment"]
                    msg = (
                        f"Test-drive request submitted (status: {apt['status']}) for {apt['vehicle']} on {apt['date']} at {apt['time_slot']}. "
                        "A dealership manager will review and confirm your slot."
                    )
                else:
                    msg = (
                        "I checked slot availability. To submit an appointment request, please share your name, phone number, preferred date/time, and confirm consent."
                    )
            elif intent == "ownership_support" and evidence:
                parts = []
                for item in evidence:
                    if item.get("kind") == "service_schedule":
                        sd = item["data"]
                        due_status = "OVERDUE" if sd.get("is_overdue") else f"{sd.get('remaining_km', 0):,} km remaining"
                        parts.append(
                            f"Service guidance for {sd['vehicle_label']} ({sd['odometer_km']:,} km): next service due at {sd['next_service_due_km']:,} km "
                            f"or {sd['next_service_due_date']} ({due_status}). {sd['guidance']} ({sd['recall_notice']})"
                        )
                    elif item.get("kind") == "warranty":
                        wd = item["data"]
                        exp = wd.get("warranty_expiry_date") or f"{wd.get('standard_warranty_years')} years"
                        parts.append(
                            f"Warranty coverage for {wd['vehicle_label']}: valid up to {exp} / {wd['warranty_km_limit']:,} km. "
                            f"Covers: {', '.join(wd['coverage'][:2])}. Excludes wear consumables. Source: {wd['verified_source']}."
                        )
                msg = " ".join(parts)
            elif intent == "customer_resolution":
                created_c = next((e["data"]["complaint"] for e in evidence if e.get("kind") == "complaint_created" and e.get("data", {}).get("complaint")), None)
                status_list = next((e["data"]["complaints"] for e in evidence if e.get("kind") == "complaint_status"), None)
                if created_c:
                    msg = (
                        f"I have logged complaint #{created_c['id'][:8]} (status: {created_c['status']}, severity: {created_c['severity']}) "
                        "and queued an internal escalation task for authorized dealership staff to review and resolve this promptly."
                    )
                elif status_list is not None:
                    if status_list:
                        latest = status_list[0]
                        msg = f"Latest complaint '{latest['title']}' is currently '{latest['status']}'."
                    else:
                        msg = "No open complaints were found under your profile."
                else:
                    msg = (
                        "I want to make sure your service concern is tracked properly. Please share or link your customer name and phone number in Ownership Support or Preferences so I can log a formal complaint for dealership resolution."
                    )
            elif advocacy:
                msg = " ".join(advocacy)
            elif selected:
                v = selected[0]
                msg = (
                    f"{v['make']} {v['model']} {v['variant']} ({v['fuel_type']}, {v['transmission']}) — "
                    f"₹{v['ex_showroom_price']/100000:.2f} Lakh ex-showroom, {v.get('ncap_rating', 'N/A')}-Star NCAP."
                )
            else:
                msg = (
                    "നിങ്ങളുടെ വാഹന തിരയലോ EMI കണക്കുകൂട്ടലോ സർവീസ് സഹായമോ ഞാൻ ചെയ്യാം."
                    if ml
                    else "I can help with vehicle discovery, advocacy comparisons, on-road/EMI estimates, test drives, service schedules, warranty coverage, or complaint resolution."
                )

            return {
                "execution_status": "completed",
                "final_response": msg,
                "tool_results": tool_results,
            }

        graph = StateGraph(AWYGraphState)
        graph.add_node("supervisor", supervisor_node)
        graph.add_node("vehicle_discovery", vehicle_discovery_node)
        graph.add_node("vehicle_knowledge", vehicle_knowledge_node)
        graph.add_node("finance", finance_node)
        graph.add_node("lead_qualification", lead_qualification_node)
        graph.add_node("appointment_coordination", appointment_coordination_node)
        graph.add_node("customer_advocacy", customer_advocacy_node)
        graph.add_node("ownership_support", ownership_support_node)
        graph.add_node("customer_resolution", customer_resolution_node)
        graph.add_node("verification_handoff", verification_handoff_node)

        graph.add_edge(START, "supervisor")
        graph.add_conditional_edges(
            "supervisor",
            lambda s: s.get("route_target", "vehicle_knowledge"),
            {
                "vehicle_discovery": "vehicle_discovery",
                "vehicle_knowledge": "vehicle_knowledge",
                "finance": "finance",
                "lead_qualification": "lead_qualification",
                "appointment_coordination": "appointment_coordination",
                "customer_advocacy": "customer_advocacy",
                "ownership_support": "ownership_support",
                "customer_resolution": "customer_resolution",
                "verification_handoff": "verification_handoff",
            },
        )
        for node_name in (
            "vehicle_discovery",
            "vehicle_knowledge",
            "finance",
            "lead_qualification",
            "appointment_coordination",
            "customer_advocacy",
            "ownership_support",
            "customer_resolution",
        ):
            graph.add_edge(node_name, "verification_handoff")
        graph.add_edge("verification_handoff", END)

        return graph.compile(checkpointer=self._memory_saver)

    async def run_turn(
        self,
        db: AsyncSession,
        conversation_id: str,
        user_input: str,
        dealership_id: str = "apex-kerala-01",
        language: str = "en",
        customer_id: Optional[str] = None,
        consent_given: bool = False,
        customer_profile: Optional[Dict[str, Any]] = None,
        appointment_request: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        parsed_customer = uuid.UUID(customer_id) if customer_id else None

        await memory_service.append_message(
            db=db,
            conversation_id=conversation_id,
            dealership_id=dealership_id,
            role="user",
            content=user_input,
            language=language,
        )

        run = AgentRun(
            conversation_id=conversation_id,
            dealership_id=dealership_id,
            customer_id=parsed_customer,
            input_text=user_input,
            status="running",
        )
        db.add(run)
        await db.flush()

        prior = await sql_checkpoint_store.load(db, conversation_id, dealership_id)
        ctx = ExecutionContext(
            dealership_id=dealership_id,
            actor_type="customer",
            actor_id=customer_id or conversation_id,
            customer_id=customer_id,
            agent_run_id=run.id,
            consent_granted=consent_given,
        )

        initial_state: AWYGraphState = {
            "conversation_id": conversation_id,
            "customer_id": customer_id,
            "dealership_id": dealership_id,
            "language": language,
            "user_input": user_input,
            "current_intent": prior.get("current_intent", "general"),
            "customer_requirements": prior.get("customer_requirements") or {},
            "selected_vehicles": prior.get("selected_vehicles") or [],
            "budget": prior.get("budget"),
            "retrieved_evidence": [],
            "tool_results": [],
            "pending_approvals": prior.get("pending_approvals") or [],
            "execution_status": "running",
            "error_info": None,
            "final_response": "",
            "active_agent": "supervisor",
            "step_count": 0,
            "max_steps": 8,
            "retry_count": 0,
            "started_at": t0,
            "consent_given": consent_given,
            "customer_profile": customer_profile or {},
            "appointment_request": appointment_request or {},
            "advocacy_notes": [],
            "needs_handoff": False,
        }

        compiled = self._build_graph(db, ctx)
        config = {"configurable": {"thread_id": f"{dealership_id}:{conversation_id}"}}
        final_state = await compiled.ainvoke(initial_state, config=config)

        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        run.intent = final_state.get("current_intent", "general")
        run.active_agent = final_state.get("active_agent", "supervisor")
        run.status = final_state.get("execution_status", "completed")
        run.output_text = final_state.get("final_response", "")
        run.latency_ms = elapsed_ms
        run.completed_at = datetime.now(timezone.utc)

        await memory_service.append_message(
            db=db,
            conversation_id=conversation_id,
            dealership_id=dealership_id,
            role="assistant",
            content=run.output_text or "",
            language=language,
            metadata_json={
                "agent_run_id": str(run.id),
                "intent": run.intent,
                "active_agent": run.active_agent,
            },
        )
        await sql_checkpoint_store.save(
            db=db,
            conversation_id=conversation_id,
            dealership_id=dealership_id,
            state=final_state,
            language=language,
            customer_id=customer_id,
        )
        await db.commit()

        logger.info(
            "agent.run.completed run_id=%s conv=%s intent=%s agent=%s status=%s ms=%.2f",
            run.id,
            conversation_id,
            run.intent,
            run.active_agent,
            run.status,
            elapsed_ms,
        )
        return {
            "agent_run_id": str(run.id),
            "intent": run.intent,
            "active_agent": run.active_agent,
            "status": run.status,
            "response_text": run.output_text,
            "selected_vehicles": final_state.get("selected_vehicles") or [],
            "tool_results": final_state.get("tool_results") or [],
            "retrieved_evidence": final_state.get("retrieved_evidence") or [],
            "latency_ms": elapsed_ms,
        }


awy_orchestrator = AWYOrchestrator()
