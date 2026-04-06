import pytest


@pytest.mark.asyncio
async def test_health_check(client):
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "agentforge"
    assert data["version"] == "0.1.0"


@pytest.mark.asyncio
async def test_health_check_fields(client):
    response = await client.get("/api/v1/health")
    data = response.json()
    assert set(data.keys()) == {"status", "service", "version"}
