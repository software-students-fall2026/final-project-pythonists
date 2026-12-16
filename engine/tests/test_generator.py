from scheduler.generator import generate

def section(section_id, code, day="Mon", start=600):
    return {
        "_id": section_id, "course_code": code, "component": "LEC",
        "linked_component_ids": [],
        "meetings": [{"day": day, "start_min": start, "end_min": start + 75}],
    }

def run_generator(sections, must=(), optional=(), low=0, high=24, limit=50, **preferences):
    courses = [{"code": c, "priority": "optional"} for c in optional]
    courses += [{"code": c, "priority": "must"} for c in must]
    credits = {course["code"]: 4 for course in courses}
    schedules = generate(
        courses, sections, credits, {"min": low, "max": high}, preferences, limit
    )
    return [[s["_id"] for s in schedule] for schedule in schedules]


A1 = section("A1", "A")
A2 = section("A2", "A", day="Tue", start=900)
B1 = section("B1", "B")

def test_conficting_sessions_not_combined():
    assert run_generator([A1, A2, B1], must=["A", "B"]) == [["A2", "B1"]]
    assert run_generator([A1, B1], must=["A", "B"]) == []

def test_optional_course_added_when_fits():
    assert run_generator([A1, A2, B1], must = ["A"], optional=["B"]) == [["A1"], ["A2", "B1"], ["A2"]]

def test_course_without_sections():
    assert run_generator([A1], must=["A", "B"]) == []

def test_credit_range():
    assert run_generator([A2, B1], must=["A"], optional=["B"], low=8) == [["A2", "B1"]]
    assert run_generator([A2, B1], must=["A"], optional=["B"], high=4) == [["A2"]]

def test_hard_filters():
    assert run_generator([A1, A2], must=["A"], earliest_start_min=700) == [["A2"]]
    assert run_generator([A2, B1], must=["A", "B"], max_days=1) == []
    assert run_generator([A2, B1], must=["A", "B"], max_days=2) == [["A2", "B1"]]

def test_limit():
    sections = [section(f"A{n}", "A") for n in range(60)]
    assert len(run_generator(sections, must=["A"])) == 50
    assert len(run_generator(sections, must=["A"], limit=3)) == 3

def test_empty_schedule_not_returned():
    assert run_generator([A1], optional=["A"], high=0) == []

def test_must_courses_over_the_credit_limit():
    assert run_generator([A2, B1], must=["A", "B"], high=4) == []
