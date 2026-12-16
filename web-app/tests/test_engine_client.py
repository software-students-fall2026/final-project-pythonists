import requests
from app import create_app, data

class FakeResponse:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self._payload = payload
    def json(self):
        return self._payload

BASKET = {
    "term": "2027SP",
    "courses": [{"code": "CSCI-UA 202", "priority": "must"}],
    "preferences": {"earliest_start_min": None, "max_days": None, "minimize_gaps": False},
}

def test_audit_uses_fixture_without_engine(monkeypatch):
    monkeypatch.delenv("ENGINE_URL", raising=False)
    assert data.get_audit("cs-ba-cas", [])["program_id"] == "cs-ba-cas"

def test_audit_calls_engine(monkeypatch):
    calls = []
    def fake_post(url, json, timeout):
        calls.append((url, json, timeout))
        return FakeResponse(200, {"program_id": "cs-ba-cas", "requirements": []})
    monkeypatch.setenv("ENGINE_URL", "http://engine:5001")
    monkeypatch.setattr(requests, "post", fake_post)
    result = data.get_audit("cs-ba-cas", ["CSCI-UA 202"])
    assert result == {"program_id": "cs-ba-cas", "requirements": []}
    assert calls == [(
        "http://engine:5001/audit",
        {"program_id": "cs-ba-cas", "course_codes": ["CSCI-UA 202"]},
        data.ENGINE_TIMEOUT,
    )]

def test_audit_returns_none_on_error_status(monkeypatch):
    monkeypatch.setenv("ENGINE_URL", "http://engine:5001")
    monkeypatch.setattr(requests, "post", lambda url, json, timeout: FakeResponse(404))
    assert data.get_audit("missing", []) is None

def test_audit_returns_none_when_engine_unreachable(monkeypatch):
    def fail(url, json, timeout):
        raise requests.ConnectionError("down")
    monkeypatch.setenv("ENGINE_URL", "http://engine:5001")
    monkeypatch.setattr(requests, "post", fail)
    assert data.get_audit("cs-ba-cas", []) is None

def test_schedules_sample_without_engine(monkeypatch):
    monkeypatch.delenv("ENGINE_URL", raising=False)
    assert data.get_schedules(BASKET)["sample"] is True

def test_schedules_sample_without_basket_or_courses(monkeypatch):
    monkeypatch.setenv("ENGINE_URL", "http://engine:5001")
    assert data.get_schedules(None)["sample"] is True
    assert data.get_schedules(dict(BASKET, courses=[]))["sample"] is True

def test_schedules_call_engine(monkeypatch):
    calls = []
    def fake_post(url, json, timeout):
        calls.append((url, json))
        return FakeResponse(200, {"count": 0, "schedules": []})
    monkeypatch.setenv("ENGINE_URL", "http://engine:5001")
    monkeypatch.setattr(requests, "post", fake_post)
    assert data.get_schedules(BASKET) == {"count": 0, "schedules": []}
    assert calls == [("http://engine:5001/schedules", {
        "term": "2027SP",
        "courses": BASKET["courses"],
        "credits": data.CREDIT_RANGE,
        "preferences": BASKET["preferences"],
        "limit": 50,
    })]

def test_schedules_show_engine_error(monkeypatch):
    monkeypatch.setenv("ENGINE_URL", "http://engine:5001")
    monkeypatch.setattr(requests, "post", lambda url, json, timeout: FakeResponse(400, {"error": "Unknown course"}))
    assert data.get_schedules(BASKET)["error"] == "Unknown course"

def test_schedules_error_when_engine_unreachable(monkeypatch):
    def fail(url, json, timeout):
        raise requests.Timeout("slow")
    monkeypatch.setenv("ENGINE_URL", "http://engine:5001")
    monkeypatch.setattr(requests, "post", fail)
    assert "not responding" in data.get_schedules(BASKET)["error"]

def test_results_page_shows_sample_note_only_for_sample(monkeypatch):
    client = create_app({"TESTING": True}).test_client()
    monkeypatch.delenv("ENGINE_URL", raising=False)
    assert b"Sample data" in client.get("/results").data
    real = {"count": 0, "schedules": []}
    monkeypatch.setattr(data, "get_schedules", lambda basket=None: real)
    assert b"Sample data" not in client.get("/results").data