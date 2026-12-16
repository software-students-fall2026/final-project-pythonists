"""Clean raw course and section records into the shapes the app expects."""

COMPONENT_ALIASES = {"RCT": "REC"}

def clean_code(value):
    return " ".join(str(value or "").upper().split())

def normalize_course(raw):
    code = clean_code(raw.get("_id"))
    return {
        **raw,
        "_id": code,
        "department": code.split(" ")[0],
        "title": str(raw.get("title") or "").strip(),
    }

def normalize_section(raw):
    code = clean_code(raw.get("course_code"))
    term = clean_code(raw.get("term"))
    number = str(raw.get("section") or "").strip().zfill(3)
    component = clean_code(raw.get("component"))
    return {
        **raw,
        "_id": f"{term}-{code.replace(' ', '-')}-{number}",
        "term": term,
        "course_code": code,
        "section": number,
        "component": COMPONENT_ALIASES.get(component, component),
        "linked_component_ids": raw.get("linked_component_ids") or [],
        "instructor": str(raw.get("instructor") or "").strip() or "Staff",
    }