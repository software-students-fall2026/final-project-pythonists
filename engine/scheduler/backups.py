"""Find sections that can replace one section of a schedule."""

from .components import course_options
from .generator import fits_schedule
from .seats import seats_open


def find_backups(target, schedule, course_sections):
    """Return open sections that can be swapped for target, most open seats first"""
    same_course = {s["_id"] for s in schedule if s["course_code"] == target["course_code"]}
    valid_groups = [{s["_id"] for s in option} for option in course_options(course_sections)]

    backups = [
        s for s in course_sections
        if s["_id"] != target["_id"]
        and s["component"] == target["component"]
        and seats_open(s) > 0
        and same_course | {s["_id"]} in valid_groups
        and fits_schedule((s,), schedule, {})
    ]
    return sorted(backups, key=seats_open, reverse=True)
