import requests
from app import data

class FakeResponse:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self._payload = payload
    def json(self):
        return self._payload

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