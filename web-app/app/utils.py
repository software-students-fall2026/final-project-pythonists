DAY_START = 480
DAY_END = 1320


def fmt_time(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"

def block_style(start_min, end_min):
    span = DAY_END - DAY_START
    top = (start_min - DAY_START) / span * 100
    height = (end_min - start_min) / span * 100
    return f"top:{top:.2f}%;height:{height:.2f}%;"

def parse_time(value):
    """Convert 'HH:MM' to minutes from midnight. Empty input returns None."""
    if not value:
        return None
    hours, minutes = value.split(":")
    hours, minutes = int(hours), int(minutes)
    if not (0 <= hours < 24 and 0 <= minutes < 60):
        raise ValueError(f"Invalid time: {value}")
    return hours * 60 + minutes

def seats_open(capacity, enrolled):
    return max(capacity - enrolled, 0)

def fill_risk(capacity, enrolled):
    """Spec thresholds: >= 25% open = low, >= 10% = medium, otherwise high."""
    if capacity <= 0:
        return "high"
    ratio = seats_open(capacity, enrolled) / capacity
    if ratio >= 0.25:
        return "low"
    if ratio >= 0.10:
        return "medium"
    return "high"