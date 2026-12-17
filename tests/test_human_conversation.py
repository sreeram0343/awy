import pytest

from app.services.web_search_service import WebSearchResponse, WebSearchResult, web_search_service


@pytest.mark.asyncio
async def test_human_greeting_and_standalone_on_road_finance_query(client):
    sess = (await client.post("/api/v1/voice/session", json={"language": "en"})).json()["data"]["session_id"]

    greet = await client.post(
        "/api/v1/voice/text",
        json={"session_id": sess, "text": "Hi, how are you?", "synthesize_audio": False},
    )
    assert greet.status_code == 200
    greet_text = greet.json()["data"]["response_text"]
    assert "AWY" in greet_text
    assert "kind of vehicle" in greet_text

    fin = await client.post(
        "/api/v1/voice/text",
        json={
            "session_id": sess,
            "text": "What is the on-road price of a 12 lakh car in Kerala?",
            "synthesize_audio": False,
        },
    )
    assert fin.status_code == 200
    fin_data = fin.json()["data"]
    assert "on-road price" in fin_data["response_text"].lower()
    assert "emi" in fin_data["response_text"].lower()
    assert fin_data["session_memory"]["user_intent"] == "finance_calculation"


@pytest.mark.asyncio
async def test_recommendation_query_uses_grounded_search_and_updates_memory(client, monkeypatch):
    async def fake_search(query, max_results=5):
        return WebSearchResponse(
            query=query,
            provider="duckduckgo",
            results=[
                WebSearchResult(
                    title="Tata Nexon vs Hyundai Creta Safety & Specs",
                    url="https://example.com/nexon-vs-creta",
                    snippet="Nexon offers 5-star Global NCAP safety while Creta offers a larger cabin.",
                    source_name="example.com",
                )
            ],
        )

    monkeypatch.setattr(web_search_service, "search", fake_search)

    res = await client.post(
        "/api/v1/voice/text",
        json={
            "session_id": "human-rec-1",
            "text": "Compare Tata Nexon vs Hyundai Creta under 15 lakh",
            "synthesize_audio": False,
        },
    )
    assert res.status_code == 200
    data = res.json()["data"]
    assert "recommended_vehicles" not in data
    assert "Nexon" in data["response_text"]
    mem = data["session_memory"]
    assert mem["customer_requirements"]["max_price"] == 1500000.0
    assert len(mem["web_search_results"]) == 1


@pytest.mark.asyncio
async def test_vehicle_list_with_rs_prefix_and_typo_parses_budget_and_responds(client, monkeypatch):
    seen_queries = []

    async def fake_search(query, max_results=5):
        seen_queries.append(query)
        return WebSearchResponse(
            query=query,
            provider="duckduckgo",
            results=[
                WebSearchResult(
                    title="Best Cars Under 50 Lakh in India",
                    url="https://example.com/cars-50-lakh",
                    snippet="Popular options under ₹50 lakh include Toyota Fortuner, BMW X1, and Hyundai Ioniq 5.",
                    source_name="example.com",
                )
            ],
        )

    monkeypatch.setattr(web_search_service, "search", fake_search)

    res = await client.post(
        "/api/v1/voice/text",
        json={
            "session_id": "human-list-50",
            "text": "can i  have list of venhicles of rs.50 lakhs",
            "synthesize_audio": False,
        },
    )
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["session_memory"]["customer_requirements"]["max_price"] == 5000000.0
    assert "50 lakh" in seen_queries[0].lower()
    assert "Fortuner" in data["response_text"]
    assert len(data["session_memory"]["web_search_results"]) == 1
