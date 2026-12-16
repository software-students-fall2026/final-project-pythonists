"""Open seats and likelihood section fills up"""

def seats_open(section):
    """Return the seats left, or 0 if the section is full"""
    return max(section["capacity"] - section["enrolled"], 0)

def fill_risk(section):
    """Return low at 25% or more open, medium at 10% or more, otherwise high"""
    if section["capacity"] <= 0:
        return "high"
    ratio = seats_open(section) / section["capacity"]
    if ratio >= 0.25:
        return "low"
    if ratio >= 0.10:
        return "medium"
    return "high"
