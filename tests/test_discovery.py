import pytest

from app.services.catalog_service import catalog_service


@pytest.mark.asyncio
async def test_voice_and_agent_share_a_plan_without_inventory(client, monkeypatch):
    async def unexpected(*args, **kwargs):
        pytest.fail("Discovery must not search inventory")

    monkeypatch.setattr(catalog_service, "list_vehicles", unexpected)
    for index, (text, expected) in enumerate([
        ("Hello", "kind of vehicle"),
        ("SUV", "budget"),
        ("fifteen lakh", "fuel"),
        ("petrol", "manual or automatic"),
        ("automatic", "use it"),
        ("city commute", "full or use EMI"),
        ("EMI", "upfront"),
        ("three lakh", "monthly EMI"),
        ("twenty five thousand", "years or months"),
        ("five years", "₹25,202.23"),
        ("Actually 0% interest", "₹20,000.00"),
        ("Pay in full instead", "paid in full"),
    ]):
        if index % 3 == 0:
            response = await client.post("/api/v1/agents/turn", json={"conversation_id": "buyer", "user_input": text})
            data = response.json()["data"]
            assert not data["tool_results"] and not data["selected_vehicles"]
        else:
            path = "text" if index % 3 == 1 else "agent-tool"
            response = await client.post(f"/api/v1/voice/{path}", json={
                "session_id": "buyer", "text": text, "synthesize_audio": False,
            })
            data = response.json()["data"]
            assert not data["tool_executed"] and not data["recommended_vehicles"]
        reply = data["response_text"]
        assert expected in reply
        assert reply.count("?") == (1 if index < 9 else 0)
        if index == 9:
            assert "₹202.23 above" in reply and "9.5%" in reply


@pytest.mark.asyncio
async def test_combined_answers_invalid_tenure_and_session_isolation(client):
    async def ask(text, session="plan"):
        response = await client.post("/api/v1/voice/text", json={
            "session_id": session, "text": text, "synthesize_audio": False,
        })
        assert response.status_code == 200
        return response.json()["data"]["response_text"]

    reply = await ask("I want a petrol automatic sedan for city driving under 12 lakh, EMI with "
                      "2 lakh down payment and 20k monthly for 15 years at 9%")
    assert "years or months" in reply
    assert "kind of vehicle" in await ask("hello", "another")
    reply = await ask("60 months")
    assert "₹1,000,000" in reply and "₹20,758.36" in reply
    assert "highway" in await ask("Actually highway driving and pay in full")
    assert "Live web search" in await ask("Search the web for prices")


@pytest.mark.asyncio
async def test_cash_and_malayalam(client):
    async def turn(text):
        response = await client.post("/api/v1/agents/turn", json={
            "conversation_id": "ml", "user_input": text, "language": "ml",
        })
        return response.json()["data"]["response_text"]

    assert "ഇന്ധന" in await turn("15 ലക്ഷം രൂപയ്ക്ക് താഴെയുള്ള ഓട്ടോമാറ്റിക് SUV വേണം")
    assert "യാത്ര" in await turn("പെട്രോൾ")
    assert "EMI" in await turn("കുടുംബ യാത്ര")
    reply = await turn("മുഴുവൻ തുകയും")
    assert "₹1,500,000" in reply and "EMI" not in reply


def test_percent_down_and_monthly_cap_are_not_interest_or_price():
    from app.agents.discovery import collect, respond

    req = collect("Petrol manual hatchback under 10 lakh for city trips, EMI", {})
    assert "upfront" in respond(req)
    req = collect("20%", req)
    assert "monthly EMI" in respond(req)
    req = collect("Keep EMI under 18k for five years at 9%", req)
    assert req["max_price"] == 1000000
    assert req["down_payment"] == 200000
    assert req["monthly_limit"] == 18000
    assert "₹16,606.68" in respond(req)
