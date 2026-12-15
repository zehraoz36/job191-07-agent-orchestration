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
        # ranges
        ("2-3 eggs", 2, "4-6 eggs"),
        ("2 - 3 eggs", 2, "4 - 6 eggs"),
        ("2\u20133 eggs", 2, "4\u20136 eggs"),
        ("1 1/2-2 cups milk", 2, "3-4 cups milk"),
        ("2-inch piece ginger", 2, "4-inch piece ginger"),
        # unicode fractions
        ("1\u00bd cups flour", 3, "4.5 cups flour"),
        ("1\u00bd cups flour", 2, "3 cups flour"),
        ("\u00bd tsp salt", 2, "1 tsp salt"),
        ("\u2153 cup oil", 3, "1 cup oil"),
        # thousands separators
        ("1,000 g flour", 0.5, "500 g flour"),
        ("1,000 g flour", 2, "2,000 g flour"),
        ("1,500 g flour", 1, "1,500 g flour"),
        # formatting: no sci notation, never zero from a positive quantity
        ("200 g flour", 1e12, "200000000000000 g flour"),
        ("200 g flour", 1e-6, "0.0002 g flour"),
        ("1 egg", 0.001, "0.001 egg"),
        ("1 egg", 0.0004, "0.0004 egg"),
        # rounding: 2 dp, half up, trailing zeros dropped
        ("1 3/4 cups", 1.5, "2.63 cups"),
        ("2 cups milk", 1 / 3, "0.67 cups milk"),
        ("1 cup", 1.005, "1.01 cup"),
        ("3 eggs", 0.5, "1.5 eggs"),
        # comma decimals / malformed groups are left unchanged
        ("1,5 kg potatoes", 2, "1,5 kg potatoes"),
        ("1,00 g salt", 2, "1,00 g salt"),
        ("1,0000 g salt", 2, "1,0000 g salt"),
        ("1,000,5 g salt", 2, "1,000,5 g salt"),
        ("12,345,678 g", 2, "24,691,356 g"),
        ("2 eggs, beaten", 2, "4 eggs, beaten"),
        # hyphenated mixed numbers
        ("1-1/2 cups flour", 2, "3 cups flour"),
        ("1-1/2-2 cups flour", 2, "3-4 cups flour"),
        ("2-1/4 tsp salt", 4, "9 tsp salt"),
        # compound sizes are left alone
        ("2x3 cm tray", 2, "2x3 cm tray"),
        ("2 x 3 cm tray", 2, "2 x 3 cm tray"),
        ("2 (14 oz) cans tomatoes", 2, "4 (14 oz) cans tomatoes"),
        # no-space units, identity, zero, whitespace
        ("1.5kg potatoes", 2, "3kg potatoes"),
        ("200g", 2, "400g"),
        ("200 g flour", 1, "200 g flour"),
        ("0 g x", 2, "0 g x"),
        ("  200 g flour", 2, "  400 g flour"),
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


def test_huge_factor_rejected_422():
    rid = _mk(["1 egg"])
    assert client.get(f"/recipes/{rid}/scaled", params={"factor": 1e7}).status_code == 422


def test_max_factor_ok():
    rid = _mk(["1 egg"])
    r = client.get(f"/recipes/{rid}/scaled", params={"factor": 1000000})
    assert r.json()["ingredients"] == ["1000000 egg"]
