"""Build schedules that fit a student's courses, credits and preferences."""

from .components import course_options
from .intervals import section_conflict

def generate(courses, sections, credits, credit_range, preferences, limit=50):
    """Return up to limit schedules, each a list of sections that fit togethe."""
    must = [c for c in courses if c["priority"] == "must"]
    optional = [c for c in courses if c["priority"] == "optional"]
    ordered = must + optional

    options = {}
    for course in ordered:
        code = course["code"]
        course_sections = [s for s in sections if s["course_code"] == code]
        options[code] = course_options(course_sections)

    schedules = []
    def build(index, chosen, total_credits):
        if len(schedules) >= limit:
            return

        if index == len(ordered):
            if chosen and total_credits >= credit_range["min"]:
                schedules.append(chosen)
            return

        course = ordered[index]
        code = course["code"]
        new_credits = total_credits + credits[code]

        if new_credits <= credit_range["max"]:
            for option in options[code]:
                if fits_schedule(option, chosen, preferences):
                    build(index + 1, chosen + list(option), new_credits)

        if course["priority"] == "optional":
            build(index + 1, chosen, total_credits)

    build(0, [], 0)
    return schedules

def fits_schedule(option, chosen, preferences):
    """Return True if an option has no conflicts and meets the hard filters"""
    for new in option:
        for existing in chosen:
            if section_conflict(new, existing):
                return False

    earliest = preferences.get("earliest_start_min")
    max_days = preferences.get("max_days")

    days = set()
    for section in chosen + list(option):
        for meeting in section["meetings"]:
            if earliest is not None and meeting["start_min"] < earliest:
                return False
            days.add(meeting["day"])

    return max_days is None or len(days) <= max_days
