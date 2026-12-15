from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def _make(title, tags):
    r = client.post("/recipes", json={"title": title, "tags": tags})
    assert r.status_code == 200
    return r.json()["id"]


def _ids(resp):
    assert resp.status_code == 200
    return {rec["id"] for rec in resp.json()}


def test_filter_by_tag():
    a = _make("TF Pancakes", ["tfbreakfast"])
    b = _make("TF Soup", ["tflunch"])
    ids = _ids(client.get("/recipes", params={"tag": "tfbreakfast"}))
    assert a in ids and b not in ids


def test_tag_case_insensitive_and_trimmed():
    a = _make("TF Eggs", ["TfBrunch"])
    assert a in _ids(client.get("/recipes", params={"tag": "  tfbrunch "}))
    assert a in _ids(client.get("/recipes", params={"tag": "TFBRUNCH"}))


def test_unknown_tag_returns_empty_list():
    r = client.get("/recipes", params={"tag": "no-such-tag-xyz"})
    assert r.status_code == 200
    assert r.json() == []


def test_empty_or_blank_tag_means_no_filter():
    a = _make("TF Plain", [])
    everything = _ids(client.get("/recipes"))
    assert a in everything
    assert _ids(client.get("/recipes?tag=")) == everything
    assert _ids(client.get("/recipes", params={"tag": "   "})) == everything
