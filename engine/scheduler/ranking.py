"""Score schedules from 0.0 to 1.0

The score is a weighted average of three components:
- courses: share of the optional courses that made it into the schedule
- seats: how likely the sections are to still have room
- gaps: how little idle time there is between classes on the same day
  (counted only when the student asks to minimize gaps)
"""

from .seats import fill_risk

WEIGHTS = {"courses": 0.5, "seats": 0.5, "gaps": 0.0}
MINIMIZE_GAPS_WEIGHTS = {"courses": 0.25, "seats": 0.25, "gaps": 0.5}
SEAT_SCORES = {"low": 1.0, "medium": 0.5, "high": 0.0}
WORST_GAP_MIN = 240  # this many idle minutes per class day, or more, scores 0


def score(schedule, courses, preferences):
    """Return the unrounded score of a nonempty list of sections."""
    weights = MINIMIZE_GAPS_WEIGHTS if preferences.get("minimize_gaps") else WEIGHTS
    parts = {
        "courses": course_score(schedule, courses),
        "seats": sum(SEAT_SCORES[fill_risk(s)] for s in schedule) / len(schedule),
        "gaps": gap_score(schedule),
    }
    return sum(weights[name] * parts[name] for name in weights)


def course_score(schedule, courses):
    optional = {c["code"] for c in courses if c["priority"] == "optional"}
    if not optional:
        return 1.0
    return len(optional & {s["course_code"] for s in schedule}) / len(optional)


def gap_score(schedule):
    days = {}
    for section in schedule:
        for meeting in section["meetings"]:
            days.setdefault(meeting["day"], []).append(
                (meeting["start_min"], meeting["end_min"])
            )
    if not days:
        return 1.0

    idle = 0
    for meetings in days.values():
        meetings.sort()
        for (_, end), (start, _) in zip(meetings, meetings[1:]):
            idle += start - end
    return max(0.0, 1 - idle / len(days) / WORST_GAP_MIN)
