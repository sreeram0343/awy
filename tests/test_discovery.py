import pytest

from app.services.voice_service import voice_service


@pytest.mark.asyncio
async def test_spoken_budget_recall_preserves_plan(client):
    async def ask(text, session="voice-recall"):
        response = await client.post("/api/v1/voice/text", json={
            "session_id": session, "text": text, "synthesize_audio": False,
        })
        assert response.status_code == 200
        return response.json()["data"]

    await ask("I want a sedan under twelve lakh rupees.")
    await ask("Petrol automatic")
    assert "1,200,000" in (await ask("What was my budget?"))["response_text"]
    ambiguous = await ask("Change my budget to 15")
    assert "Do you mean lakhs" in ambiguous["response_text"]
    assert ambiguous["session_memory"]["budget"] == 1200000
    corrected = await ask("Change my budget to 15 lock rupees.")
    assert "1,500,000" in corrected["response_text"]
    assert corrected["session_memory"]["budget"] == 1500000
    changed = await ask("Actually change my budget to 15 lakh")
    recalled = await ask("What's my budget again?")
    assert "1,500,000" in recalled["response_text"]
    assert recalled["session_memory"]["customer_requirements"] == changed["session_memory"]["customer_requirements"]
    assert "pay in full" in (await ask("city"))["response_text"]
    assert "don't have a budget" in (await ask("What was my budget?", "fresh"))["response_text"]


@pytest.mark.asyncio
async def test_voice_and_agent_share_a_plan_without_inventory(client, monkeypatch):
    async def unexpected(*args, **kwargs):
        pytest.fail("Discovery must not search inventory")

    monkeypatch.setattr(voice_service, "answer_automotive_fact", unexpected)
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
            assert not data["tool_results"] and "selected_vehicles" not in data
        else:
            path = "text" if index % 3 == 1 else "agent-tool"
            response = await client.post(f"/api/v1/voice/{path}", json={
                "session_id": "buyer", "text": text, "synthesize_audio": False,
            })
            data = response.json()["data"]
            assert not data["tool_executed"] and "recommended_vehicles" not in data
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
    assert "Live web search" in await ask("Search the web for current petrol prices?")


@pytest.mark.asyncio
async def test_cash_flow_english(client):
    async def turn(text):
        response = await client.post("/api/v1/agents/turn", json={
            "conversation_id": "en-cash", "user_input": text, "language": "en",
        })
        return response.json()["data"]["response_text"]

    assert "fuel" in (await turn("I need an automatic SUV under 15 lakh")).lower()
    assert "use" in (await turn("Petrol")).lower()
    assert "emi" in (await turn("Family trips")).lower()
    reply = await turn("Pay in full")
    assert "on-road" in reply and "EMI" not in reply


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


@pytest.mark.asyncio
async def test_background_fact_lookup_is_isolated_and_preserves_preferences(client, monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    response = SimpleNamespace(text="The published range is indicative.", candidates=[
        SimpleNamespace(grounding_metadata=SimpleNamespace(grounding_chunks=[object()]))
    ])
    generate = AsyncMock(return_value=response)
    provider = SimpleNamespace(aio=SimpleNamespace(models=SimpleNamespace(generate_content=generate)))
    monkeypatch.setattr(voice_service, "gemini_client", provider)

    async def ask(text):
        res = await client.post("/api/v1/voice/text", json={
            "session_id": "facts", "text": text, "synthesize_audio": False,
        })
        assert res.status_code == 200
        return res.json()["data"]["response_text"]

    assert "fuel" in await ask("Automatic SUV under 15 lakh")
    assert "fuel" in await ask("Show matching vehicles")
    assert "fuel" in await ask("Search the web for sports scores")
    assert "fuel" in await ask("What is the price of bitcoin?")
    generate.assert_not_called()
    question = "What is the EV range of the Nexon?"
    assert await ask(question) == response.text
    generate.assert_awaited_once()
    assert generate.call_args.kwargs["contents"] == question
    assert generate.call_args.kwargs["config"].tools[0].google_search is not None
    response.candidates[0].grounding_metadata = None
    assert "couldn't verify" in await ask(question)
    assert "use it" in await ask("Petrol")
