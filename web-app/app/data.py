import json
import os

FIXTURE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "fixtures")

def _load(name):
    with open(os.path.join(FIXTURE_DIR, name), encoding="utf-8") as f:
        return json.load(f)

def search_sections(query):
    q = (query or "").strip().upper()
    if not q:
        return []
    return [s for s in _load("sections.json") if q in s["course_code"]]

def get_schedules():
    return _load("schedules.json")