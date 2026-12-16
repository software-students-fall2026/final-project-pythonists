import json
import os
import time
from pathlib import Path

from pymongo import MongoClient, ReplaceOne
from pymongo.errors import PyMongoError

from normalize import normalize_course, normalize_section
from validate import validate_courses, validate_requirements, validate_sections

DEFAULT_SEED_DIR = Path(__file__).resolve().parent.parent / "db" / "seed"
REFRESH_SECONDS = 3600
RETRY_SECONDS = 30

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def load(seed_dir):
    """Return cleaned documents for each collection."""
    return {
        "courses": [normalize_course(c) for c in read_json(seed_dir / "courses.json")],
        "sections": [normalize_section(s) for s in read_json(seed_dir / "sections.json")],
        "requirements": [
            read_json(path) for path in sorted((seed_dir / "requirements").glob("*.json"))
        ],
    }

def check(data):
    """Raise ValueError listing every problem found."""
    course_codes = {c["_id"] for c in data["courses"]}
    section_ids = {s["_id"] for s in data["sections"]}
    errors = (
        validate_courses(data["courses"])
        + validate_sections(data["sections"], course_codes, section_ids)
        + validate_requirements(data["requirements"])
    )
    if errors:
        raise ValueError("Nothing was written:\n  - " + "\n  - ".join(errors))

def save(db, data):
    for name, docs in data.items():
        if docs:
            db[name].bulk_write([ReplaceOne({"_id": d["_id"]}, d, upsert=True) for d in docs])
        print(f"{name}: {len(docs)} documents saved", flush=True)

def run_once(db, seed_dir):
    data = load(seed_dir)
    check(data)
    save(db, data)

def main(max_loops=None):
    client = MongoClient(
        os.environ.get("MONGO_URI", "mongodb://mongo:27017"), serverSelectionTimeoutMS=5000
    )
    db = client[os.environ.get("MONGO_DB", "albert_planner")]
    seed_dir = Path(os.environ.get("SEED_DIR", DEFAULT_SEED_DIR))
    loops = 0
    while max_loops is None or loops < max_loops:
        try:
            run_once(db, seed_dir)
            delay = REFRESH_SECONDS
        except (PyMongoError, OSError, ValueError) as error:
            print(f"ingest failed: {error}", flush=True)
            delay = RETRY_SECONDS
        time.sleep(delay)
        loops += 1

if __name__ == "__main__":
    main()