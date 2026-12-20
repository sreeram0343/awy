from datetime import datetime, timezone

import pytest

from app.agents import advisor
from app.services.web_search_service import WebSearchResponse, WebSearchResult, web_search_service


def test_advisor_phase2_query_includes_segment_tx_budget_city_and_year():
    reqs = {
        "body_type": "SUV",
        "transmission": "Automatic",
        "max_price": 1200000.0,
        "price_basis": "on-road",
        "city": "Kochi",
    }
    query = advisor.build_advisor_search_query(reqs, current_year=2026)
    assert "SUV" in query
    assert "Automatic" in query
    assert "under 12 lakh" in query
    assert "on-road" in query
    assert "Kochi" in query
    assert "2026" in query


def test_hard_budget_filter_and_strict_transmission_matching():
    results = [
        {
            "title": "Hyundai Exter SX AMT ₹9.40 lakh ex-showroom",
            "snippet": "Tata Nexon Smart Manual starts at ₹8.00 lakh ex-showroom. "
                       "Maruti Brezza VXi AT ₹11.15 lakh ex-showroom. "
                       "Hyundai Creta S(O) CVT ₹13.20 lakh ex-showroom. "
                       "Toyota Innova Hycross ZX(O) Automatic ₹30.98 lakh ex-showroom.",
            "source_name": "cardekho.com",
            "url": "https://cardekho.com/suv-auto",
        }
    ]
    reqs = {
        "max_price": 1200000.0,
        "price_basis": "ex-showroom",
        "transmission": "Automatic",
        "payment": "emi",
        "usage": "city",
    }
    candidates = advisor.extract_vehicle_candidates(results, reqs)
    primary, slightly_over, discarded = advisor.filter_advisor_candidates(candidates, reqs)

    primary_names = [c["name"] for c in primary]
    over_names = [c["name"] for c in slightly_over]
    discarded_names = [c["name"] for c in discarded]

    assert any("Exter SX AMT" in n for n in primary_names)
    assert any("Brezza VXi AT" in n for n in primary_names)
    # Lowercase preposition "at ₹8.00 lakh" on Manual Nexon MUST NOT match Automatic
    assert not any("Nexon" in n for n in primary_names)
    assert any("Nexon" in n for n in discarded_names)
    # Creta at 13.20L is within +15% of 12L -> Slightly Over Budget only
    assert any("Creta" in n for n in over_names)
    assert not any("Creta" in n for n in primary_names)
    # Hycross at 30.98L is discarded
    assert any("Innova" in n for n in discarded_names)

    reply = advisor.format_advisor_recommendations(primary, slightly_over, "SUV Automatic under 12 lakh", reqs)
    assert "Price & Source:" in reply
    assert "Why it fits:" in reply
    assert "One trade-off:" in reply
    assert "Est. EMI:" in reply
    assert "Slightly Over Budget" in reply


@pytest.mark.asyncio
async def test_phase1_to_phase2_transition_invokes_mandatory_web_search(client, monkeypatch):
    queries = []
    year = str(datetime.now(timezone.utc).year)

    async def fake_search(query, max_results=6):
        queries.append(query)
        return WebSearchResponse(
            query=query,
            provider="duckduckgo",
            results=[
                WebSearchResult(
                    title="Hyundai Exter SX AMT - Rs. 8.95 lakh ex-showroom",
                    snippet="Maruti Suzuki Ignis Zeta AMT Rs. 7.80 lakh ex-showroom.",
                    url="https://example.com/auto-under-10",
                    source_name="example.com",
                )
            ],
        )

    monkeypatch.setattr(web_search_service, "search", fake_search)

    # Turn 1: missing criteria -> Phase 1 asks concisely without guessing prices
    t1 = await client.post(
        "/api/v1/voice/text",
        json={"session_id": "adv-1", "text": "Recommend a car for me", "synthesize_audio": False},
    )
    assert t1.status_code == 200
    r1 = t1.json()["data"]["response_text"]
    assert "Total budget" in r1
    assert "Payment method" in r1
    assert "manual vs. automatic" in r1.lower()
    assert queries == []

    # Turn 2: budget + automatic + city -> immediately transitions to Phase 2 web research
    t2 = await client.post(
        "/api/v1/voice/text",
        json={
            "session_id": "adv-1",
            "text": "Under 10 lakh on-road, automatic, Kochi, EMI",
            "synthesize_audio": False,
        },
    )
    assert t2.status_code == 200
    assert len(queries) == 1
    assert "Automatic" in queries[0]
    assert "10 lakh" in queries[0]
    assert "Kochi" in queries[0]
    assert year in queries[0]
    r2 = t2.json()["data"]["response_text"]
    assert "Hyundai Exter SX AMT" in r2
    assert "Price & Source:" in r2
    assert "Est. EMI:" in r2
    assert "One trade-off:" in r2


@pytest.mark.asyncio
async def test_zero_match_fallback_reports_search_and_closest_option(client, monkeypatch):
    async def fake_search(query, max_results=6):
        return WebSearchResponse(
            query=query,
            provider="duckduckgo",
            results=[
                WebSearchResult(
                    title="Hyundai Exter SX AMT ₹7.40 lakh ex-showroom",
                    snippet="Compact SUV with AMT gearbox.",
                    url="https://example.com/exter",
                    source_name="example.com",
                )
            ],
        )

    monkeypatch.setattr(web_search_service, "search", fake_search)

    res = await client.post(
        "/api/v1/voice/text",
        json={
            "session_id": "adv-zero",
            "text": "Best automatic SUV under 6.8 lakh ex-showroom",
            "synthesize_audio": False,
        },
    )
    assert res.status_code == 200
    text = res.json()["data"]["response_text"]
    assert "No verified **Automatic** cars" in text
    assert "Closest available option:" in text
    assert "Hyundai Exter SX AMT" in text
    assert "pre-owned" in text.lower()
    assert "transmission" in text.lower()
