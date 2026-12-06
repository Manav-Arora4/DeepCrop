"""X-API-Key auth: app routes need the app key, ingest takes the device key, /health stays open."""

import pytest

from backend.core.config import get_settings


@pytest.fixture
def keys(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "APP_API_KEY", "app-key")
    monkeypatch.setattr(s, "DEVICE_API_KEY", "dev-key")


READING = {"device_id": "d1", "crop_id": "tomato", "plant_id": "plant_01", "temperature": 24.0}


@pytest.mark.asyncio
async def test_health_is_open(client, keys):
    assert (await client.get("/health")).status_code == 200


@pytest.mark.asyncio
async def test_app_routes_reject_missing_wrong_and_device_key(client, keys):
    assert (await client.get("/crops")).status_code == 401
    assert (await client.get("/crops", headers={"X-API-Key": "nope"})).status_code == 401
    assert (await client.get("/crops", headers={"X-API-Key": "dev-key"})).status_code == 401
    assert (await client.get("/crops", headers={"X-API-Key": "app-key"})).status_code == 200


@pytest.mark.asyncio
async def test_ingest_accepts_device_key_but_device_cannot_read(client, keys):
    assert (await client.post("/sensors/reading", json=READING)).status_code == 401
    r = await client.post("/sensors/reading", json=READING, headers={"X-API-Key": "dev-key"})
    assert r.status_code != 401
    q = {"plant_id": "plant_01", "crop_id": "tomato"}
    assert (await client.get("/sensors/latest", params=q, headers={"X-API-Key": "dev-key"})).status_code == 401


@pytest.mark.asyncio
async def test_auth_is_off_when_no_keys_configured(client):
    assert (await client.get("/crops")).status_code == 200
