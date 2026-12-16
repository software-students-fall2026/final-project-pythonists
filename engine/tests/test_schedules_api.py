from unittest.mock import MagicMock

import pytest
from pymongo.errors import ConnectionFailure

from app import create_app
from scheduler import routes

LEC, REC1, REC2 = "2027SP-CSCI-UA-202-001", "2027SP-CSCI-UA-202-002", "2027SP-CSCI-UA-202-003"
MATH1, MATH2 = "2027SP-MATH-UA-120-001", "2027SP-MATH-UA-120-002"


def section(section_id, code, component, day, start, enrolled, linked=()):
    return {
        "_id": section_id, "term": "2027SP", "course_code": code, "component": component,
        "linked_component_ids": list(linked),
        "meetings": [{"day": day, "start_min": start, "end_min": start + 75}],
        "capacity": 100, "enrolled": enrolled,
    }


SECTIONS = [
    section(LEC, "CSCI-UA 202", "LEC", "Mon", 660, 80, [REC1, REC2]),
    section(REC1, "CSCI-UA 202", "REC", "Fri", 600, 95),
    section(REC2, "CSCI-UA 202", "REC", "Thu", 960, 10),
    section(MATH1, "MATH-UA 120", "LEC", "Tue", 840, 50),
    section(MATH2, "MATH-UA 120", "LEC", "Mon", 1000, 50),
]


def fake_find(query):
    """Apply the simple equality and $in filters the routes use."""
    def matches(doc):
        return all(
            doc[field] in want["$in"] if isinstance(want, dict) else doc[field] == want
            for field, want in query.items()
        )
    return [s for s in SECTIONS if matches(s)]


@pytest.fixture
def api():
    app = create_app({"TESTING": True})
    db = MagicMock()
    app.extensions["mongo_db"] = db
    credits = [{"_id": "CSCI-UA 202", "credits": 4}, {"_id": "MATH-UA 120", "credits": 4}]
    db.courses.find.side_effect = lambda query, fields: [
        c for c in credits if c["_id"] in query["_id"]["$in"]
    ]
    db.sections.find.side_effect = fake_find
    db.sections.find_one.side_effect = lambda query: next(iter(fake_find(query)), None)
    return app.test_client(), db


def payload(**changes):
    body = {
        "term": "2027SP",
        "courses": [
            {"code": "CSCI-UA 202", "priority": "must"},
            {"code": "MATH-UA 120", "priority": "optional"},
        ],
        "credits": {"min": 0, "max": 24},
        "preferences": {"earliest_start_min": None, "max_days": None, "minimize_gaps": False},
        "limit": 50,
    }
    return {**body, **changes}


def section_ids(schedule):
    return [s["section_id"] for s in schedule["sections"]]


def test_returns_ranked_schedules(api):
    client, db = api
    response = client.post("/schedules", json=payload())
    assert response.status_code == 200
    schedules = response.json["schedules"]
    assert response.json["count"] == len(schedules) == 6
    assert [s["rank"] for s in schedules] == [1, 2, 3, 4, 5, 6]
    scores = [s["score"] for s in schedules]
    assert scores == sorted(scores, reverse=True)
    assert all(0 <= score <= 1 for score in scores)
    assert schedules[0]["credits"] == 8
    assert schedules[0]["sections"][1] == {
        "section_id": REC2, "course_code": "CSCI-UA 202", "component": "REC",
        "meetings": [{"day": "Thu", "start_min": 960, "end_min": 1035}],
        "seats_open": 90, "fill_risk": "low",
    }
    db.sections.find.assert_called_once_with(
        {"term": "2027SP", "course_code": {"$in": ["CSCI-UA 202", "MATH-UA 120"]}}
    )


def test_limit_keeps_the_best_schedules(api):
    client, _ = api
    every = client.post("/schedules", json=payload()).json["schedules"]
    best = client.post("/schedules", json=payload(limit=2)).json
    assert best == {"count": 2, "schedules": every[:2]}


def test_minimize_gaps_prefers_compact_days(api):
    client, _ = api
    body = payload(preferences={"minimize_gaps": True})
    top = client.post("/schedules", json=body).json["schedules"][0]
    assert section_ids(top) == [LEC, REC2, MATH1]


def test_hard_filters_apply(api):
    client, _ = api
    body = payload(preferences={"earliest_start_min": 650, "max_days": 2})
    schedules = client.post("/schedules", json=body).json["schedules"]
    assert [section_ids(s) for s in schedules] == [[LEC, REC2, MATH2], [LEC, REC2]]


def test_no_sections_in_term(api):
    client, _ = api
    response = client.post("/schedules", json=payload(term="2027FA"))
    assert response.status_code == 200
    assert response.json == {"count": 0, "schedules": []}


def test_unknown_course(api):
    client, db = api
    body = payload(courses=[{"code": "FAKE-UA 1", "priority": "must"}])
    response = client.post("/schedules", json=body)
    assert response.status_code == 400
    assert "FAKE-UA 1" in response.json["error"]


MUST = {"code": "CSCI-UA 202", "priority": "must"}


@pytest.mark.parametrize("body", [
    [], {}, payload(term="spring"), payload(term={"$ne": None}),
    payload(courses=[]), payload(courses="CSCI-UA 202"), payload(courses=["CSCI-UA 202"]),
    payload(courses=[MUST] * 2), payload(courses=[{"code": "csci 202", "priority": "must"}]),
    payload(courses=[{"code": "CSCI-UA 202", "priority": "maybe"}]),
    payload(courses=[{"code": f"CSCI-UA {n}", "priority": "must"} for n in range(16)]),
    payload(credits=None), payload(credits={"min": 8, "max": 4}),
    payload(credits={"min": "0", "max": 24}),
    payload(preferences=[]), payload(preferences={"earliest_start_min": 1440}),
    payload(preferences={"max_days": 0}), payload(preferences={"max_days": True}),
    payload(preferences={"minimize_gaps": "yes"}),
    payload(limit=0), payload(limit=51), payload(limit=None),
])
def test_bad_requests_fail_before_database_lookup(api, body):
    client, db = api
    response = client.post("/schedules", json=body)
    assert response.status_code == 400
    assert response.json["error"]
    db.courses.find.assert_not_called()


@pytest.mark.parametrize("method, url", [
    ("post", "/schedules"), ("get", f"/backups?section_id={LEC}"),
])
def test_database_errors_do_not_expose_connection_details(api, method, url):
    client, db = api
    db.courses.find.side_effect = ConnectionFailure("private server")
    db.sections.find_one.side_effect = ConnectionFailure("private server")
    response = client.open(url, method=method.upper(), json=payload())
    assert response.status_code == 500
    assert "private server" not in response.json["error"]


def test_timeout_with_nothing_found_is_an_error(api, monkeypatch):
    client, _ = api
    monkeypatch.setattr(routes, "SEARCH_SECONDS", -1)
    assert client.post("/schedules", json=payload()).status_code == 503


def test_timeout_ranks_what_was_found(api, monkeypatch):
    client, _ = api

    def slow_search(*args, **kwargs):
        yield [SECTIONS[3]]
        raise routes.SearchTimeout

    monkeypatch.setattr(routes, "iter_schedules", slow_search)
    response = client.post("/schedules", json=payload())
    assert response.status_code == 200
    assert section_ids(response.json["schedules"][0]) == [MATH1]


def get_backups(client, section_id, *schedule):
    return client.get("/backups", query_string={
        "section_id": section_id, "schedule": ",".join(schedule),
    })


def test_backups_for_a_recitation(api):
    client, _ = api
    response = get_backups(client, REC1, LEC, REC1, MATH1)
    assert response.status_code == 200
    assert response.json == {"section_id": REC1, "alternatives": [REC2]}


def test_backups_for_a_lecture(api):
    client, _ = api
    assert get_backups(client, MATH1, MATH1).json["alternatives"] == [MATH2]
    assert get_backups(client, LEC, LEC, REC1).json["alternatives"] == []


def test_backups_bad_requests(api):
    client, _ = api
    assert client.get("/backups").status_code == 400
    assert get_backups(client, "missing").status_code == 404
    assert get_backups(client, LEC, LEC, "missing").status_code == 400
