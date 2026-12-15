from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def _mk(title, ingredients):
    return client.post("/recipes", json={"title": title, "ingredients": ingredients}).json()["id"]


def test_merges_and_dedupes_in_first_seen_order():
    a = _mk("A", ["Flour", "milk", "eggs"])
    b = _mk("B", ["  flour ", "Sugar", "MILK"])
    r = client.get(f"/shopping-list?ids={a},{b}")
    assert r.status_code == 200
    assert r.json() == {"ids": [a, b], "ingredients": ["Flour", "milk", "eggs", "Sugar"]}


def test_duplicate_ids_and_spaces_ok():
    a = _mk("A", ["salt"])
    r = client.get(f"/shopping-list?ids={a}, {a}")
    assert r.status_code == 200
    assert r.json()["ingredients"] == ["salt"]


def test_blank_ingredients_skipped():
    a = _mk("A", ["  ", "salt"])
    assert client.get(f"/shopping-list?ids={a}").json()["ingredients"] == ["salt"]


def test_unknown_ids_404_names_them():
    a = _mk("A", ["salt"])
    r = client.get(f"/shopping-list?ids={a},987654,987655")
    assert r.status_code == 404
    assert "987654" in r.json()["detail"] and "987655" in r.json()["detail"]


def test_malformed_ids_422():
    for q in ["", "abc", "1,,2", "1,x", "0", "-3"]:
        r = client.get("/shopping-list", params={"ids": q})
        assert r.status_code == 422, q
        assert "ids" in r.json()["detail"]


def test_missing_ids_422():
    assert client.get("/shopping-list").status_code == 422
