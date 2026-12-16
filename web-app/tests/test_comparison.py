from copy import deepcopy
from html import unescape

import pytest

from app import create_app, data
from app.comparison import compare_schedules, duration, summarize


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(data, "BASKETS", {})
    return create_app({"TESTING": True}).test_client()


@pytest.fixture
def schedules():
    return data.get_schedules()["schedules"]


def test_compare_link_and_return_paths(client):
    assert 'compare=1">Compare' in client.get("/results").text
    assert 'compare=0">Compare' in client.get("/results?i=1").text
    page = client.get("/results?i=0&compare=1").text
    assert "3 fewer class days and 4 fewer credits" in page
    assert "10:00" in page and "14:00" in page
    assert "CSCI-UA 202 REC" in page
    assert "Requirements met" not in page
    assert 'name="compare"' not in page
    for i in (0, 1):
        assert f'href="/results?i={i}">Schedule {i + 1}' in page


@pytest.mark.parametrize("other", ["0", "-1", "2", "bad", ""])
def test_invalid_pair_keeps_original_result(client, other):
    assert client.get(f"/results?compare={other}").data == client.get("/results").data


@pytest.mark.parametrize("size", [0, 1])
def test_no_compare_for_fewer_than_two_results(client, schedules, monkeypatch, size):
    monkeypatch.setattr(data, "get_schedules", lambda basket=None: {"schedules": schedules[:size]})
    page = client.get("/results?compare=1")
    assert page.status_code == 200
    assert "Compare" not in page.text


def test_gap_totals_ignore_overnight_and_back_to_back_meetings(schedules):
    schedule = schedules[0]
    schedule["sections"][0]["meetings"] = [
        {"day": "Sat", "start_min": 750, "end_min": 810},
        {"day": "Sat", "start_min": 540, "end_min": 600},
        {"day": "Sat", "start_min": 600, "end_min": 675},
    ]
    before = deepcopy(schedule)
    info = summarize(schedule)
    assert info["days"] == ["Tue", "Thu", "Fri", "Sat"]
    assert info["earliest"] == 540
    assert duration(info["gaps"]) == "1 hr 15 min"
    assert info["credits"] == 8
    assert info["courses"] == ["CSCI-UA 202", "MATH-UA 120"]
    assert schedule == before


def test_no_invented_time_for_online_courses(client, schedules, monkeypatch):
    schedules[1]["sections"][0]["meetings"] = []
    monkeypatch.setattr(data, "get_schedules", lambda basket=None: {"schedules": schedules})
    page = client.get("/results?compare=1").text
    assert "No set time" in page
    assert "exclude sections without a scheduled meeting" in page
    assert "fewer class days" not in page


def test_third_schedule_keeps_first_choice_and_basket(client, schedules, monkeypatch):
    basket = data.create_basket()
    bid = basket["_id"]
    data.add_course(bid, "CSCI-UA 202")
    before = deepcopy(basket)
    third = deepcopy(schedules[0])
    third["sections"][1]["meetings"] = [{"day": "Thu", "start_min": 960, "end_min": 1035}]
    third["sections"][1]["fill_risk"] = "low"
    monkeypatch.setattr(data, "get_schedules", lambda basket=None: {"schedules": [*schedules, third]})
    page = unescape(client.get(f"/results?b={bid}&i=0&compare=2").text)
    assert "1 fewer class day and 45 min more" in page
    assert '<option value="2" selected>Schedule 3' in page
    assert '<option value="0"' not in page
    assert f'name="b" value="{bid}"' in page
    assert f"/results?i=2&b={bid}" in page
    assert f'href="/results?b={bid}&i=0">Results' in page
    assert data.get_basket(bid) == before


def test_exclusive_requirements_follow_schedule_when_reversed(client, monkeypatch):
    calls = []

    def audit(program, codes):
        calls.append((program, codes))
        return {"program_id": program, "requirements": [
            {"label": "Discrete Mathematics", "status": "met", "satisfied_by": ["MATH-UA 120"]},
            {"label": "Operating Systems", "status": "met" if len(codes) == 2 else "unmet",
             "satisfied_by": [code for code in codes if code == "CSCI-UA 202"]},
        ]}

    monkeypatch.setattr(data, "get_audit", audit)
    bid = data.create_basket()["_id"]
    data.set_program(bid, "cs-ba-cas")
    page = client.get(f"/results?b={bid}&i=1&compare=0").text
    assert calls == [
        ("cs-ba-cas", ["MATH-UA 120"]),
        ("cs-ba-cas", ["CSCI-UA 202", "MATH-UA 120"]),
    ]
    assert "Only Schedule 1 meets the Operating Systems requirement" in page
    assert "Discrete Mathematics (only here)" not in page
    assert "Operating Systems (only here)" in page


@pytest.mark.parametrize("program", ["cs-ba-cas", "ima-bfa-tisch"])
def test_stale_or_wrong_program_audit_is_not_counted(client, monkeypatch, program):
    def stale_audit(*args):
        return {"program_id": "cs-ba-cas", "requirements": [
            {"label": "Core", "status": "met", "satisfied_by": ["CSCI-UA 202"]}
        ]}

    monkeypatch.setattr(data, "get_audit", stale_audit)
    bid = data.create_basket()["_id"]
    data.set_program(bid, program)
    page = client.get(f"/results?b={bid}&compare=1").text
    assert "Requirement comparison unavailable" in page
    assert "(only here)" not in page


def test_audit_failure_preserves_other_metrics(monkeypatch, schedules):
    def offline(*args):
        raise TimeoutError

    monkeypatch.setattr(data, "get_audit", offline)
    context = compare_schedules(schedules, 0, 1, "cs-ba-cas")
    assert context["pair"][0]["met"] is None
    assert context["pair"][1]["credits"] == 4


def test_matching_loads_compare_start_times_and_risk(schedules):
    pair = [schedules[1], deepcopy(schedules[1])]
    assert "same courses" in compare_schedules(pair, 0, 1, None)["summary"]
    section = pair[1]["sections"][0]
    section["meetings"][0]["start_min"] -= 60
    assert "1 hr earlier" in compare_schedules(pair, 0, 1, None)["summary"]
    section["fill_risk"] = "high"
    assert "1 more high-risk section" in compare_schedules(pair, 0, 1, None)["summary"]


def test_same_credits_can_come_from_different_courses(schedules):
    pair = [schedules[1], deepcopy(schedules[1])]
    pair[1]["sections"][0]["course_code"] = "CSCI-UA 202"
    assert "courses differ" in compare_schedules(pair, 0, 1, None)["summary"]
