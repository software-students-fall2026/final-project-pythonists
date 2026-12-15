from unittest.mock import MagicMock

import pytest
from pymongo.errors import ConnectionFailure

from app import create_app


@pytest.fixture
def api():
    app = create_app({"TESTING": True})
    db = MagicMock()
    app.extensions["mongo_db"] = db
    db.requirements.find_one.return_value = {
        "_id": "cs-ba-cas", "name": "Computer Science BA (CAS)",
        "rules": {"type": "credits_from", "label": "Math", "credits": 8,
                  "children": [{"type": "pattern", "pattern": "MATH-UA ***"}]},
    }
    return app.test_client(), db


def test_audit_reads_only_requested_courses_and_returns_checklist(api):
    client, db = api
    db.courses.find.return_value = [{"_id": "MATH-UA 120", "credits": 4}]
    response = client.post("/audit", json={
        "program_id": "cs-ba-cas", "course_codes": ["MATH-UA 120", "MATH-UA 120"],
    })
    assert response.status_code == 200
    assert response.json == {
        "program_id": "cs-ba-cas",
        "requirements": [
            {"label": "Math", "needed": 8, "have": 4, "status": "partial",
             "satisfied_by": ["MATH-UA 120"], "may_double_count": False},
        ],
    }
    db.requirements.find_one.assert_called_once_with({"_id": "cs-ba-cas"})
    db.courses.find.assert_called_once_with({"_id": {"$in": ["MATH-UA 120"]}}, {"credits": 1})


def test_empty_schedule_and_missing_program(api):
    client, db = api
    payload = {"program_id": "cs-ba-cas", "course_codes": []}
    response = client.post("/audit", json=payload)
    assert response.status_code == 200
    assert response.json["requirements"][0]["status"] == "unmet"
    db.requirements.find_one.return_value = None
    response = client.post("/audit", json=payload)
    assert response.status_code == 404
    assert response.json["error"]


@pytest.mark.parametrize("payload", [
    [], {}, {"program_id": {"$ne": None}, "course_codes": []},
    {"program_id": "CS BA", "course_codes": []},
    {"program_id": "cs-ba-cas"}, {"program_id": "cs-ba-cas", "course_codes": "CSCI-UA 202"},
    {"program_id": "cs-ba-cas", "course_codes": [None]},
    {"program_id": "cs-ba-cas", "course_codes": ["csci-ua202"]},
])
def test_bad_requests_fail_before_database_lookup(api, payload):
    client, db = api
    response = client.post("/audit", json=payload)
    assert response.status_code == 400
    assert response.json["error"]
    db.requirements.find_one.assert_not_called()


def test_malformed_json(api):
    client, _ = api
    response = client.post("/audit", data="{", content_type="application/json")
    assert response.status_code == 400
    assert response.json["error"]


def test_database_errors_do_not_expose_connection_details(api):
    client, db = api
    db.requirements.find_one.side_effect = ConnectionFailure("private server")
    response = client.post("/audit", json={"program_id": "cs-ba-cas", "course_codes": []})
    assert response.status_code == 500
    assert "private server" not in response.json["error"]
