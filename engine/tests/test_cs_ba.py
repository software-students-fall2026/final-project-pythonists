import json
from pathlib import Path

from audit.evaluator import evaluate
from audit.rules import validate_program


def checklist(*codes):
    seed = Path(__file__).resolve().parents[2] / "db/seed/requirements/cs-ba-cas.json"
    program = json.loads(seed.read_text(encoding="utf-8"))
    validate_program(program)
    assert program["_id"] == "cs-ba-cas"
    return {row["label"]: row for row in evaluate(program["rules"], codes, {})}


def test_os_and_discrete_math_check_off_their_own_lines():
    rows = checklist("CSCI-UA 202", "MATH-UA 120")
    assert rows["Operating Systems"]["status"] == "met"
    assert rows["Discrete Mathematics"]["status"] == "met"
    assert rows["Basic Algorithms"]["status"] == "unmet"
    assert rows["CS major"]["have"] == 2
    assert not any(row["may_double_count"] for row in rows.values())


def test_electives_limit_substitutions_to_two():
    rows = checklist("CSCI-UA 480", "CSCI-UA 479", "MATH-UA 122", "MATH-UA 140", "MATH-UA 185")
    electives = rows["CS electives (up to two math substitutions)"]
    assert electives["have"] == 4
    assert electives["needed"] == 5
    assert electives["status"] == "partial"


def test_two_math_sequences_cannot_supply_two_calculus_ii_substitutions():
    rows = checklist("MATH-UA 122", "MATH-UA 132")
    assert rows["CS electives (up to two math substitutions)"]["have"] == 1


def test_complete_cs_major_with_math_substitutions():
    rows = checklist(
        "CSCI-UA 101", "CSCI-UA 102", "CSCI-UA 201", "CSCI-UA 202", "CSCI-UA 310",
        "MATH-UA 120", "MATH-UA 131", "MATH-UA 132", "MATH-UA 140",
        "CSCI-UA 421", "CSCI-UA 453", "CSCI-UA 480",
    )
    assert rows["CS major"]["status"] == "met"
