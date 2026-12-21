import pytest
from app.api.v1.endpoints import auth as auth_endpoint


@pytest.mark.asyncio
async def test_auth_config_returns_public_flags(client):
    res = await client.get("/api/v1/auth/config")
    assert res.status_code == 200
    data = res.json()["data"]
    assert "google_enabled" in data
    assert "google_client_id" in data


@pytest.mark.asyncio
async def test_google_auth_issues_verified_session_token(client, monkeypatch):
    async def fake_verify(credential=None, access_token=None):
        assert credential == "fake-google-id-token-123"
        return {
            "sub": "google-sub-1",
            "email": "driver@example.com",
            "name": "Ananya Menon",
            "picture": "https://example.com/avatar.png",
        }

    monkeypatch.setattr(auth_endpoint, "verify_google_identity", fake_verify)

    res = await client.post(
        "/api/v1/auth/google",
        json={"credential": "fake-google-id-token-123", "preferred_language": "en"},
    )
    assert res.status_code == 200
    payload = res.json()["data"]
    token = payload["token"]
    customer = payload["customer"]
    assert customer["email"] == "driver@example.com"
    assert customer["name"] == "Ananya Menon"
    assert customer["auth_provider"] == "google"

    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["data"]["id"] == customer["id"]
    assert me.json()["data"]["email"] == "driver@example.com"


@pytest.mark.asyncio
async def test_auth_me_rejects_invalid_token(client):
    res = await client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid.token.value"})
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_google_auth_fails_closed_without_client_id(client, monkeypatch):
    from app.core.config import settings

    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", None)
    res = await client.post(
        "/api/v1/auth/google",
        json={"credential": "fake-google-id-token-123"},
    )
    assert res.status_code == 503
