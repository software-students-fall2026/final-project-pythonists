DAY_START = 480
DAY_END = 1320

def fmt_time(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"

def block_style(start_min, end_min):
    span = DAY_END - DAY_START
    top = (start_min - DAY_START) / span * 100
    height = (end_min - start_min) / span * 100
    return f"top:{top:.2f}%;height:{height:.2f}%;"