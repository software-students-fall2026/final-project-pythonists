"""Check the seeded programs through the same request shape used by the web app."""

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from app import create_app


@pytest.fixture
def client():
    seeds = Path(__file__).resolve().parents[2] / "db/seed/requirements"
    programs = {}
    for path in seeds.glob("*.json"):
        program = json.loads(path.read_text(encoding="utf-8"))
        programs[program["_id"]] = program

    db = MagicMock()
    db.requirements.find_one.side_effect = lambda query: programs.get(query["_id"])
    db.courses.find.return_value = [{"_id": "IMNY-UT 201", "credits": 4}]
    app = create_app({"TESTING": True})
    app.extensions["mongo_db"] = db
    return app.test_client()


def checklist(client, program, courses):
    response = client.post("/audit", json={"program_id": program, "course_codes": courses})
    assert response.status_code == 200
    assert response.json["program_id"] == program
    return {row["label"]: row for row in response.json["requirements"]}


def test_switching_schedules_refreshes_the_checklist(client):
    first = checklist(client, "cs-ba-cas", ["CSCI-UA 202", "MATH-UA 120"])
    second = checklist(client, "cs-ba-cas", ["MATH-UA 120"])
    assert first["Operating Systems"]["status"] == "met"
    assert second["Operating Systems"]["status"] == "unmet"
    assert second["Discrete Mathematics"]["status"] == "met"


def test_ima_credits_and_overlaps_share_one_response(client):
    rows = checklist(client, "ima-bfa-tisch", ["IMNY-UT 291", "IMNY-UT 201", "IMNY-UT 201"])
    assert rows["C. Media Arts"]["may_double_count"]
    assert rows["F. Project Development and Research"]["may_double_count"]
    assert rows["IMA elective credits (bulletin examples)"]["have"] == 4
    assert rows["IMA major"]["may_double_count"] is False
