import json
import os
import sys
from pathlib import Path

DAYS = {"Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"}
COMPONENTS = {"LEC", "REC", "LAB", "SEM"}
RULE_TYPES = {"all_of", "n_of", "credits_from", "course", "pattern"}

def is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)

def validate_courses(docs):
    errors = []
    for d in docs:
        i = d.get("_id")
        if not isinstance(i, str) or " " not in i:
            errors.append(f"courses: bad _id {i!r}")
            continue
        if not d.get("title"):
            errors.append(f"courses {i}: title must be non-empty")
        if not is_int(d.get("credits")) or not 0 <= d["credits"] <= 12:
            errors.append(f"courses {i}: credits must be an integer 0-12")
        if d.get("department") != i.split(" ")[0]:
            errors.append(f"courses {i}: department must be {i.split(' ')[0]!r}")
    return errors

def validate_sections(docs, course_codes, known_section_ids):
    errors = []
    for d in docs:
        i = d.get("_id")
        term, code, sec = d.get("term"), d.get("course_code"), d.get("section")
        if not all(isinstance(x, str) for x in (i, term, code, sec)):
            errors.append(f"sections: {i!r} missing _id/term/course_code/section")
            continue
        if i != f"{term}-{code.replace(' ', '-')}-{sec}":
            errors.append(f"sections {i}: _id does not match term/course/section")
        if code not in course_codes:
            errors.append(f"sections {i}: course_code {code!r} not in courses")
        if len(sec) != 3:
            errors.append(f"sections {i}: section must be 3 characters")
        if d.get("component") not in COMPONENTS:
            errors.append(f"sections {i}: component must be one of {sorted(COMPONENTS)}")
        linked = d.get("linked_component_ids")
        if not isinstance(linked, list):
            errors.append(f"sections {i}: linked_component_ids must be an array")
        else:
            for lid in linked:
                if lid not in known_section_ids:
                    errors.append(f"sections {i}: linked id {lid!r} does not exist")
        meetings = d.get("meetings")
        if not isinstance(meetings, list):
            errors.append(f"sections {i}: meetings must be an array")
        else:
            for m in meetings:
                s, e = m.get("start_min"), m.get("end_min")
                if m.get("day") not in DAYS:
                    errors.append(f"sections {i}: bad meeting day {m.get('day')!r}")
                if not (is_int(s) and is_int(e) and 0 <= s <= 1439 and e > s):
                    errors.append(f"sections {i}: bad meeting times {s!r}-{e!r}")
        if not d.get("instructor"):
            errors.append(f"sections {i}: instructor required ('Staff' if unknown)")
        for field in ("capacity", "enrolled"):
            if not is_int(d.get(field)) or d[field] < 0:
                errors.append(f"sections {i}: {field} must be an integer >= 0")
    return errors

def validate_rule(node, where):
    errors = []
    kind = node.get("type")
    if kind not in RULE_TYPES:
        return [f"{where}: unknown rule type {kind!r}"]
    if kind == "course" and not node.get("code"):
        errors.append(f"{where}: course node needs code")
    if kind == "pattern" and not node.get("pattern"):
        errors.append(f"{where}: pattern node needs pattern")
    if kind in ("n_of", "credits_from"):
        key = "n" if kind == "n_of" else "credits"
        if not is_int(node.get(key)) or node[key] < 1:
            errors.append(f"{where}: {kind} needs integer {key} >= 1")
    if kind in ("all_of", "n_of", "credits_from"):
        children = node.get("children")
        if not isinstance(children, list) or not children:
            errors.append(f"{where}: {kind} needs a non-empty children array")
        else:
            for n, child in enumerate(children):
                errors += validate_rule(child, f"{where}.children[{n}]")
    return errors

def validate_requirements(docs):
    errors = []
    for d in docs:
        i = d.get("_id")
        if not isinstance(i, str) or not i:
            errors.append(f"requirements: bad _id {i!r}")
            continue
        if not d.get("name"):
            errors.append(f"requirements {i}: name required")
        if not isinstance(d.get("rules"), dict):
            errors.append(f"requirements {i}: rules must be an object")
        else:
            errors += validate_rule(d["rules"], f"requirements {i}.rules")
    return errors

def load_json(path):
    if not path.exists():
        print(f"skip: {path.name} not found")
        return None
    data = json.loads(path.read_text())
    if not isinstance(data, list):
        sys.exit(f"error: {path.name} must be a JSON array of documents")
    return data

def main():
    from pymongo import MongoClient, ReplaceOne

    seed_dir = Path(os.environ.get("SEED_DIR", Path(__file__).parent / "data"))
    client = MongoClient(os.environ["MONGO_URI"], serverSelectionTimeoutMS=5000)
    db = client[os.environ["MONGO_DB"]]

    courses = load_json(seed_dir / "courses.json")
    sections = load_json(seed_dir / "sections.json")
    requirements = load_json(seed_dir / "requirements.json")

    course_codes = {d["_id"] for d in db.courses.find({}, {"_id": 1})}
    course_codes |= {d.get("_id") for d in (courses or [])}
    section_ids = {d["_id"] for d in db.sections.find({}, {"_id": 1})}
    section_ids |= {d.get("_id") for d in (sections or [])}

    errors = []
    if courses:
        errors += validate_courses(courses)
    if sections:
        errors += validate_sections(sections, course_codes, section_ids)
    if requirements:
        errors += validate_requirements(requirements)
    if errors:
        print("Validation failed, nothing was written:")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)

    for name, docs in (("courses", courses), ("sections", sections),
                       ("requirements", requirements)):
        if not docs:
            continue
        ops = [ReplaceOne({"_id": d["_id"]}, d, upsert=True) for d in docs]
        result = db[name].bulk_write(ops)
        print(f"{name}: {len(docs)} documents "
              f"({result.upserted_count} new, {result.modified_count} updated)")

if __name__ == "__main__":
    main()