import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.services.web_search_service import WebSearchResponse, WebSearchResult, web_search_service


@pytest.mark.asyncio
async def test_web_search_empty_query():
    res = await web_search_service.search("   ")
    assert res.results == []
    assert res.error is not None


@pytest.mark.asyncio
async def test_web_search_endpoint(monkeypatch):
    async def mock_search(query: str, max_results=None):
        return WebSearchResponse(
            query=query,
            provider="mock",
            results=[
                WebSearchResult(
                    title="2026 Tata Nexon EV Review",
                    snippet="Updated range and charging specs for 2026.",
                    url="https://www.autocarindia.com/car-reviews/nexon-ev-2026",
                    source_name="autocarindia.com",
                )
            ],
        )

    monkeypatch.setattr(web_search_service, "search", mock_search)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post("/api/v1/agents/web-search", json={"query": "Tata Nexon EV 2026"})
    assert resp.status_code == 200
    body = resp.json()["data"]
    assert body["provider"] == "mock"
    assert len(body["results"]) == 1
    assert body["results"][0]["source_name"] == "autocarindia.com"


@pytest.mark.asyncio
async def test_agent_turn_with_web_search(monkeypatch):
    async def mock_search(query: str, max_results=None):
        return WebSearchResponse(
            query=query,
            provider="mock",
            results=[
                WebSearchResult(
                    title="Hyundai Creta Electric Price",
                    snippet="Starts at Rs 17.99 lakh ex-showroom.",
                    url="https://www.cardekho.com/hyundai/creta-electric",
                    source_name="cardekho.com",
                )
            ],
        )

    monkeypatch.setattr(web_search_service, "search", mock_search)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/agents/turn",
            json={
                "conversation_id": "test-web-search-conv",
                "user_input": "What is the price of Hyundai Creta Electric?",
                "web_search": True,
            },
        )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["web_search_used"] is True
    assert len(data["web_search_results"]) == 1
    assert "[1]" in data["response_text"]
