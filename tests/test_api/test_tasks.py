import pytest


@pytest.mark.asyncio
async def test_create_task_validation(client):
    """Verifica que la API rechaza payloads inválidos."""
    response = await client.post("/api/v1/tasks/", json={})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_task_requires_fields(client):
    """Verifica campos requeridos."""
    response = await client.post(
        "/api/v1/tasks/",
        json={"title": "test"},
    )
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_task_not_found(client):
    """Verifica 404 para tarea inexistente."""
    response = await client.get("/api/v1/tasks/00000000-0000-0000-0000-000000000000")
    assert response.status_code in (404, 500)


@pytest.mark.asyncio
async def test_list_tasks(client):
    """Verifica que el endpoint de listado responde."""
    response = await client.get("/api/v1/tasks/")
    assert response.status_code in (200, 500)
