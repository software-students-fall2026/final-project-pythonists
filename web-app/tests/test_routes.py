import pytest

from app import create_app
from app import data
from app.utils import fmt_time, block_style


@pytest.fixture
def client():
    app = create_app({"TESTING": True})
    return app.test_client()


def test_index_loads(client):
    res = client.get("/")
    assert res.status_code == 200
    assert b"Search" in res.data


def test_search_finds_course(client):
    res = client.get("/?q=csci-ua 202")
    assert b"CSCI-UA 202" in res.data
    assert b"MATH-UA 120" not in res.data


def test_search_no_match(client):
    res = client.get("/?q=ZZZZ")
    assert b"No sections match" in res.data


def test_search_empty_query_returns_nothing():
    assert data.search_sections("   ") == []


def test_results_first_schedule(client):
    res = client.get("/results")
    assert res.status_code == 200
    assert b"Schedule 1 of 2" in res.data
    assert b"risk-high" in res.data


def test_results_index_clamped(client):
    res = client.get("/results?i=99")
    assert b"Schedule 2 of 2" in res.data


def test_results_no_schedules(client, monkeypatch):
    monkeypatch.setattr(data, "get_schedules", lambda basket=None: {"count": 0, "schedules": []})
    res = client.get("/results")
    assert b"No valid schedules" in res.data


def test_fmt_time():
    assert fmt_time(660) == "11:00"
    assert fmt_time(735) == "12:15"


def test_block_style():
    assert block_style(480, 564) == "top:0.00%;height:10.00%;"