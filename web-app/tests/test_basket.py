import pytest
from app import create_app, data
from app.utils import parse_time

@pytest.fixture(autouse=True)
def clear_baskets():
    data.BASKETS.clear()
    yield
    data.BASKETS.clear()

@pytest.fixture
def client():
    return create_app({"TESTING": True}).test_client()

def new_basket_id(client):
    res = client.post("/basket")
    assert res.status_code == 302
    return res.headers["Location"].rstrip("/").split("/")[-1]

def post(client, basket_id, action, **form):
    return client.post(f"/basket/{basket_id}/{action}", data=form, follow_redirects=True)

def test_create_basket_has_defaults(client):
    basket = data.get_basket(new_basket_id(client))
    assert basket["courses"] == []
    assert basket["program_id"] is None
    assert basket["preferences"] == data.default_preferences()
    assert len(basket["_id"]) == 8

def test_basket_page_renders(client):
    res = client.get(f"/basket/{new_basket_id(client)}")
    assert res.status_code == 200
    assert b"Your basket is empty" in res.data

def test_unknown_basket_404(client):
    assert client.get("/basket/missing1").status_code == 404
    assert client.post("/basket/missing1/add", data={"code": "CSCI-UA 202"}).status_code == 404

def test_add_course(client):
    bid = new_basket_id(client)
    res = post(client, bid, "add", code="CSCI-UA 202")
    assert b"CSCI-UA 202" in res.data
    assert data.get_basket(bid)["courses"] == [{"code": "CSCI-UA 202", "priority": "must"}]

def test_add_normalizes_case_and_spaces(client):
    bid = new_basket_id(client)
    post(client, bid, "add", code="  csci-ua 202 ")
    assert data.get_basket(bid)["courses"][0]["code"] == "CSCI-UA 202"

def test_add_unknown_course(client):
    bid = new_basket_id(client)
    res = post(client, bid, "add", code="FAKE-UA 999")
    assert b"Unknown course" in res.data
    assert data.get_basket(bid)["courses"] == []

def test_add_duplicate(client):
    bid = new_basket_id(client)
    post(client, bid, "add", code="CSCI-UA 202")
    res = post(client, bid, "add", code="CSCI-UA 202")
    assert b"already in your basket" in res.data
    assert len(data.get_basket(bid)["courses"]) == 1

def test_basket_full(client, monkeypatch):
    monkeypatch.setattr(data, "MAX_COURSES", 1)
    bid = new_basket_id(client)
    post(client, bid, "add", code="CSCI-UA 202")
    res = post(client, bid, "add", code="MATH-UA 120")
    assert b"Basket is full" in res.data
    assert len(data.get_basket(bid)["courses"]) == 1

def test_remove_course(client):
    bid = new_basket_id(client)
    post(client, bid, "add", code="CSCI-UA 202")
    post(client, bid, "remove", code="CSCI-UA 202")
    assert data.get_basket(bid)["courses"] == []

def test_data_functions_reject_missing_basket():
    with pytest.raises(KeyError):
        data.add_course("missing1", "CSCI-UA 202")

def test_set_priority(client):
    bid = new_basket_id(client)
    post(client, bid, "add", code="CSCI-UA 202")
    post(client, bid, "priority", code="CSCI-UA 202", priority="optional")
    assert data.get_basket(bid)["courses"][0]["priority"] == "optional"

def test_set_invalid_priority(client):
    bid = new_basket_id(client)
    post(client, bid, "add", code="CSCI-UA 202")
    res = post(client, bid, "priority", code="CSCI-UA 202", priority="maybe")
    assert b"Invalid priority" in res.data

def test_set_priority_course_not_in_basket(client):
    bid = new_basket_id(client)
    res = post(client, bid, "priority", code="CSCI-UA 202", priority="optional")
    assert b"not in your basket" in res.data

def test_set_program(client):
    bid = new_basket_id(client)
    post(client, bid, "program", program_id="cs-ba-cas")
    assert data.get_basket(bid)["program_id"] == "cs-ba-cas"

def test_clear_program(client):
    bid = new_basket_id(client)
    post(client, bid, "program", program_id="cs-ba-cas")
    post(client, bid, "program", program_id="")
    assert data.get_basket(bid)["program_id"] is None

def test_set_unknown_program(client):
    bid = new_basket_id(client)
    res = post(client, bid, "program", program_id="fake-program")
    assert b"Unknown program" in res.data

def test_set_preferences(client):
    bid = new_basket_id(client)
    res = post(client, bid, "preferences", earliest_start="10:00", max_days="4", minimize_gaps="on")
    assert data.get_basket(bid)["preferences"] == {
        "earliest_start_min": 600, "max_days": 4, "minimize_gaps": True,
    }
    assert b'value="10:00"' in res.data

def test_clear_preferences(client):
    bid = new_basket_id(client)
    post(client, bid, "preferences", earliest_start="10:00", max_days="4", minimize_gaps="on")
    post(client, bid, "preferences", earliest_start="", max_days="")
    assert data.get_basket(bid)["preferences"] == data.default_preferences()

@pytest.mark.parametrize("form, message", [
    ({"earliest_start": "25:00"}, b"Invalid time"),
    ({"max_days": "9"}, b"between 1 and 7"),
    ({"max_days": "abc"}, b"invalid literal"),
])
def test_invalid_preferences(client, form, message):
    bid = new_basket_id(client)
    res = post(client, bid, "preferences", **form)
    assert message in res.data
    assert data.get_basket(bid)["preferences"] == data.default_preferences()

def test_earliest_start_out_of_range():
    basket = data.create_basket()
    with pytest.raises(ValueError):
        data.set_preferences(basket["_id"], 1500, None, False)

def test_search_shows_add_buttons(client):
    bid = new_basket_id(client)
    res = client.get(f"/?q=MATH&b={bid}")
    assert b"Add</button>" in res.data

def test_search_marks_courses_in_basket(client):
    bid = new_basket_id(client)
    post(client, bid, "add", code="MATH-UA 120")
    res = client.get(f"/?q=MATH&b={bid}")
    assert b"In basket" in res.data

def test_search_ignores_unknown_basket(client):
    res = client.get("/?q=MATH&b=missing1")
    assert b"New basket" in res.data

def test_results_keep_basket_in_links(client):
    bid = new_basket_id(client)
    res = client.get(f"/results?b={bid}")
    assert b"Back to basket" in res.data
    assert f"b={bid}".encode() in res.data

def test_parse_time():
    assert parse_time("10:30") == 630
    assert parse_time("") is None
    with pytest.raises(ValueError):
        parse_time("24:00")