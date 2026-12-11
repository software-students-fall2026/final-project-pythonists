import pytest
from app import create_app, data

@pytest.fixture(autouse=True)
def clear_baskets():
    data.BASKETS.clear()
    yield
    data.BASKETS.clear()

@pytest.fixture
def client():
    return create_app({"TESTING": True}).test_client()

def basket_with_program(program_id="cs-ba-cas"):
    basket = data.create_basket()
    if program_id:
        data.set_program(basket["_id"], program_id)
    return basket["_id"]

def test_get_audit_returns_fixture():
    assert data.get_audit("cs-ba-cas", ["CSCI-UA 202"])["program_id"] == "cs-ba-cas"

def test_no_panel_without_basket(client):
    res = client.get("/results")
    assert b"Requirements" not in res.data

def test_no_panel_without_program(client):
    bid = basket_with_program(program_id=None)
    res = client.get(f"/results?b={bid}")
    assert b"Requirements" not in res.data
    assert b"Back to basket" in res.data

def test_unknown_basket_ignored(client):
    res = client.get("/results?b=missing1")
    assert b"Requirements" not in res.data
    assert b"Back to basket" not in res.data

def test_panel_shows_every_status(client):
    bid = basket_with_program()
    res = client.get(f"/results?b={bid}")
    assert b"Requirements" in res.data
    for status in (b"status-met", b"status-partial", b"status-unmet"):
        assert status in res.data
    assert b"4 / 8" in res.data

def test_double_count_note_only_when_flagged(client):
    bid = basket_with_program()
    res = client.get(f"/results?b={bid}")
    assert res.data.count(b"May double count") == 2

def test_audit_receives_deduplicated_codes(client, monkeypatch):
    calls = []
    def fake_audit(program_id, codes):
        calls.append((program_id, codes))
        return {"program_id": program_id, "requirements": []}
    monkeypatch.setattr(data, "get_audit", fake_audit)
    bid = basket_with_program()
    client.get(f"/results?b={bid}")
    client.get(f"/results?b={bid}&i=1")
    assert calls == [
        ("cs-ba-cas", ["CSCI-UA 202", "MATH-UA 120"]),
        ("cs-ba-cas", ["MATH-UA 120"]),
    ]

def test_badges_show_seats_and_risk(client):
    res = client.get("/results")
    assert "CSCI-UA 202 REC (2 open) high risk".encode() in res.data
    assert "MATH-UA 120 LEC (40 open) low risk".encode() in res.data