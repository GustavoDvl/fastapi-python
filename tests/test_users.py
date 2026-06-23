import pytest
from httpx import AsyncClient, ASGITransport
from main import app


@pytest.mark.asyncio
async def test_create_user():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/users/", json={"name": "Gustavo", "email": "gustavo@email.com"})
    assert response.status_code == 201
    assert response.json()["email"] == "gustavo@email.com"


@pytest.mark.asyncio
async def test_create_user_invalid_email():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/users/", json={"name": "Gustavo", "email": "nao-e-email"})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_user_not_found():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/users/99999")
    assert response.status_code == 404
