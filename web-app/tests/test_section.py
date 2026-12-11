import pytest
from app import create_app, data
from app.utils import fill_risk, seats_open

LEC = "2027SP-CSCI-UA-202-001"
REC = "2027SP-CSCI-UA-202-002"
MATH = "2027SP-MATH-UA-120-001"

@pytest.fixture
def client():
    return create_app({"TESTING": True}).test_client()

@pytest.mark.parametrize("capacity, enrolled, expected", [
    (100, 75, "low"),      
    (100, 76, "medium"),   
    (100, 90, "medium"),   
    (100, 91, "high"),     
    (100, 120, "high"),    
    (0, 0, "high"),        
])
def test_fill_risk_thresholds(capacity, enrolled, expected):
    assert fill_risk(capacity, enrolled) == expected

def test_seats_open_never_negative():
    assert seats_open(10, 12) == 0
    assert seats_open(30, 12) == 18

def test_get_section():
    assert data.get_section(REC)["component"] == "REC"
    assert data.get_section("missing") is None

def test_get_backups_default_when_absent():
    assert data.get_backups(LEC, [LEC]) == {"section_id": LEC, "alternatives": []}

def test_unknown_section_404(client):
    assert client.get("/section/missing").status_code == 404

def test_section_shows_details_and_alternatives(client):
    res = client.get(f"/section/{REC}?schedule={LEC},{REC},{MATH}")
    assert res.status_code == 200
    assert b"CSCI-UA 202 REC 002" in res.data
    assert "2 / 30 seats open · high risk".encode() in res.data
    assert b"CSCI-UA 202 REC 003" in res.data
    assert b"Thu 16:00" in res.data

def test_section_without_alternatives(client):
    res = client.get(f"/section/{LEC}?schedule={LEC},{REC}")
    assert b"No alternative sections" in res.data

def test_unknown_alternative_ids_are_skipped(client, monkeypatch):
    monkeypatch.setattr(
        data, "get_backups", lambda sid, ids: {"section_id": sid, "alternatives": ["missing"]}
    )
    res = client.get(f"/section/{REC}")
    assert b"No alternative sections" in res.data

def test_online_section_shows_tba(client, monkeypatch):
    online = dict(data.get_section(REC), meetings=[])
    monkeypatch.setattr(data, "get_section", lambda sid: online if sid == REC else None)
    res = client.get(f"/section/{REC}")
    assert b"Online or TBA" in res.data

def test_backups_receive_schedule_ids(client, monkeypatch):
    calls = []
    def fake_backups(section_id, schedule_ids):
        calls.append((section_id, schedule_ids))
        return {"section_id": section_id, "alternatives": []}
    monkeypatch.setattr(data, "get_backups", fake_backups)
    client.get(f"/section/{REC}?schedule={LEC},{REC},,{MATH}")
    assert calls == [(REC, [LEC, REC, MATH])]

def test_back_link_keeps_basket_and_index(client):
    res = client.get(f"/section/{REC}?b=abc12345&i=1")
    assert b"b=abc12345" in res.data
    assert b"i=1" in res.data

def test_results_badges_link_to_sections(client):
    res = client.get("/results")
    assert f"/section/{REC}".encode() in res.data
    assert b"schedule=" in res.data