"""Tests for authenticated pantry storage."""

import pytest

from app import create_app


@pytest.fixture
def app(tmp_path):
    return create_app(database=str(tmp_path / "test.db"), secret_key="test-secret")


@pytest.fixture
def client(app):
    test_client = app.test_client()
    test_client.post(
        "/api/register",
        json={"email": "a@example.com", "password": "password123"},
    )
    test_client.post(
        "/api/login",
        json={"email": "a@example.com", "password": "password123"},
    )
    return test_client


def test_pantry_items_persist_and_can_be_removed(client):
    response = client.post("/api/pantry", json={"ingredients": [" Rice ", "eggs", "rice"]})
    assert response.status_code == 201
    body = response.get_json()
    assert body["added"] == ["rice", "eggs"]
    assert {item["name"] for item in body["items"]} == {"rice", "eggs"}

    rice = next(item for item in body["items"] if item["name"] == "rice")
    assert client.get("/api/pantry").get_json()["items"] == body["items"]
    assert client.delete(f"/api/pantry/{rice['id']}").status_code == 200
    assert [item["name"] for item in client.get("/api/pantry").get_json()["items"]] == ["eggs"]


def test_pantry_is_private_to_each_account(app, client):
    client.post("/api/pantry", json={"ingredients": ["rice"]})
    other = app.test_client()
    other.post(
        "/api/register",
        json={"email": "b@example.com", "password": "password123"},
    )
    other.post(
        "/api/login",
        json={"email": "b@example.com", "password": "password123"},
    )
    assert other.get("/api/pantry").get_json() == {"items": []}


def test_pantry_rejects_bad_input_and_requires_login(app, client):
    assert client.post("/api/pantry", json={"ingredients": ["x" * 51]}).status_code == 400
    assert app.test_client().get("/api/pantry").status_code == 401
