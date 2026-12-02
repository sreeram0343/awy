import asyncio
from uuid import uuid4
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.staff import issue_credential
from app.db.base import Base
from app.db.session import get_db
from app.main import app


@pytest.mark.asyncio
async def test_leads_and_appointments_survive_new_session_and_prevent_double_booking(tmp_path):
    """
    Phase 1 acceptance test:
    - Records survive independent session/app cycles (SQLite file simulates restart).
    - Concurrent booking attempts for the same vehicle/slot/date cannot reserve twice.
    - Explicit appointment state transitions are enforced.
    - Manager auth is required for vehicle catalog writes.
    """
    db_path = tmp_path / "restart_persist.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_path}", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    async def _override_db():
        async with session_factory() as s:
            yield s

    app.dependency_overrides[get_db] = _override_db
    try:
        async with session_factory() as setup_db:
            dealer_a_mgr = await issue_credential(setup_db, "mgr-a", "dealer-a", "manager")
            dealer_b_mgr = await issue_credential(setup_db, "mgr-b", "dealer-b", "manager")

        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
            # 1. Vehicle write requires manager credential
            unauth_create = await ac.post("/api/v1/vehicles", json={"make": "Tata", "model": "Safari"})
            assert unauth_create.status_code == 401

            created_veh = await ac.post(
                "/api/v1/vehicles",
                headers={"Authorization": f"Bearer {dealer_a_mgr}"},
                json={
                    "make": "Tata",
                    "model": "Harrier",
                    "variant": "Fearless Dark",
                    "fuel_type": "Diesel",
                    "transmission": "6-Speed AT",
                    "ex_showroom_price": 2449000,
                    "ncap_rating": 5,
                },
            )
            assert created_veh.status_code == 200
            harrier_id = created_veh.json()["data"]["id"]

            # 2. Dispatch lead linked to real variant + idempotency key
            lead_payload = {
                "variant_id": harrier_id,
                "user_name": "Kiran Nair",
                "user_email": "kiran@example.org",
                "user_phone": "9847011223",
                "state_code": "KL",
                "dealership_id": "dealer-a",
                "computed_on_road_price": 2850000.0,
                "consent_given": True,
            }
            l1 = await ac.post(
                "/api/v1/leads/dispatch",
                json=lead_payload,
                headers={"X-Idempotency-Key": "lead-idem-1"},
            )
            l2 = await ac.post(
                "/api/v1/leads/dispatch",
                json=lead_payload,
                headers={"X-Idempotency-Key": "lead-idem-1"},
            )
            assert l1.status_code == 200 and l2.status_code == 200
            assert l1.json()["data"]["id"] == l2.json()["data"]["id"]

            # 3. Concurrent test-drive booking on identical slot: exactly one succeeds, one gets 409
            apt_payload = {
                "customer_name": "Kiran Nair",
                "customer_phone": "9847011223",
                "vehicle_model": "Tata Harrier Fearless Dark",
                "dealership_location": "Apex Motors Kochi Central",
                "preferred_date": "2027-02-15",
                "preferred_time_slot": "10:30 AM",
            }
            r1, r2 = await asyncio.gather(
                ac.post(
                    "/api/v1/leads/appointments",
                    headers={"Authorization": f"Bearer {dealer_a_mgr}"},
                    json=apt_payload,
                ),
                ac.post(
                    "/api/v1/leads/appointments",
                    headers={"Authorization": f"Bearer {dealer_a_mgr}"},
                    json=apt_payload,
                ),
            )
            statuses = sorted([r1.status_code, r2.status_code])
            assert statuses == [200, 409]
            winner = r1 if r1.status_code == 200 else r2
            apt_id = winner.json()["data"]["id"]

            # 4. Appointment state transitions: requested -> confirmed -> completed; invalid completed -> cancelled fails
            c_resp = await ac.patch(
                f"/api/v1/leads/appointments/{apt_id}/status",
                headers={"Authorization": f"Bearer {dealer_a_mgr}"},
                json={"status": "confirmed"},
            )
            assert c_resp.status_code == 200
            assert c_resp.json()["data"]["status"] == "confirmed"

            done_resp = await ac.patch(
                f"/api/v1/leads/appointments/{apt_id}/status",
                headers={"Authorization": f"Bearer {dealer_a_mgr}"},
                json={"status": "completed"},
            )
            assert done_resp.status_code == 200

            bad_resp = await ac.patch(
                f"/api/v1/leads/appointments/{apt_id}/status",
                headers={"Authorization": f"Bearer {dealer_a_mgr}"},
                json={"status": "cancelled"},
            )
            assert bad_resp.status_code == 409

            # 5. Cross-dealership isolation check
            b_leads = await ac.get("/api/v1/leads", headers={"Authorization": f"Bearer {dealer_b_mgr}"})
            assert b_leads.status_code == 200
            assert b_leads.json()["data"] == []

        # Simulate fresh app client reading persisted DB after restart
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac_restart:
            a_leads = await ac_restart.get("/api/v1/leads", headers={"Authorization": f"Bearer {dealer_a_mgr}"})
            assert len(a_leads.json()["data"]) == 1
            a_apts = await ac_restart.get("/api/v1/leads/appointments", headers={"Authorization": f"Bearer {dealer_a_mgr}"})
            assert len(a_apts.json()["data"]) == 1
            assert a_apts.json()["data"][0]["status"] == "completed"
    finally:
        app.dependency_overrides.clear()
        await engine.dispose()
