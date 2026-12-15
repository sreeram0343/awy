import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app


@pytest.mark.asyncio
async def test_inventory_interfaces_removed(client):
    from app.tools.registry import tool_registry
    retired = {"search_vehicles", "get_vehicle_details", "compare_vehicles",
               "check_inventory", "get_dealership_inventory", "get_vehicle_availability"}
    assert retired.isdisjoint(m.name for m in tool_registry.list_metadata())
    for path in ("vehicles", "vehicles/123", "search", "search/hybrid"):
        for method in ("GET", "POST", "PATCH", "DELETE"):
            assert (await client.request(method, "/api/v1/" + path)).status_code == 404


@pytest.mark.asyncio
async def test_agent_feedback_and_evaluation():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # Submit feedback
        fb_resp = await ac.post("/api/v1/voice/feedback", json={
            "query": "What is the price of Creta?",
            "response_text": "Ex-showroom starts at 19.99 Lakh",
            "rating": "positive",
            "category": "accuracy"
        })
        assert fb_resp.status_code == 200

        # Retrieve evaluation metrics (no fabricated scores)
        eval_resp = await ac.get("/api/v1/voice/evaluation")
        assert eval_resp.status_code == 200
        metrics = eval_resp.json()["data"]
        assert metrics["measured"] is True
        assert metrics["total_evaluations"] >= 1
        assert metrics["csat_score"] == 5.0


@pytest.mark.asyncio
async def test_appointment_booking(client, test_db):
    from app.core.staff import issue_credential

    token = await issue_credential(test_db, "scheduler", "test-dealer", "manager")
    client.headers["Authorization"] = f"Bearer {token}"
    apt_resp = await client.post("/api/v1/leads/appointments", json={
        "customer_name": "Test Driver",
        "customer_phone": "+91 99999 88888",
        "customer_email": "driver@test.com",
        "vehicle_model": "Tata Nexon",
        "dealership_location": "Apex Motors Kochi Central",
        "preferred_date": "2026-10-25",
        "preferred_time_slot": "11:00 AM"
    })
    assert apt_resp.status_code == 200
    apt_data = apt_resp.json()["data"]
    assert apt_data["status"] == "requested"

    # List appointments
    list_resp = await client.get("/api/v1/leads/appointments")
    assert list_resp.status_code == 200
    assert len(list_resp.json()["data"]) >= 1
