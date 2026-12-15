import uuid
import pytest

from app.tools.registry import tool_registry


REQUIRED_SECTION_11_TOOLS = {
    "search_vehicles",
    "get_vehicle_details",
    "compare_vehicles",
    "check_inventory",
    "calculate_on_road_price",
    "calculate_emi",
    "get_customer_preferences",
    "update_customer_preferences",
    "create_lead",
    "check_test_drive_availability",
    "request_test_drive",
    "get_vehicle_service_schedule",
    "get_warranty_information",
    "request_service_appointment",
    "create_customer_complaint",
    "get_complaint_status",
    "create_follow_up_task",
    "request_human_handoff",
    "record_customer_feedback",
}


def test_section_11_tool_registry_completeness():
    registered_names = {m.name for m in tool_registry.list_metadata()}
    missing = REQUIRED_SECTION_11_TOOLS - registered_names
    assert not missing, f"Missing required Section 11 tools: {missing}"


@pytest.mark.asyncio
async def test_section_18_full_customer_lifecycle_and_dealership_resolution(client, test_db):
    conv_id = f"e2e-lifecycle-{uuid.uuid4()}"

    # 1. Pre-purchase discovery + commute advocacy (English & Malayalam)
    resp_en = await client.post(
        "/api/v1/agents/turn",
        json={
            "conversation_id": conv_id,
            "user_input": "Show matching vehicles. I need an automatic family car under 15 lakh. I drive around 50 kilometres every day.",
            "language": "en",
        },
    )
    assert resp_en.status_code == 200
    d_en = resp_en.json()["data"]
    assert d_en["intent"] == "vehicle_discovery"
    assert d_en["selected_vehicles"]
    assert all(v["ex_showroom_price"] <= 1500000 for v in d_en["selected_vehicles"])
    assert "50 km/day" in d_en["response_text"]

    # Unified voice/text endpoint also routes through LangGraph cleanly
    resp_voice = await client.post(
        "/api/v1/voice/text",
        json={
            "session_id": f"{conv_id}-ml",
            "text": "15 ലക്ഷം രൂപയ്ക്ക് താഴെയുള്ള ഓട്ടോമാറ്റിക് SUV വേണം",
            "language": "ml",
        },
    )
    assert resp_voice.status_code == 200
    assert resp_voice.json()["data"]["session_memory"]["user_intent"] == "vehicle_discovery"

    # 2. Deterministic EMI check
    veh = d_en["selected_vehicles"][0]
    on_road = await client.post(
        "/api/v1/calculate/on-road-price",
        json={"ex_showroom_price": veh["ex_showroom_price"], "state_code": "KL"},
    )
    assert on_road.status_code == 200
    total_on_road = on_road.json()["data"]["total_on_road_price"]
    emi = await client.post(
        "/api/v1/calculate/emi",
        json={
            "total_price": total_on_road,
            "down_payment": 300000,
            "annual_interest_rate": 9.5,
            "tenure_months": 60,
        },
    )
    assert emi.status_code == 200
    assert emi.json()["data"]["monthly_emi"] > 0

    # 3. Create verified customer profile + consented test drive request (never auto-confirmed)
    cust_resp = await client.post(
        "/api/v1/memory/customers",
        json={
            "name": "Meera Nair",
            "phone": "+919895112233",
            "email": "meera@example.com",
            "preferred_language": "ml",
        },
    )
    assert cust_resp.status_code == 200
    customer_id = cust_resp.json()["data"]["id"]

    td_resp = await client.post(
        "/api/v1/leads/appointments/request",
        json={
            "customer_name": "Meera Nair",
            "customer_phone": "+919895112233",
            "vehicle_model": f"{veh['make']} {veh['model']}",
            "preferred_date": "2027-03-10",
            "preferred_time_slot": "10:00 AM",
            "consent_given": True,
        },
    )
    assert td_resp.status_code == 200
    assert td_resp.json()["data"]["status"] in {"requested", "pending_confirmation"}

    # 4. Months later: customer owns the vehicle & checks next service + warranty
    owned_resp = await client.post(
        "/api/v1/ownership/vehicles",
        json={
            "customer_id": customer_id,
            "make": veh["make"],
            "model": veh["model"],
            "variant": veh["variant"],
            "category": "4W",
            "fuel_type": veh["fuel_type"],
            "registration_number": "KL07CD4321",
            "purchase_date": "2026-06-01",
            "odometer_km": 9600,
            "last_service_km": 1500,
            "last_service_date": "2026-07-15",
        },
    )
    assert owned_resp.status_code == 200
    owned_id = owned_resp.json()["data"]["id"]
    assert owned_resp.json()["data"]["next_service_due_km"] == 10000

    svc_turn = await client.post(
        "/api/v1/agents/turn",
        json={
            "conversation_id": f"{conv_id}-svc",
            "customer_id": customer_id,
            "user_input": "When is my next service due?",
            "language": "en",
        },
    )
    assert svc_turn.status_code == 200
    assert svc_turn.json()["data"]["intent"] == "ownership_support"
    assert "10,000 km" in svc_turn.json()["data"]["response_text"]

    war_turn = await client.post(
        "/api/v1/agents/turn",
        json={
            "conversation_id": f"{conv_id}-war",
            "customer_id": customer_id,
            "user_input": "Explain my warranty coverage",
            "language": "en",
        },
    )
    assert war_turn.status_code == 200
    assert war_turn.json()["data"]["intent"] == "ownership_support"
    assert "Warranty coverage" in war_turn.json()["data"]["response_text"]

    # Safety-critical fault refuses DIY troubleshooting and escalates immediately
    safety_turn = await client.post(
        "/api/v1/agents/turn",
        json={
            "conversation_id": f"{conv_id}-safety",
            "customer_id": customer_id,
            "user_input": "My brake failed warning and airbag warning light came on",
            "language": "en",
        },
    )
    assert safety_turn.status_code == 200
    assert safety_turn.json()["data"]["status"] == "escalated"

    # 5. Service appointment request + duplicate collision guard (HTTP 409)
    srv_req = await client.post(
        "/api/v1/ownership/service-appointments/request",
        json={
            "customer_id": customer_id,
            "owned_vehicle_id": owned_id,
            "customer_name": "Meera Nair",
            "customer_phone": "+919895112233",
            "vehicle_label": f"{veh['make']} {veh['model']}",
            "service_type": "routine_service",
            "preferred_date": "2027-04-12",
            "preferred_time_slot": "09:30 AM",
            "odometer_km": 9600,
            "consent_given": True,
        },
    )
    assert srv_req.status_code == 200
    srv_id = srv_req.json()["data"]["id"]
    assert srv_req.json()["data"]["status"] == "pending_confirmation"

    dup_srv = await client.post(
        "/api/v1/ownership/service-appointments/request",
        json={
            "customer_id": customer_id,
            "owned_vehicle_id": owned_id,
            "customer_name": "Meera Nair",
            "customer_phone": "+919895112233",
            "vehicle_label": f"{veh['make']} {veh['model']}",
            "service_type": "routine_service",
            "preferred_date": "2027-04-12",
            "preferred_time_slot": "09:30 AM",
            "consent_given": True,
        },
    )
    assert dup_srv.status_code == 409

    # 6. Poor dealership service triggers complaint + staff escalation via LangGraph
    comp_turn = await client.post(
        "/api/v1/agents/turn",
        json={
            "conversation_id": f"{conv_id}-comp",
            "customer_id": customer_id,
            "user_input": "Help me resolve a complaint about poor dealership service during oil change billing",
            "language": "en",
        },
    )
    assert comp_turn.status_code == 200
    assert comp_turn.json()["data"]["intent"] == "customer_resolution"
    assert "complaint #" in comp_turn.json()["data"]["response_text"].lower()

    cust_comps = await client.get(f"/api/v1/complaints/customer?customer_id={customer_id}")
    assert cust_comps.status_code == 200
    comp_rows = cust_comps.json()["data"]
    assert len(comp_rows) >= 1
    complaint_id = comp_rows[0]["id"]
    assert comp_rows[0]["escalated_to_manager"] is True

    # 7. Staff manager confirms service booking & resolves complaint
    from app.core.staff import issue_credential

    mgr_token = await issue_credential(test_db, "mgr-e2e-lifecycle", "apex-kerala-01", "manager")
    headers = {"Authorization": f"Bearer {mgr_token}"}

    srv_upd = await client.patch(
        f"/api/v1/ownership/service-appointments/{srv_id}/status",
        headers=headers,
        json={"status": "confirmed", "notes": "Bay 2 assigned"},
    )
    assert srv_upd.status_code == 200
    assert srv_upd.json()["data"]["status"] == "confirmed"

    comp_upd = await client.patch(
        f"/api/v1/complaints/{complaint_id}/status",
        headers=headers,
        json={"status": "resolved", "resolution_summary": "Overcharge refunded and complimentary inspection issued."},
    )
    assert comp_upd.status_code == 200
    assert comp_upd.json()["data"]["status"] == "resolved"

    # 8. Customer lifecycle evaluation suite check (6/6)
    ev = await client.post(
        "/api/v1/operations/evaluate",
        headers=headers,
        json={"prompt_version": "v2.0", "config_version": "v2.0"},
    )
    assert ev.status_code == 200
    assert ev.json()["data"]["passed_cases"] == 6
    assert ev.json()["data"]["total_cases"] == 6
