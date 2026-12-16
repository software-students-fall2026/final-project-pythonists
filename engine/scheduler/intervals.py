"""Weekly meeting times and the rule for when they conflict."""

from dataclasses import dataclass

@dataclass(frozen=True)
class Interval:
    day: str
    start_min: int
    end_min: int

    def overlaps(self, other):
        """Return True if both meet at the same time. Back-to-back is allowed."""
        return (
            self.day == other.day
            and self.start_min < other.end_min
            and other.start_min < self.end_min
        )

def section_interval(section):
    return [
        Interval(meet["day"], meet["start_min"], meet["end_min"])
        for meet in section["meetings"]
    ]

def section_conflict(classOne, classTwo):
    """Return True if any meetings overlap. Sections without times never conflict."""
    return any(
        a.overlaps(b)
        for a in section_interval(classOne)
        for b in section_interval(classTwo)
    )