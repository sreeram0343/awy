import pytest

from app.agents.shortlist import matches


@pytest.mark.asyncio
async def test_family_sedan_advice_in_normal_conversation(client):
    async def ask(text):
        response = await client.post("/api/v1/voice/text", json={
            "session_id": "shortlist", "text": text, "synthesize_audio": False,
        })
        assert response.status_code == 200
        return response.json()["data"]

    start = await ask("sedan , under 15 lakhs")
    assert "Dzire" in start["response_text"] and "Amaze" in start["response_text"]
    await ask("petrol")
    auto = await ask("automatic")
    cars = auto["session_memory"]["shortlist"]
    assert [c["variant"] for c in cars] == ["VXi AMT", "V CVT"]
    assert all(c["price"] <= 1500000 and c["source"].startswith("https://") for c in cars)
    assert "34 litres" in (await ask("family"))["response_text"]
    cash = await ask("full")
    assert "cash quote" in cash["response_text"] and "Dzire" in cash["response_text"]
    assert "34 litres" in (await ask("Compare them"))["response_text"]
    assert "₹914,000" in (await ask("Too expensive"))["response_text"]
    assert "booking" in (await ask("Dealer checklist"))["response_text"]


def test_price_basis_fuel_location_and_budget_are_hard_filters():
    req = dict(body_type="Sedan", transmission="Automatic", max_price=1000000)
    assert [c["name"] for c in matches(req)] == ["Maruti Suzuki Dzire"]
    for change in [dict(fuel_type="Diesel"), dict(city="Delhi"), dict(max_price=800000),
                   dict(price_basis="ex-showroom"), dict(body_type="Motorcycle")]:
        assert not matches({**req, **change})
