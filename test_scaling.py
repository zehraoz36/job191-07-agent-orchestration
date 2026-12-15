import pytest
from fastapi.testclient import TestClient

from main import app, _scale_ingredient

client = TestClient(app)


def _mk(ingredients):
    return client.post("/recipes", json={"title": "S", "ingredients": ingredients}).json()["id"]


def test_scaled_endpoint_doubles_quantities():
    rid = _mk(["200 g flour", "2 eggs", "salt to taste"])
    r = client.get(f"/recipes/{rid}/scaled", params={"factor": 2})
    assert r.status_code == 200
    body = r.json()
    assert body["ingredients"] == ["400 g flour", "4 eggs", "salt to taste"]
    assert body["id"] == rid and body["factor"] == 2


def test_scaled_fractional_factor():
    rid = _mk(["200 g flour"])
    r = client.get(f"/recipes/{rid}/scaled", params={"factor": 0.5})
    assert r.json()["ingredients"] == ["100 g flour"]


def test_original_recipe_unchanged():
    rid = _mk(["200 g flour"])
    client.get(f"/recipes/{rid}/scaled", params={"factor": 3})
    assert client.get(f"/recipes/{rid}").json()["ingredients"] == ["200 g flour"]


@pytest.mark.parametrize(
    "text,factor,expected",
    [
        ("1/2 cup milk", 2, "1 cup milk"),
        ("1 1/2 cups sugar", 2, "3 cups sugar"),
        ("1.5 tsp salt", 2, "3 tsp salt"),
        ("1 onion", 1 / 3, "0.33 onion"),
        ("a pinch of pepper", 2, "a pinch of pepper"),
        ("1/0 weird", 2, "1/0 weird"),
    ],
)
def test_scale_ingredient(text, factor, expected):
    assert _scale_ingredient(text, factor) == expected


def test_unknown_recipe_404():
    assert client.get("/recipes/99999/scaled", params={"factor": 2}).status_code == 404


@pytest.mark.parametrize("factor", ["0", "-1", "abc", "nan", "inf"])
def test_bad_factor_422(factor):
    rid = _mk(["1 egg"])
    assert client.get(f"/recipes/{rid}/scaled", params={"factor": factor}).status_code == 422


def test_missing_factor_422():
    rid = _mk(["1 egg"])
    assert client.get(f"/recipes/{rid}/scaled").status_code == 422
