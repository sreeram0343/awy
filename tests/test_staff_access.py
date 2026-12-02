from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import delete

from app.core.staff import issue_credential
from app.models.staff import StaffCredential


async def auth(db, user, dealer, role):
    token = await issue_credential(db, user, dealer, role)
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_tenant_and_role_boundaries(client, test_db):
    endpoint = "/api/v1/leads"
    lead = {"variant_id": str(uuid4()), "user_name": "Test User", "user_email": "test@example.org",
            "user_phone": "1234567890", "state_code": "KL", "dealership_id": "dealer-a",
            "computed_on_road_price": 100000, "consent_given": True}
    saved = await client.post(f"{endpoint}/dispatch", json=lead)
    assert saved.status_code == 200
    lead_id = saved.json()["data"]["id"]
    manager = await auth(test_db, "alice", "dealer-a", "manager")
    outsider = await auth(test_db, "bob", "dealer-b", "manager")
    viewer = await auth(test_db, "reader", "dealer-a", "viewer")
    for suffix in ("", "/appointments", "/access"):
        assert (await client.get(endpoint + suffix)).status_code == 401
    access = await client.get(endpoint + "/access", headers=viewer)
    assert access.json()["data"] == {"dealership_id": "dealer-a", "role": "viewer"}
    assert access.headers["cache-control"] == "private, no-store"
    assert (await client.post(endpoint + "/appointments", json={})).status_code == 401
    path = f"{endpoint}/{lead_id}/status"
    payload = {"status": "contacted"}
    assert (await client.patch(path, json=payload)).status_code == 401
    assert (await client.patch(path, headers=outsider, json=payload)).status_code == 404
    assert (await client.patch(path, headers=viewer, json=payload)).status_code == 403
    assert (await client.patch(path, headers=manager, json=payload)).status_code == 200
    assert (await client.get(endpoint, headers=outsider)).json()["data"] == []
    rows = (await client.get(endpoint, headers=viewer)).json()["data"]
    assert next(row for row in rows if row["id"] == lead_id)["status"] == "contacted"
    apt = {"customer_name": "Test Driver", "customer_phone": "1234567890",
           "vehicle_model": "Nexon", "preferred_date": "2027-01-01", "preferred_time_slot": "10:00 AM"}
    assert (await client.post(endpoint + "/appointments", headers=viewer, json=apt)).status_code == 403
    result = await client.post(endpoint + "/appointments", headers=manager, json=apt)
    assert result.json()["data"]["dealership_id"] == "dealer-a"
    assert (await client.get(endpoint + "/appointments", headers=outsider)).json()["data"] == []


@pytest.mark.asyncio
async def test_credential_rotation_expiry_and_revocation(client, test_db):
    endpoint = "/api/v1/leads"
    original = await auth(test_db, "staff", "alpha", "viewer")
    rotated = await auth(test_db, "staff", "beta", "manager")
    assert (await client.get(endpoint, headers=original)).status_code == 401
    assert (await client.get(endpoint, headers=rotated)).status_code == 200
    row = await test_db.get(StaffCredential, "staff")
    assert row.token_digest not in rotated["Authorization"]
    row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
    await test_db.commit()
    assert (await client.get(endpoint, headers=rotated)).status_code == 401
    current = await auth(test_db, "staff", "beta", "manager")
    await test_db.execute(delete(StaffCredential))
    await test_db.commit()
    assert (await client.get(endpoint, headers=current)).status_code == 401
