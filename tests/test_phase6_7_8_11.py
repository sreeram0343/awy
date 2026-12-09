import pytest


@pytest.mark.asyncio
async def test_consent_aware_customer_memory_and_withdrawal(client):
    # 1. Create customer
    c_resp = await client.post(
        "/api/v1/memory/customers",
        json={"dealership_id": "apex-kerala-01", "name": "Meera Nair", "phone": "9847055667"},
    )
    assert c_resp.status_code == 200
    cid = c_resp.json()["data"]["id"]

    # 2. Without consent, preference write is rejected (403)
    denied = await client.put(
        f"/api/v1/memory/customers/{cid}/preferences",
        json={"dealership_id": "apex-kerala-01", "key": "fuel_type", "value": "EV"},
    )
    assert denied.status_code == 403

    # 3. Grant persistent_memory consent -> store confirmed preference -> retrieve it
    g_resp = await client.post(
        "/api/v1/memory/consent",
        json={
            "customer_id": cid,
            "dealership_id": "apex-kerala-01",
            "purpose": "persistent_memory",
            "granted": True,
        },
    )
    assert g_resp.status_code == 200
    assert g_resp.json()["data"]["granted"] is True

    p_resp = await client.put(
        f"/api/v1/memory/customers/{cid}/preferences",
        json={"dealership_id": "apex-kerala-01", "key": "budget_max_inr", "value": 1500000, "source": "confirmed"},
    )
    assert p_resp.status_code == 200

    mem_resp = await client.get(f"/api/v1/memory/customers/{cid}?dealership_id=apex-kerala-01")
    assert mem_resp.status_code == 200
    assert mem_resp.json()["data"]["consent_active"] is True
    assert len(mem_resp.json()["data"]["preferences"]) == 1

    # 4. Withdraw consent -> revoked memory must no longer be retrieved
    w_resp = await client.post(
        "/api/v1/memory/consent",
        json={
            "customer_id": cid,
            "dealership_id": "apex-kerala-01",
            "purpose": "persistent_memory",
            "granted": False,
        },
    )
    assert w_resp.status_code == 200

    mem_after = await client.get(f"/api/v1/memory/customers/{cid}?dealership_id=apex-kerala-01")
    assert mem_after.status_code == 200
    assert mem_after.json()["data"]["consent_active"] is False
    assert mem_after.json()["data"]["preferences"] == []


@pytest.mark.asyncio
async def test_evaluation_runner_feedback_and_observability(client, test_db):
    # 1. Liveness, readiness, and correlation header
    live = await client.get("/api/v1/health/live")
    assert live.status_code == 200
    assert "x-request-id" in live.headers
    assert live.headers["x-content-type-options"] == "nosniff"

    ready = await client.get("/api/v1/health/ready")
    assert ready.status_code == 200
    assert ready.json()["data"]["database"] == "healthy"

    # 2. Submit real feedback and run real LangGraph evaluation
    fb = await client.post(
        "/api/v1/operations/feedback",
        json={
            "query": "Automatic SUV under 15 lakh",
            "response_text": "Tata Nexon Fearless Plus S",
            "rating": "positive",
            "category": "accuracy",
            "language": "en",
        },
    )
    assert fb.status_code == 200

    from app.core.staff import issue_credential
    assert (await client.get("/api/v1/operations/evaluation")).status_code == 401
    assert (await client.post("/api/v1/voice/evaluate-benchmark")).status_code == 401
    public = (await client.get("/api/v1/voice/evaluation")).json()["data"]
    assert "recent_feedback" not in public
    viewer = await issue_credential(test_db, "viewer", "other", "viewer")
    client.headers["Authorization"] = f"Bearer {viewer}"
    assert (await client.post("/api/v1/operations/evaluate", json={})).status_code == 403
    assert (await client.get("/api/v1/operations/evaluation")).json()["data"]["recent_feedback"] == []
    manager = await issue_credential(test_db, "manager", "apex-kerala-01", "manager")
    client.headers["Authorization"] = f"Bearer {manager}"
    assert (await client.post("/api/v1/operations/evaluate", json={"dealership_id": "other"})).status_code == 403
    ev = await client.post(
        "/api/v1/operations/evaluate",
        json={"prompt_version": "v1.1", "config_version": "v1.1"},
    )
    assert ev.status_code == 200
    ev_data = ev.json()["data"]
    assert ev_data["total_cases"] == 6
    assert ev_data["passed_cases"] == 6

    summary = await client.get("/api/v1/operations/evaluation")
    assert summary.status_code == 200
    s_data = summary.json()["data"]
    assert s_data["measured"] is True
    assert s_data["feedback_count"] == 1
    assert s_data["latest_benchmark"]["prompt_version"] == "v1.1"

    metrics = await client.get("/api/v1/metrics")
    assert metrics.status_code == 200
    assert metrics.json()["data"]["request_count"] >= 5

    diag = await client.get("/api/v1/health/diagnostics")
    assert diag.status_code == 200
    diag_data = diag.json()["data"]
    assert "services" in diag_data
    assert "gemini_llm" in diag_data["services"]
    assert "elevenlabs_voice" in diag_data["services"]


@pytest.mark.asyncio
async def test_governed_improvement_proposals_lifecycle(client, test_db):
    from app.core.staff import issue_credential

    mgr_token = await issue_credential(test_db, "prop-mgr", "apex-kerala-01", "manager")
    viewer_token = await issue_credential(test_db, "prop-view", "apex-kerala-01", "viewer")

    # Record negative customer feedback to trigger a real proposal
    fb = await client.post(
        "/api/v1/operations/feedback",
        json={
            "query": "Does Creta come in AWD?",
            "response_text": "Here are Creta details.",
            "rating": "negative",
            "category": "missing_attribute",
            "language": "en",
        },
    )
    assert fb.status_code == 200

    # Viewers cannot generate or approve proposals
    assert (
        await client.post(
            "/api/v1/operations/proposals/generate",
            headers={"Authorization": f"Bearer {viewer_token}"},
        )
    ).status_code == 403

    gen = await client.post(
        "/api/v1/operations/proposals/generate",
        headers={"Authorization": f"Bearer {mgr_token}"},
    )
    assert gen.status_code == 200
    proposals = gen.json()["data"]
    assert len(proposals) >= 1
    pid = proposals[0]["id"]
    assert proposals[0]["status"] == "draft"

    # Manager reviews & approves, then can roll back
    app_resp = await client.post(
        f"/api/v1/operations/proposals/{pid}/review",
        headers={"Authorization": f"Bearer {mgr_token}"},
        json={"decision": "approved", "notes": "Verified against evaluation suite"},
    )
    assert app_resp.status_code == 200
    assert app_resp.json()["data"]["status"] == "approved"

    rb_resp = await client.post(
        f"/api/v1/operations/proposals/{pid}/review",
        headers={"Authorization": f"Bearer {mgr_token}"},
        json={"decision": "rolled_back", "notes": "Reverted to baseline prompt"},
    )
    assert rb_resp.status_code == 200
    assert rb_resp.json()["data"]["status"] == "rolled_back"


@pytest.mark.asyncio
async def test_profile_lookup_rejects_conflicting_contacts(client):
    path = "/api/v1/memory/customers"
    first = {"name": "First", "phone": "9000000001", "email": "first@example.invalid"}
    second = {"name": "Second", "phone": "9000000002", "email": "second@example.invalid"}
    saved = (await client.post(path, json=first)).json()["data"]
    assert (await client.post(path, json=second)).status_code == 200
    for email in (second["email"], "different@example.invalid"):
        response = await client.post(path, json={**first, "email": email})
        assert response.status_code == 409
        assert saved["id"] not in response.text
    assert (await client.post(path, json=first)).json()["data"]["id"] == saved["id"]
