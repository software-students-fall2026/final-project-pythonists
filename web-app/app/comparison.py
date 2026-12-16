from collections import defaultdict
from itertools import pairwise

from . import data


WEEK = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def duration(minutes):
    hours, rest = divmod(minutes, 60)
    if not hours:
        return f"{rest} min"
    return f"{hours} hr {rest} min" if rest else f"{hours} hr"


def summarize(schedule):
    sections = schedule["sections"]
    meetings = defaultdict(list)
    for section in sections:
        for meeting in section["meetings"]:
            meetings[meeting["day"]].append((meeting["start_min"], meeting["end_min"]))

    gaps = sum(
        start - end
        for times in meetings.values()
        for (_, end), (start, _) in pairwise(sorted(times))
    )
    return {
        "credits": schedule["credits"],
        "courses": sorted({section["course_code"] for section in sections}),
        "days": [day for day in WEEK if day in meetings],
        "earliest": min((start for times in meetings.values() for start, _ in times), default=None),
        "gaps": gaps,
        "untimed": any(not section["meetings"] for section in sections),
        "risk": [
            f"{section['course_code']} {section['component']}"
            for section in sections if section["fill_risk"] == "high"
        ],
    }


def met_requirements(program_id, courses):
    try:
        audit = data.get_audit(program_id, courses)
        if not audit or audit["program_id"] != program_id:
            return None
        rows = audit["requirements"]
        if any(not set(row["satisfied_by"]).issubset(courses) for row in rows):
            return None
        return {row["label"] for row in rows if row["status"] == "met"}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def count_change(delta, unit):
    direction = "more" if delta > 0 else "fewer"
    plural = "" if abs(delta) == 1 else "s"
    return f"{abs(delta)} {direction} {unit}{plural}"


def trade_off(left, right):
    changes = []
    times_known = not left["untimed"] and not right["untimed"]
    if times_known:
        days = len(right["days"]) - len(left["days"])
        if days:
            changes.append(count_change(days, "class day"))
        gaps = right["gaps"] - left["gaps"]
        if gaps:
            direction = "more" if gaps > 0 else "less"
            changes.append(f"{duration(abs(gaps))} {direction} time between classes")
    credits = right["credits"] - left["credits"]
    if credits:
        changes.append(count_change(credits, "credit"))
    risk = len(right["risk"]) - len(left["risk"])
    if risk:
        changes.append(count_change(risk, "high-risk section"))
    if changes:
        return f"Schedule {right['number']} has {' and '.join(changes[:2])} than Schedule {left['number']}."
    if times_known and left["days"] and right["days"]:
        start = right["earliest"] - left["earliest"]
        if start:
            direction = "later" if start > 0 else "earlier"
            return f"The earliest class in Schedule {right['number']} starts {duration(abs(start))} {direction}."
    if left["courses"] != right["courses"]:
        return "Both schedules carry the same number of credits, but the courses differ."
    return "Both schedules include the same courses and credit load."


def compare_schedules(schedules, index, other, program_id):
    pair = [dict(summarize(schedules[i]), number=i + 1) for i in (index, other)]
    left, right = pair
    program = None
    if program_id:
        program = next(
            (p["name"] for p in data.list_programs() if p["_id"] == program_id), program_id
        )
        for item in pair:
            item["met"] = met_requirements(program_id, item["courses"])
        if left["met"] is not None and right["met"] is not None:
            left["exclusive"] = sorted(left["met"] - right["met"])
            right["exclusive"] = sorted(right["met"] - left["met"])
    return {
        "pair": pair,
        "program": program,
        "summary": trade_off(left, right),
        "duration": duration,
    }
