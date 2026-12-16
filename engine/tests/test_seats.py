from scheduler.seats import fill_risk, seats_open

def section(capacity, enrolled):
    return {"capacity": capacity, "enrolled": enrolled} 

def test_seats_open():
    assert seats_open(section(30, 28)) == 2
    assert seats_open(section(30, 30)) == 0


def test_over_enrolled_section_has_no_open_seats():
    assert seats_open(section(30, 32)) == 0


def test_low_risk():
    assert fill_risk(section(100, 0)) == "low"
    assert fill_risk(section(100, 75)) == "low"


def test_medium_risk():
    assert fill_risk(section(100, 76)) == "medium"
    assert fill_risk(section(100, 90)) == "medium"


def test_high_risk():
    assert fill_risk(section(100, 91)) == "high"
    assert fill_risk(section(100, 100)) == "high"

def test_section_with_no_capacity_is_high_risk():
    assert fill_risk(section(0, 0)) == "high"