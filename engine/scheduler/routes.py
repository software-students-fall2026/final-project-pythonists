import heapq
import re

from flask import Blueprint, abort, current_app, request
from pymongo.errors import PyMongoError

from audit.rules import COURSE_CODE

from .backups import find_backups
from .generator import generate
from .ranking import score
from .seats import fill_risk, seats_open

PRIORITIES = ("must", "optional")
MAX_COURSES = 15
MAX_LIMIT = 50
MAX_CANDIDATES = 50

TERM = re.compile(r"[0-9]{4}(?:SP|SU|FA|JA)")

scheduler = Blueprint("scheduler", __name__)

@scheduler.post("/schedules")
def schedules():
    """Return the best schedules for a basket of courses, highest score first"""
    term, courses, credit_range, preferences, limit = parse_request(
        request.get_json(silent=True)
    )
    codes = [course["code"] for course in courses]
    db = current_app.extensions["mongo_db"]

    try:
        list_courses = db.courses.find({"_id": {"$in": codes}}, {"credits": 1})
        credits = {course["_id"]: course["credits"] for course in list_courses}
        unknown = [code for code in codes if code not in credits]
        if unknown:
            abort(400, f"Unknown course codes: {', '.join(unknown)}")

        sections = list(db.sections.find({"term": term, "course_code": {"$in": codes}}))
        ranked = best_schedules(courses, sections, credits, credit_range, preferences, limit)
        results = [
            schedule_json(rank, value, schedule, credits)
            for rank, (value, schedule) in enumerate(ranked, start=1)
        ]
    except (PyMongoError, KeyError, TypeError, ValueError):
        current_app.logger.exception("Failed to generate schedules")
        abort(500, description="Unable to generate schedules.")

    return {"count": len(results), "schedules": results}


@scheduler.get("/backups")
def backups():
    """Return open sections that can be swapped for a target section."""
    target_id = request.args.get("section_id")
    if not target_id:
        abort(400, "Missing required query parameter: target")
    schedule_ids = {s for s in request.args.get("schedule", "").split(",") if s}

    db = current_app.extensions["mongo_db"]
    try:
        target = db.sections.find_one({"_id": target_id})
        if target is None:
            abort(404, f"Section not found: {target_id}")
        schedule = list(db.sections.find({"_id": {"$in": sorted(schedule_ids)}}))
        if len(schedule) != len(schedule_ids):
            abort(400, f"Schedule contains unknown section")
        rest = [s for s in schedule if s["_id"] != target_id]
        course_sections = list(db.sections.find({"term": target["term"], "course_code": target["course_code"]}))
        alternatives = [s["_id"] for s in find_backups(target, rest, course_sections)]
    except PyMongoError as e:
        current_app.logger.error(f"Failed to find backup sections")
        abort(500, "Unable to find backup sections")

    return {"section_id" : target_id, "alternatives": alternatives}

def best_schedules(courses, sections, credits, credit_range, preferences, limit):
    """Return the top (score, schedule) pairs out of the first MAX_CANDIDATES found."""
    found = generate(
        courses, sections, credits, credit_range, preferences, MAX_CANDIDATES
    )
    scored = [(score(schedule, courses, preferences), schedule) for schedule in found]
    return heapq.nlargest(limit, scored, key=lambda pair: pair[0])


def schedule_json(rank, value, schedule, credits):
    """Return a JSON representation of a schedule with rank and score"""
    return {
        "rank": rank,
        "score": round(value, 2),
        "credits": sum(credits[code] for code in {s["course_code"] for s in schedule}),
        "sections": [

            {
                "section_id": s["_id"],
                "course_code": s["course_code"],
                "component": s["component"],
                "meetings": s["meetings"],
                "seats_open": seats_open(s),
                "fill_risk": fill_risk(s),
            }
            for s in schedule
        ],
    }


def parse_request(data):
    """Return the term, courses, credit_range, preferences, and limit from the request data"""

    if not isinstance(data, dict):
        abort(400, description="Send a JSON object with term, courses and credits.")

    term = data.get("term")
    if not isinstance(term, str) or not TERM.fullmatch(term):
        abort(400, description="Missing or invalid term")

    courses = data.get("courses")
    if not isinstance(courses, list) or not 1 <= len(courses) <= MAX_COURSES:
        abort(400, description=f"Missing or invalid courses (max {MAX_COURSES})")
    for course in courses:
        if not isinstance(course, dict):
            abort(400, description="Each course must be an object with code and priority")
        code = course.get("code")
        if not isinstance(code, str) or not COURSE_CODE.fullmatch(code):
            abort(400, description=f"Invalid course code: {code}")
        priority = course.get("priority")
        if priority not in PRIORITIES:
            abort(400, description=f"Invalid course priority: {priority}")
    if len({c["code"] for c in courses}) != len(courses):
        abort(400, description="Duplicate course codes")

    credit_range = data.get("credits")
    if not isinstance(credit_range, dict):
        abort(400, description="Missing or invalid credits")
    low = credit_range.get("min")
    high = credit_range.get("max")
    if not is_int(low, 0) or not is_int(high, 0) or low < 0 or high < low:
        abort(400, description="Credit range must be a dict with min and max, both 0 or more, and min <= max")

    preferences = data.get("preferences", {})
    if not isinstance(preferences, dict):
        abort(400, description="Invalid preferences, must be an object")
    earliest = preferences.get("earliest_start_min")
    if earliest is not None and not is_int(earliest, 0, 1439):
        abort(400, description="earliest_start_min must be from 0 to 1439.")
    max_days = preferences.get("max_days")
    if max_days is not None and not is_int(max_days, 1, 7):
        abort(400, description="max_days must be from 1 to 7.")
    if not isinstance(preferences.get("minimize_gaps", False), bool):
        abort(400, description="minimize_gaps must be true or false.")

    limit = data.get("limit", MAX_LIMIT)
    if not is_int(limit, 1, MAX_LIMIT):
        abort(400, description=f"limit must be from 1 to {MAX_LIMIT}.")

    return term, courses, credit_range, preferences, limit

def is_int(value, low, high=None):
    """Return True for an int in range"""
    return type(value) is int and value >= low and (high is None or value <= high)