"""Tests for authenticated pantry storage."""

from io import BytesIO

import pytest

from app import create_app
from ratelimit import RateLimiter


class FakeImageGenerator:
    def __init__(self, ingredients=("eggs", "milk")):
        self.ingredients = ingredients
        self.calls = []

    def recognize_ingredients(self, image_bytes, mime_type):
        self.calls.append((image_bytes, mime_type))
        return list(self.ingredients), "test-model"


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


def test_image_scan_requires_login(app):
    response = app.test_client().post("/api/pantry/recognize-image")
    assert response.status_code == 401


def test_image_scan_returns_suggestions_without_saving_them(app, client):
    generator = FakeImageGenerator()
    app.extensions["recipe_generator"] = generator
    response = client.post("/api/pantry/recognize-image", data={
        "image": (BytesIO(b"\xff\xd8\xfffridge image"), "fridge.jpg", "image/jpeg"),
    })
    assert response.status_code == 200
    assert response.get_json() == {"ingredients": ["eggs", "milk"], "model": "test-model"}
    assert generator.calls == [(b"\xff\xd8\xfffridge image", "image/jpeg")]
    assert client.get("/api/pantry").get_json() == {"items": []}

    added = client.post("/api/pantry", json={"ingredients": response.get_json()["ingredients"]})
    assert added.get_json()["added"] == ["eggs", "milk"]


@pytest.mark.parametrize("filename,mime_type,contents", [
    ("note.txt", "text/plain", b"not an image"),
    ("fake.jpg", "image/jpeg", b"not actually a jpeg"),
    ("fake.png", "image/png", b"\xff\xd8\xffwrong format"),
])
def test_image_scan_rejects_unsupported_or_mismatched_images(app, client, filename, mime_type, contents):
    generator = FakeImageGenerator()
    app.extensions["recipe_generator"] = generator
    response = client.post("/api/pantry/recognize-image", data={
        "image": (BytesIO(contents), filename, mime_type),
    })
    assert response.status_code == 400
    assert "error" in response.get_json()
    assert generator.calls == []


def test_image_scan_rejects_oversized_file_before_gemini(app, client):
    generator = FakeImageGenerator()
    app.extensions["recipe_generator"] = generator
    oversized = b"\xff\xd8\xff" + b"x" * app.config["MAX_IMAGE_BYTES"]
    response = client.post("/api/pantry/recognize-image", data={
        "image": (BytesIO(oversized), "fridge.jpg", "image/jpeg"),
    })
    assert response.status_code == 413
    assert generator.calls == []


def test_image_scan_is_rate_limited_per_user(app, client):
    generator = FakeImageGenerator()
    app.extensions["recipe_generator"] = generator
    app.extensions["scan_limiter"] = RateLimiter([(1, 60)])
    image = (BytesIO(b"\xff\xd8\xfffridge image"), "fridge.jpg", "image/jpeg")
    assert client.post("/api/pantry/recognize-image", data={"image": image}).status_code == 200
    response = client.post("/api/pantry/recognize-image", data={
        "image": (BytesIO(b"\xff\xd8\xfffridge image"), "fridge.jpg", "image/jpeg"),
    })
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "60"
