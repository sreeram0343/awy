import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.checkpointer import sql_checkpoint_store
from app.agents import advisor, discovery, shortlist
from app.agents.state import AWYGraphState
from app.core.logging import logger
from app.models.agent_ops import AgentRun
from app.models.customer import Customer
from app.services.financial.emi_engine import EMIEngine
from app.services.financial.on_road_price_engine import OnRoadPriceEngine
from app.services.voice_service import voice_service
from app.services.web_search_service import web_search_service
from app.services.memory_service import memory_service
from app.services.ownership_service import ownership_service
from app.tools.registry import ExecutionContext, sanitize_untrusted_text, tool_executor


def _is_malayalam(text: str, language: str) -> bool:
    return language == "ml" or any("\u0d00" <= ch <= "\u0d7f" for ch in text)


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
    if any(k in t for k in ["quote", "callback", "contact me", "buy within", "lead"]):
        return "lead_qualification"
    return "vehicle_discovery"


class AWYOrchestrator:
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
            # Answer from the checkpoint without advancing the pending question.
            if re.fullmatch(
                r"(?:(?:please )?(?:what(?:'s| is| was) my (?:on[- ]road )?budget|"
                r"what budget did i (?:give you|mention|set)|(?:do you )?remember my budget|"
                r"remind me (?:of|about) my budget)|എന്റെ ബജറ്റ് എത്ര(?:യാണ്|യായിരുന്നു)?)"
                r"(?: again)?[.?!]*", text.strip(), re.I
            ):
                reqs = dict(state.get("customer_requirements") or {})
                amount = reqs.get("max_price")
                ml = _is_malayalam(text, state.get("language", "en"))
                if amount:
                    reply = f"നിങ്ങളുടെ ബജറ്റ് ₹{amount:,.0f} ആണ്." if ml else f"Your budget is ₹{amount:,.0f}."
                else:
                    reply = "നിങ്ങളുടെ ബജറ്റ് എത്രയാണ്?" if ml else "I don't have a budget yet. What is your limit?"
                return {
                    "step_count": step, "current_intent": "vehicle_discovery",
                    "customer_requirements": reqs, "budget": amount,
                    "active_agent": "vehicle_discovery", "route_target": "verification_handoff",
                    "final_response": reply,
                }
            if state.get("web_search"):
                ml = _is_malayalam(text, state.get("language", "en"))
                prior_evidence = state.get("retrieved_evidence") or []
                search_resp = await web_search_service.search(text)
                results_dicts = [r.model_dump() for r in search_resp.results]
                if search_resp.error and not results_dicts:
                    reply = (
                        f"വെബ് തിരയൽ പൂർത്തിയാക്കാൻ കഴിഞ്ഞില്ല: {search_resp.error}"
                        if ml
                        else f"I couldn't complete the web search right now: {search_resp.error}"
                    )
                else:
                    reply = await voice_service.answer_with_web_search(
                        question=text,
                        results=results_dicts,
                        prior_results=prior_evidence,
                        ml=ml,
                    )
                return {
                    "step_count": step,
                    "current_intent": "web_search",
                    "customer_requirements": state.get("customer_requirements") or {},
                    "budget": state.get("budget"),
                    "retrieved_evidence": results_dicts if results_dicts else prior_evidence,
                    "web_search_results": results_dicts,
                    "web_search_error": search_resp.error,
                    "active_agent": "web_search",
                    "route_target": "verification_handoff",
                    "final_response": reply,
                }

            intent = _classify_intent(text)
            prior = state.get("customer_requirements") or {}
            if intent == "vehicle_discovery":
                ml = _is_malayalam(text, state.get("language", "en"))
                reqs = dict(prior)
                if shortlist.follow_up(text) and reqs.get("body_type") and reqs.get("max_price"):
                    reply, cards = shortlist.advise(reqs, text, "", ml)
                    return {
                        "step_count": step, "current_intent": intent, "active_agent": intent,
                        "route_target": "verification_handoff", "final_response": reply,
                        "shortlist": cards, "customer_requirements": reqs, "budget": reqs["max_price"],
                    }
                if discovery.is_greeting_only(text):
                    reply = discovery.greeting_reply(reqs, ml)
                    return {
                        "step_count": step,
                        "current_intent": intent,
                        "customer_requirements": reqs,
                        "budget": reqs.get("max_price"),
                        "active_agent": intent,
                        "route_target": "verification_handoff",
                        "final_response": reply,
                    }
                if prior.get("pending") != "advisor_phase1" and discovery.is_direct_finance_query(text, prior):
                    reqs = discovery.collect(text, prior)
                    price = reqs.get("max_price") or 1200000.0
                    state_code = "KL"
                    for code, name in (("MH", "maharashtra"), ("KA", "karnataka"), ("TN", "tamil nadu"), ("DL", "delhi")):
                        if name in text.lower() or f" {code.lower()} " in f" {text.lower()} ":
                            state_code = code
                            break
                    category = "2W" if reqs.get("body_type") in ("Motorcycle", "Scooter") else "4W"
                    on_road = OnRoadPriceEngine.calculate_on_road_price(
                        state_code=state_code,
                        category=category,
                        fuel_type=reqs.get("fuel_type") or "Petrol",
                        ex_showroom_price=price,
                    )
                    dp = reqs.get("down_payment") if reqs.get("down_payment") is not None else round(on_road["total_on_road_price"] * 0.2, 2)
                    months = reqs.get("tenure_months") or 60
                    rate = reqs.get("rate") or 9.5
                    emi_res = EMIEngine.calculate_emi(
                        total_price=on_road["total_on_road_price"],
                        down_payment=dp,
                        tenure_months=months,
                        annual_interest_rate=rate,
                    )
                    reply = (
                        f"{state_code} സംസ്ഥാനത്ത് ₹{price:,.0f} എക്സ്-ഷോറൂം വിലയുള്ള വാഹനത്തിന് ഏകദേശം ₹{on_road['total_on_road_price']:,.0f} ഓൺ റോഡ് വിലയും ₹{dp:,.0f} ഡൗൺ പേയ്‌മെന്റോടെ {months} മാസത്തേക്ക് {rate:g}% പലിശയിൽ പ്രതിമാസം ₹{emi_res['monthly_emi']:,.2f} EMIയും വരും."
                        if ml
                        else f"For an ex-showroom price of ₹{price:,.0f} in {state_code}, the estimated on-road price is ₹{on_road['total_on_road_price']:,.0f} (including RTO & insurance). With ₹{dp:,.0f} down over {months} months at {rate:g}%, the estimated EMI is ₹{emi_res['monthly_emi']:,.2f}/month. Would you like to adjust the down payment or tenure?"
                    )
                    return {
                        "step_count": step,
                        "current_intent": "finance_calculation",
                        "customer_requirements": reqs,
                        "budget": reqs.get("max_price"),
                        "active_agent": "finance_calculation",
                        "route_target": "verification_handoff",
                        "final_response": reply,
                    }
                if discovery.is_fact_question(text):
                    reply = await voice_service.answer_automotive_fact(text, ml)
                    return {
                        "step_count": step, "current_intent": intent,
                        "customer_requirements": reqs, "budget": reqs.get("max_price"),
                        "active_agent": intent, "route_target": "verification_handoff",
                        "final_response": reply,
                    }
                if discovery.is_recommendation_or_comparison(text):
                    reqs = discovery.collect(text, prior)
                    is_comparison = bool(re.search(r"\b(compare|vs\.?|versus|difference between|better between)\b|താരതമ്യം", text.lower()))
                    if (not is_comparison and shortlist.matches(reqs)
                            and re.search(r"\b(suggest|recommend|shortlist|options|best)\b", text, re.I)
                            and not re.search(r"\b(latest|current|live|today|search|safest|mileage|seater)\b", text, re.I)):
                        reply, cards = shortlist.advise(reqs, text, discovery.respond(reqs, ml), ml)
                        return {
                            "step_count": step, "current_intent": intent, "active_agent": "car_buying_advisor",
                            "route_target": "verification_handoff", "final_response": reply,
                            "shortlist": cards, "customer_requirements": reqs, "budget": reqs["max_price"],
                        }

                    # Phase 1: ask once concisely when budget + core preference are missing on a buying request
                    if not is_comparison and not reqs.get("max_price") and not advisor.has_minimum_advisor_criteria(reqs):
                        if re.search(r"\b(recommend|suggest|best|top|which car|should i buy|shortlist|find)\b", text.lower()) and not re.search(
                            r"\b(nexon|punch|creta|seltos|brezza|swift|baleno|fronx|elevate|city|verna|harrier|safari|xuv|scorpio|thar|tiago|altroz|innova|carens|ertiga|fortuner)\b",
                            text.lower(),
                        ):
                            reqs["pending"] = "advisor_phase1"
                            return {
                                "step_count": step,
                                "current_intent": intent,
                                "customer_requirements": reqs,
                                "budget": None,
                                "active_agent": "car_buying_advisor",
                                "route_target": "verification_handoff",
                                "final_response": advisor.phase1_questions_prompt(reqs, ml),
                            }

                    # Phase 2 & 3: mandatory web search + hard budget/transmission filter when criteria exist
                    if not is_comparison and advisor.has_minimum_advisor_criteria(reqs):
                        search_query = advisor.build_advisor_search_query(reqs, fallback_text=text)
                    else:
                        search_query = discovery.build_recommendation_search_query(text, reqs)

                    search_resp = await web_search_service.search(search_query, max_results=6)
                    results_dicts = [r.model_dump() for r in search_resp.results]
                    if results_dicts:
                        if not is_comparison and advisor.has_minimum_advisor_criteria(reqs):
                            candidates = advisor.extract_vehicle_candidates(results_dicts, reqs)
                            if candidates:
                                primary, slightly_over, _ = advisor.filter_advisor_candidates(candidates, reqs)
                                reply = await voice_service.answer_car_advisor_recommendations(
                                    question=text,
                                    primary=primary,
                                    slightly_over=slightly_over,
                                    search_query=search_query,
                                    requirements=reqs,
                                    ml=ml,
                                )
                            else:
                                reply = await voice_service.answer_with_web_search(
                                    question=text,
                                    results=results_dicts,
                                    prior_results=state.get("retrieved_evidence") or [],
                                    ml=ml,
                                )
                        else:
                            reply = await voice_service.answer_with_web_search(
                                question=text,
                                results=results_dicts,
                                prior_results=state.get("retrieved_evidence") or [],
                                ml=ml,
                            )
                    else:
                        if not is_comparison and advisor.has_minimum_advisor_criteria(reqs):
                            reply = advisor.format_advisor_recommendations([], [], search_query, reqs, ml=ml)
                        else:
                            reply = await voice_service.answer_conversational_automotive_query(
                                question=text,
                                requirements=reqs,
                                ml=ml,
                            )
                    reqs.pop("pending", None)
                    return {
                        "step_count": step,
                        "current_intent": intent,
                        "customer_requirements": reqs,
                        "budget": reqs.get("max_price"),
                        "retrieved_evidence": results_dicts if results_dicts else (state.get("retrieved_evidence") or []),
                        "web_search_results": results_dicts,
                        "web_search_error": search_resp.error,
                        "active_agent": "car_buying_advisor" if (not is_comparison and advisor.has_minimum_advisor_criteria(reqs)) else intent,
                        "route_target": "verification_handoff",
                        "final_response": reply,
                    }
                # Transition immediately from Phase 1 once budget + at least one core preference are provided
                if prior.get("pending") == "advisor_phase1":
                    reqs = discovery.collect(text, prior)
                    if advisor.has_minimum_advisor_criteria(reqs):
                        search_query = advisor.build_advisor_search_query(reqs, fallback_text=text)
                        search_resp = await web_search_service.search(search_query, max_results=6)
                        results_dicts = [r.model_dump() for r in search_resp.results]
                        if results_dicts:
                            candidates = advisor.extract_vehicle_candidates(results_dicts, reqs)
                            if candidates:
                                primary, slightly_over, _ = advisor.filter_advisor_candidates(candidates, reqs)
                                reply = await voice_service.answer_car_advisor_recommendations(
                                    question=text,
                                    primary=primary,
                                    slightly_over=slightly_over,
                                    search_query=search_query,
                                    requirements=reqs,
                                    ml=ml,
                                )
                            else:
                                reply = await voice_service.answer_with_web_search(
                                    question=text,
                                    results=results_dicts,
                                    prior_results=state.get("retrieved_evidence") or [],
                                    ml=ml,
                                )
                        else:
                            reply = advisor.format_advisor_recommendations([], [], search_query, reqs, ml=ml)
                        reqs.pop("pending", None)
                        return {
                            "step_count": step,
                            "current_intent": intent,
                            "customer_requirements": reqs,
                            "budget": reqs.get("max_price"),
                            "retrieved_evidence": results_dicts if results_dicts else (state.get("retrieved_evidence") or []),
                            "web_search_results": results_dicts,
                            "web_search_error": search_resp.error,
                            "active_agent": "car_buying_advisor",
                            "route_target": "verification_handoff",
                            "final_response": reply,
                        }
                    return {
                        "step_count": step,
                        "current_intent": intent,
                        "customer_requirements": reqs,
                        "budget": reqs.get("max_price"),
                        "active_agent": "car_buying_advisor",
                        "route_target": "verification_handoff",
                        "final_response": advisor.phase1_questions_prompt(reqs, ml),
                    }
                reqs = discovery.collect(text, prior)
                cards = []
                if discovery.needs_budget_unit(text, prior):
                    reqs = dict(prior)
                    reply = ("ബജറ്റ് ലക്ഷത്തിലാണോ? തുക വ്യക്തമാക്കാമോ?" if ml else
                             "Do you mean lakhs? Please repeat the budget with its currency unit.")
                else:
                    reply = discovery.respond(reqs, ml)
                    reply, cards = shortlist.advise(reqs, text, reply, ml)
                    if (not ml and prior.get("max_price") and reqs.get("max_price")
                            and prior["max_price"] != reqs["max_price"]):
                        reply = f"I've updated your budget to ₹{reqs['max_price']:,.0f}. {reply}"
                return {
                    "step_count": step, "current_intent": intent,
                    "customer_requirements": reqs, "budget": reqs.get("max_price"),
                    "active_agent": intent, "route_target": "verification_handoff",
                    "final_response": reply, "shortlist": cards,
                }
            reqs = prior
            budget = reqs.get("max_price")
            target = "verification_handoff" if intent == "human_handoff" else intent
            return {
                "step_count": step,
                "current_intent": intent,
                "customer_requirements": reqs,
                "budget": budget,
                "active_agent": target,
                "route_target": target,
                "needs_handoff": intent == "human_handoff",
            }

        async def lead_qualification_node(state: AWYGraphState) -> Dict[str, Any]:
            reqs = state.get("customer_requirements") or {}
            profile = state.get("customer_profile") or {}
            tool_results = list(state.get("tool_results") or [])

            score = 35
            reasons = []
            if state.get("budget") or reqs.get("max_price"):
                score += 20
                reasons.append("budget specified")
            if profile.get("timeline"):
                score += 15
                reasons.append(f"timeline={profile['timeline']}")
            if state.get("consent_given") and profile.get("phone"):
                score += 10
                reasons.append("consented contact details provided")

            if state.get("consent_given") and profile.get("name") and profile.get("phone") and profile.get("on_road_price"):
                res = await tool_executor.execute(
                    db,
                    "create_or_update_lead",
                    {
                        "user_name": profile["name"],
                        "user_email": profile.get("email", "customer@example.com"),
                        "user_phone": profile["phone"],
                        "state_code": "KL",
                        "dealership_id": state["dealership_id"],
                        "computed_on_road_price": profile["on_road_price"],
                        "consent_given": True,
                        "vehicle_name": profile.get("vehicle_name"),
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
            tool_results = list(state.get("tool_results") or [])
            text_low = (state.get("user_input") or "").lower()
            is_service = apt_req.get("appointment_type") == "service" or "service" in text_low

            vehicle_label = apt_req.get("vehicle_model") or apt_req.get("vehicle_label")
            pref_date = apt_req.get("preferred_date")
            pref_slot = apt_req.get("preferred_time_slot")
            if not (vehicle_label and pref_date and pref_slot):
                return {"active_agent": "appointment_coordination", "tool_results": []}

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

            if intent in ("vehicle_discovery", "finance_calculation") and state.get("final_response"):
                return {"execution_status": "completed"}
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
                        "Use Test Drives or Ownership Support to enter the vehicle and choose a time. I’ll only submit a request with your consent."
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
            elif state.get("current_intent") == "web_search" and state.get("final_response"):
                msg = state["final_response"]
            elif advocacy:
                msg = " ".join(advocacy)
            else:
                msg = (
                    "നിങ്ങളുടെ വാഹന തിരയലോ EMI കണക്കുകൂട്ടലോ സർവീസ് സഹായമോ ഞാൻ ചെയ്യാം."
                    if ml
                    else "I can help with purchase planning, on-road/EMI estimates, test drives, service schedules, warranty coverage, or complaint resolution."
                )

            return {
                "execution_status": "completed",
                "final_response": msg,
                "tool_results": tool_results,
            }

        graph = StateGraph(AWYGraphState)
        graph.add_node("supervisor", supervisor_node)
        graph.add_node("lead_qualification", lead_qualification_node)
        graph.add_node("appointment_coordination", appointment_coordination_node)
        graph.add_node("ownership_support", ownership_support_node)
        graph.add_node("customer_resolution", customer_resolution_node)
        graph.add_node("verification_handoff", verification_handoff_node)

        graph.add_edge(START, "supervisor")
        graph.add_conditional_edges(
            "supervisor",
            lambda s: s["route_target"],
            {
                "lead_qualification": "lead_qualification",
                "appointment_coordination": "appointment_coordination",
                "ownership_support": "ownership_support",
                "customer_resolution": "customer_resolution",
                "verification_handoff": "verification_handoff",
            },
        )
        for node_name in (
            "lead_qualification",
            "appointment_coordination",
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
        web_search: bool = False,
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
            "shortlist": [],
            "current_intent": prior.get("current_intent", "general"),
            "customer_requirements": prior.get("customer_requirements") or {},
            "budget": prior.get("budget"),
            "retrieved_evidence": prior.get("retrieved_evidence") or [],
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
            "web_search": web_search,
            "web_search_results": [],
            "web_search_error": None,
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
            "shortlist": final_state.get("shortlist", []),
            "customer_requirements": final_state.get("customer_requirements") or {},
            "budget": final_state.get("budget"),
            "tool_results": final_state.get("tool_results") or [],
            "retrieved_evidence": final_state.get("retrieved_evidence") or [],
            "web_search_used": bool(web_search),
            "web_search_results": final_state.get("web_search_results") or [],
            "web_search_error": final_state.get("web_search_error"),
            "latency_ms": elapsed_ms,
        }


awy_orchestrator = AWYOrchestrator()
