from normalize import normalize_course, normalize_section

def test_course_is_cleaned():
    course = normalize_course({"_id": " csci-ua  202 ", "title": " Operating Systems ", "credits": 4})
    assert course == {
        "_id": "CSCI-UA 202",
        "department": "CSCI-UA",
        "title": "Operating Systems",
        "credits": 4,
    }

def test_section_is_cleaned():
    section = normalize_section(
        {"term": "2027sp", "course_code": "csci-ua 202", "section": 2, "component": "rct"}
    )
    assert section["_id"] == "2027SP-CSCI-UA-202-002"
    assert section["section"] == "002"
    assert section["component"] == "REC"
    assert section["instructor"] == "Staff"
    assert section["linked_component_ids"] == []