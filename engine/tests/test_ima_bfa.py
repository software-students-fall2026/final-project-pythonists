import json
from pathlib import Path

from audit.evaluator import evaluate
from audit.rules import validate_program


def checklist(*numbers):
    seed = Path(__file__).resolve().parents[2] / "db/seed/requirements/ima-bfa-tisch.json"
    program = json.loads(seed.read_text(encoding="utf-8"))
    validate_program(program)
    assert program["_id"] == "ima-bfa-tisch"
    codes = [f"IMNY-UT {number}" for number in numbers]
    credits = {code: 4 for code in codes}
    credits["IMNY-UT 99"] = 0
    return {row["label"]: row for row in evaluate(program["rules"], codes, credits)}


def test_cohort_counts_even_at_zero_credits():
    rows = checklist(99, 101)
    assert rows["IMA Cohort"]["status"] == "met"
    assert rows["Creative Computing"]["status"] == "met"
    assert rows["IMA major"]["have"] == 2


def test_shared_course_flags_both_groups():
    rows = checklist(291)
    assert rows["C. Media Arts"]["may_double_count"]
    assert rows["F. Project Development and Research"]["may_double_count"]
    assert not rows["IMA major"]["may_double_count"]


def test_topic_code_alone_cannot_decide_a_distribution_group():
    rows = checklist(260, 260)
    assert rows["IMA major"]["have"] == 0
    assert rows["IMA elective credits (bulletin examples)"]["have"] == 4


def test_six_distinct_groups_plus_24_elective_credits():
    rows = checklist(99, 101, 102, 400, 221, 245, 282, 203, 262, 205,
                     201, 228, 232, 233, 241, 242)
    assert rows["IMA major"]["status"] == "met"
    assert not any(row["may_double_count"] for row in rows.values())
    assert rows["IMA elective credits (bulletin examples)"]["have"] == 24
