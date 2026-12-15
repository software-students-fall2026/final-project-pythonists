"""Requirement checklist HTTP API."""

from flask import Blueprint, abort, current_app, request
from pymongo.errors import PyMongoError

from .evaluator import evaluate
from .rules import COURSE_CODE, PROGRAM_ID, validate_program


audit = Blueprint("audit", __name__)


@audit.post("/audit")
def checklist():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        abort(400, description="Send a JSON object with program_id and course_codes.")

    program_id = body.get("program_id")
    codes = body.get("course_codes")
    if not isinstance(program_id, str) or not PROGRAM_ID.fullmatch(program_id):
        abort(400, description="Invalid program_id.")
    if not isinstance(codes, list) or not all(
        isinstance(code, str) and COURSE_CODE.fullmatch(code) for code in codes
    ):
        abort(400, description="course_codes must be a list of course codes.")

    db = current_app.extensions["mongo_db"]
    selected = sorted(set(codes))
    try:
        program = db.requirements.find_one({"_id": program_id})
        if program is None:
            abort(404, description="Program not found.")
        validate_program(program)
        courses = db.courses.find({"_id": {"$in": selected}}, {"credits": 1})
        credits = {course["_id"]: course["credits"] for course in courses}
        rows = evaluate(program["rules"], selected, credits)
    except (PyMongoError, KeyError, TypeError, ValueError):
        current_app.logger.exception("Failed to evaluate program requirements")
        abort(500, description="Unable to evaluate requirements.")

    return {"program_id": program_id, "requirements": rows}
