import json
import os
import secrets
import requests
import re
from pymongo import MongoClient
_client = None

FIXTURE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "fixtures")
MAX_COURSES = 15
PRIORITIES = ("must", "optional")
ENGINE_TIMEOUT = 5
CREDIT_RANGE = {"min": 0, "max": 24}
BASKETS = {}

def _db():
    """Return a MongoClient connected to the configured database, or None if no URI is set"""
    global _client
    uri = os.environ.get("MONGO_URI")
    if not uri:
        return None
    if _client is None:
        _client = MongoClient(uri, serverSelectionTimeoutMS=5000)
    return _client[os.environ.get("MONGO_DB", "albert_planner")]

def _load(name):
    with open(os.path.join(FIXTURE_DIR, name), encoding="utf-8") as f:
        return json.load(f)

def search_sections(query):
    q = (query or "").strip().upper()
    if not q:
        return []
    db = _db()
    if db is not None:
        return list(db.sections.find({"course_code": {"$regex": re.escape(q)}}).sort("_id", 1).limit(100))
    return [s for s in _load("sections.json") if q in s["course_code"]]

def known_course_codes():
    db = _db()
    if db is not None:
        return set(db.sections.distinct("course_code"))
    return {s["course_code"] for s in _load("sections.json")}

def list_programs():
    return _load("programs.json")

def get_section(section_id):
    db = _db()
    if db is not None:
        return db.sections.find_one({"_id": section_id})
    return next((s for s in _load("sections.json") if s["_id"] == section_id), None)

def _sample_schedules():
    return dict(_load("schedules.json"), sample=True)

def _schedule_error(message):
    return {"count": 0, "schedules": [], "error": message}

def get_schedules(basket=None):
    engine_url = os.environ.get("ENGINE_URL")
    if not engine_url or not basket or not basket["courses"]:
        return _sample_schedules()
    payload = {
        "term": basket["term"],
        "courses": basket["courses"],
        "credits": CREDIT_RANGE,
        "preferences": basket["preferences"],
        "limit": 50,
    }
    try:
        res = requests.post(f"{engine_url}/schedules", json=payload, timeout=ENGINE_TIMEOUT)
    except requests.RequestException:
        return _schedule_error("The schedule service is not responding. Try again soon.")
    if res.status_code in (400, 503):
        return _schedule_error(res.json()["error"])
    if res.status_code != 200:
        return _schedule_error("An error occurred while generating schedules.")
    return res.json()

def get_audit(program_id, course_codes):
    engine_url = os.environ.get("ENGINE_URL")
    if not engine_url:
        return _load("audit.json")
    try:
        res = requests.post(
            f"{engine_url}/audit",
            json={"program_id": program_id, "course_codes": course_codes},
            timeout=ENGINE_TIMEOUT,
        )
    except requests.RequestException:
        return None
    if res.status_code != 200:
        return None
    return res.json()

def get_backups(section_id, schedule_ids):
    engine_url = os.environ.get("ENGINE_URL")
    if not engine_url:
        return _load("backups.json").get(
            section_id, {"section_id": section_id, "alternatives": []}
        )
    failed = {"section_id": section_id, "alternatives": [], "error": True}
    try:
        res = requests.get(
            f"{engine_url}/backups",
            params={"section_id": section_id, "schedule": ",".join(schedule_ids)},
            timeout=ENGINE_TIMEOUT,
        )
    except requests.RequestException:
        return failed
    if res.status_code != 200:
        return failed
    return res.json()

def default_preferences():
    return {"earliest_start_min": None, "max_days": None, "minimize_gaps": False}

def create_basket(term="2027SP"):
    basket_id = secrets.token_hex(4)
    while get_basket(basket_id) is not None:
        basket_id = secrets.token_hex(4)
    basket = {
        "_id": basket_id,
        "term": term,
        "program_id": None,
        "courses": [],
        "preferences": default_preferences(),
    }
    _save(basket)
    return basket

def get_basket(basket_id):
    db = _db()
    if db is not None:
        return db.baskets.find_one({"_id": basket_id})
    return BASKETS.get(basket_id)

def _save(basket):
    db = _db()
    if db is not None:
        db.baskets.replace_one({"_id": basket["_id"]}, basket, upsert=True)
    else:
        BASKETS[basket["_id"]] = basket

def _require(basket_id):
    basket = get_basket(basket_id)
    if basket is None:
        raise KeyError(basket_id)
    return basket

def add_course(basket_id, code):
    basket = _require(basket_id)
    code = (code or "").strip().upper()
    if code not in known_course_codes():
        raise ValueError(f"Unknown course: {code}")
    if any(c["code"] == code for c in basket["courses"]):
        raise ValueError(f"{code} is already in your basket")
    if len(basket["courses"]) >= MAX_COURSES:
        raise ValueError(f"Basket is full ({MAX_COURSES} courses max)")
    basket["courses"].append({"code": code, "priority": "must"})
    _save(basket)

def remove_course(basket_id, code):
    basket = _require(basket_id)
    basket["courses"] = [c for c in basket["courses"] if c["code"] != code]
    _save(basket)

def set_priority(basket_id, code, priority):
    if priority not in PRIORITIES:
        raise ValueError(f"Invalid priority: {priority}")
    basket = _require(basket_id)
    for course in basket["courses"]:
        if course["code"] == code:
            course["priority"] = priority
            _save(basket)
            return
    raise ValueError(f"{code} is not in your basket")

def set_program(basket_id, program_id):
    basket = _require(basket_id)
    if not program_id:
        basket["program_id"] = None
        _save(basket)
        return
    if program_id not in {p["_id"] for p in list_programs()}:
        raise ValueError(f"Unknown program: {program_id}")
    basket["program_id"] = program_id
    _save(basket)

def set_preferences(basket_id, earliest_start_min, max_days, minimize_gaps):
    basket = _require(basket_id)
    if earliest_start_min is not None and not 0 <= earliest_start_min <= 1439:
        raise ValueError("Earliest start must be between 00:00 and 23:59")
    if max_days is not None and not 1 <= max_days <= 7:
        raise ValueError("Max days must be between 1 and 7")
    basket["preferences"] = {
        "earliest_start_min": earliest_start_min,
        "max_days": max_days,
        "minimize_gaps": bool(minimize_gaps),
    }
    _save(basket)