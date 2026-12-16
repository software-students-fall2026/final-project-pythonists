import pytest

from scheduler.backups import find_backups
from scheduler.ranking import course_score, gap_score, score


def section(section_id, code="A", day="Mon", start=600, component="LEC", linked=(), enrolled=0):
    return {
        "_id": section_id, "course_code": code, "component": component,
        "linked_component_ids": list(linked), "capacity": 100, "enrolled": enrolled,
        "meetings": [{"day": day, "start_min": start, "end_min": start + 60}],
    }


def test_gap_score():
    first = section("1", start=600)
    assert gap_score([first]) == 1
    assert gap_score([first, section("2", start=660)]) == 1
    assert gap_score([section("2", start=780), first]) == 0.5
    assert gap_score([first, section("2", start=1200)]) == 0
    assert gap_score([first, section("2", day="Tue", start=1200)]) == 1
    assert gap_score([{**first, "meetings": []}]) == 1


def test_course_score():
    courses = [{"code": "A", "priority": "must"}, {"code": "B", "priority": "optional"},
               {"code": "C", "priority": "optional"}]
    assert course_score([section("1", "A")], courses) == 0
    assert course_score([section("1", "A"), section("2", "B")], courses) == 0.5
    assert course_score([section("1", "A")], courses[:1]) == 1


def test_score_bounds_and_seats():
    must = [{"code": "A", "priority": "must"}]
    assert score([section("1")], must, {"minimize_gaps": True}) == 1
    assert score([section("1", enrolled=80)], must, {}) == pytest.approx(0.75)
    assert score([section("1", enrolled=100)], must, {}) == pytest.approx(0.5)
    optional = [{"code": "B", "priority": "optional"}]
    far_apart = [section("1", enrolled=100), section("2", start=1200, enrolled=100)]
    assert score(far_apart, optional, {"minimize_gaps": True}) == 0


def test_backups_skip_conflicts__full__and_sort_by_open_seats():
    target = section("A1")
    sections = [
        target, section("A2", day="Tue", enrolled=50), section("A3", day="Wed"),
        section("A4", day="Thu", enrolled=100), section("A5", day="Fri"),
    ]
    found = find_backups(target, [section("B1", "B", day="Fri")], sections)
    assert [s["_id"] for s in found] == ["A3", "A2"]


def test_recitation_backup_must_belong_to_the_same_lecture():
    lecture = section("L1", linked=["R1", "R2"])
    r1, r2, r3 = (section(f"R{n}", day=day, component="REC")
                  for n, day in ((1, "Tue"), (2, "Wed"), (3, "Thu")))
    sections = [lecture, section("L2", day="Fri", linked=["R3"]), r1, r2, r3]
    assert [s["_id"] for s in find_backups(r1, [lecture], sections)] == ["R2"]
    assert find_backups(lecture, [r1], sections) == []
