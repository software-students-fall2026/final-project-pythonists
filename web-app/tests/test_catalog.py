from urllib.parse import parse_qs, urlsplit

import mongomock
import pytest

from app import create_app, data


@pytest.fixture
def client(monkeypatch):
    db = mongomock.MongoClient().planner
    db.courses.insert_many(data._load("courses.json"))
    db.sections.insert_many(data._load("sections.json"))
    monkeypatch.setattr(data, "_db", lambda: db)
    monkeypatch.delenv("ENGINE_URL", raising=False)
    return create_app({"TESTING": True}).test_client()


def add_first(client):
    response = client.post("/catalog", data={"code": "CSCI-UA 202", "action": "add"})
    return parse_qs(urlsplit(response.location).query)["b"][0]


def test_search_markup(client):
    page = client.get("/").text
    assert page.count("<article ") == 2
    assert page.count('class="section"') == 5
    for name in ("subject", "only", "count", "none", "clear", "all"):
        assert page.count(f'id="{name}"') == 1
    for name in ("data-code", "data-search", "data-subject", "selection.js", "registrar.css"):
        assert name in page
    assert "Operating Systems" in client.get("/?q=operating").text
    assert "Discrete Mathematics" not in client.get("/?q=operating").text
    assert client.get("/static/selection.js").status_code == 200
    assert client.get("/static/registrar.css").status_code == 200


def test_selection(client):
    bid = add_first(client)
    path = f"/basket/{bid}"
    page = client.get(path).text
    assert 'class="basket-row"' in page and 'class="prefs-row"' in page
    assert "Major" in page and "1 course</strong>" in page
    form = {"basket_id": bid, "code": "MATH-UA 120", "action": "add"}
    client.post("/catalog", data=form)
    assert "2 courses</strong>" in client.get(path).text
    duplicate = client.post("/catalog", data=form, follow_redirects=True)
    assert "already in your basket" in duplicate.text
    client.post("/catalog", data=dict(form, action="remove"))
    assert "1 course</strong>" in client.get(path).text
    assert client.post("/catalog", data=dict(form, action="unknown")).status_code == 400
    assert client.post("/catalog", data=dict(form, code="UNKNOWN")).status_code == 400


def test_basket_workflow(client):
    bid = add_first(client)
    url = f"/basket/{bid}/plan"
    form = {"CSCI-UA 202": "optional", "program_id": "cs-ba-cas", "earliest_start": "09:30",
            "max_days": "4", "minimize_gaps": "on"}
    assert client.post(url, data=dict(form, action="save")).location == f"/basket/{bid}"
    saved = data.get_basket(bid)
    assert saved["courses"][0]["priority"] == "optional"
    assert saved["program_id"] == "cs-ba-cas"
    assert saved["preferences"] == {"earliest_start_min": 570, "max_days": 4, "minimize_gaps": True}
    assert client.post(url, data=dict(form, action="catalog")).location == f"/?b={bid}"
    assert client.post(url, data=dict(form, action="generate")).location == f"/results?b={bid}"
    client.post(url, data=dict(form, remove="CSCI-UA 202"))
    assert not data.get_basket(bid)["courses"]


@pytest.mark.parametrize("field,value", [("max_days", "9"), ("CSCI-UA 202", "never"), ("program_id", "unknown")])
def test_invalid_plan_leaves_basket_alone(client, field, value):
    bid = add_first(client)
    before = data.get_basket(bid)
    result = client.post(f"/basket/{bid}/plan", data={field: value, "earliest_start": "12:00"}, follow_redirects=True)
    assert 'role="alert"' in result.text
    assert data.get_basket(bid) == before
