from collections import defaultdict
from itertools import combinations

from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for
from . import data
from .comparison import compare_schedules
from .utils import parse_time

bp = Blueprint("main", __name__)

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]


SUBJECTS = {
    "CSCI-UA": "Computer Science",
    "IMNY-UT": "Interactive Media Arts",
    "MATH-UA": "Mathematics",
}


def course_catalog():
    if "catalog" not in g:
        db = data._db()
        courses = db.courses.find() if db is not None else data._load("courses.json")
        g.catalog = {course["_id"]: course for course in courses}
    return g.catalog


@bp.app_context_processor
def course_context():
    basket_id = request.view_args.get("basket_id") if request.view_args else None
    basket_id = basket_id or request.args.get("b")
    plan = data.get_basket(basket_id) if basket_id else None
    selected = plan["courses"] if plan else []
    catalog = course_catalog() if selected or request.endpoint == "main.index" else {}
    total = sum(catalog.get(c["code"], {}).get("credits", 0) for c in selected)
    return dict(catalog=catalog, plan=plan, selected=selected, total_credits=total)


def section_overlaps(grouped, in_basket):
    conflicts = defaultdict(list)
    pairs = 0
    chosen = [s for code in grouped if code in in_basket for s in grouped[code]]
    for a, b in combinations(chosen, 2):
        if a["course_code"] == b["course_code"]:
            continue
        if any(
            x["day"] == y["day"] and x["start_min"] < y["end_min"] and y["start_min"] < x["end_min"]
            for x in a["meetings"] for y in b["meetings"]
        ):
            pairs += 1
            for section, other in ((a, b), (b, a)):
                label = f"{other['course_code']} {other['component']} {other['section']}"
                conflicts[section["_id"]].append(label)
    return conflicts, pairs


@bp.route("/")
def index():
    basket_id = request.args.get("b")
    basket = data.get_basket(basket_id) if basket_id else None
    in_basket = {c["code"] for c in basket["courses"]} if basket else set()
    term = basket["term"] if basket else "2027SP"
    db = data._db()
    sections = db.sections.find({"term": term}) if db is not None else data._load("sections.json")
    catalog = course_catalog()
    grouped = defaultdict(list)
    for section in sections:
        if section["term"] == term and section["course_code"] in catalog:
            grouped[section["course_code"]].append(section)
    for values in grouped.values():
        values.sort(key=lambda s: s["section"])
    departments = sorted({catalog[code]["department"] for code in grouped})
    subjects = {dept: SUBJECTS.get(dept, dept) for dept in departments}
    query = request.args.get("q", "").strip().casefold()
    order = sorted(grouped, key=lambda code: (code.split()[0], code.split()[-1].zfill(6)))
    if query:
        def matches(code):
            course = catalog[code]
            subject = subjects[course["department"]]
            text = f"{code} {course['title']} {subject}".casefold()
            return all(term in text for term in query.split())
        order = [code for code in order if matches(code)]
    conflicts, pair_count = section_overlaps(grouped, in_basket)
    return render_template(
        "index.html", grouped=grouped, order=order, subjects=subjects, query=query,
        in_basket=in_basket, conflicts=conflicts, pair_count=pair_count,
    )


@bp.post("/catalog")
def change_selection():
    code = request.form["code"]
    basket_id = request.form.get("basket_id")
    if code not in data.known_course_codes():
        abort(400)
    action = request.form.get("action")
    if action not in {"add", "remove"} or (action == "remove" and not basket_id):
        abort(400)
    basket = _get_or_404(basket_id) if basket_id else data.create_basket()
    try:
        if action == "remove":
            data.remove_course(basket["_id"], code)
        else:
            data.add_course(basket["_id"], code)
    except ValueError as exc:
        flash(str(exc))
    return redirect(url_for("main.index", b=basket["_id"]))


@bp.post("/basket/<basket_id>/plan")
def plan_week(basket_id):
    basket = _get_or_404(basket_id)
    try:
        days = request.form.get("max_days")
        if days and days not in {"1", "2", "3", "4", "5", "6", "7"}:
            raise ValueError("Max days must be between 1 and 7.")
        earliest = parse_time(request.form.get("earliest_start", ""))
        program = request.form.get("program_id", "")
        priorities = {c["code"]: request.form.get(c["code"], c["priority"]) for c in basket["courses"]}
        if any(p not in data.PRIORITIES for p in priorities.values()):
            raise ValueError("Choose a priority for each course.")
        if program and not any(p["_id"] == program for p in data.list_programs()):
            raise ValueError("Select a listed major.")
        data.set_preferences(basket_id, earliest, int(days) if days else None, "minimize_gaps" in request.form)
        data.set_program(basket_id, program)
        for course in basket["courses"]:
            code = course["code"]
            if course["priority"] != priorities[code]:
                data.set_priority(basket_id, code, priorities[code])
        if "remove" in request.form:
            data.remove_course(basket_id, request.form["remove"])
        elif request.form.get("action") == "catalog":
            return redirect(url_for("main.index", b=basket_id))
        elif request.form.get("action") == "generate" and basket["courses"]:
            return redirect(url_for("main.results", b=basket_id))
    except ValueError as exc:
        flash(str(exc))
    return redirect(url_for("main.basket_page", basket_id=basket_id))


def _get_or_404(basket_id):
    basket = data.get_basket(basket_id)
    if basket is None:
        abort(404)
    return basket

def _apply(basket_id, action):
    _get_or_404(basket_id)
    try:
        action()
    except ValueError as err:
        flash(str(err))
    return redirect(url_for("main.basket_page", basket_id=basket_id))

@bp.route("/basket", methods=["POST"])
def new_basket():
    basket = data.create_basket()
    return redirect(url_for("main.basket_page", basket_id=basket["_id"]))

@bp.route("/basket/<basket_id>")
def basket_page(basket_id):
    basket = _get_or_404(basket_id)
    return render_template(
        "basket.html",
        basket=basket,
        programs=data.list_programs(),
        max_courses=data.MAX_COURSES,
    )

@bp.route("/basket/<basket_id>/add", methods=["POST"])
def add_course(basket_id):
    return _apply(basket_id, lambda: data.add_course(basket_id, request.form.get("code")))

@bp.route("/basket/<basket_id>/remove", methods=["POST"])
def remove_course(basket_id):
    return _apply(basket_id, lambda: data.remove_course(basket_id, request.form.get("code")))

@bp.route("/basket/<basket_id>/priority", methods=["POST"])
def set_priority(basket_id):
    return _apply(
        basket_id,
        lambda: data.set_priority(
            basket_id, request.form.get("code"), request.form.get("priority")
        ),
    )


@bp.route("/basket/<basket_id>/program", methods=["POST"])
def set_program(basket_id):
    return _apply(basket_id, lambda: data.set_program(basket_id, request.form.get("program_id")))


@bp.route("/basket/<basket_id>/preferences", methods=["POST"])
def set_preferences(basket_id):
    def action():
        earliest = parse_time(request.form.get("earliest_start", ""))
        raw_days = request.form.get("max_days", "")
        max_days = int(raw_days) if raw_days else None
        data.set_preferences(
            basket_id, earliest, max_days, request.form.get("minimize_gaps") == "on"
        )

    return _apply(basket_id, action)

@bp.route("/results")
def results():
    basket_id = request.args.get("b")
    basket = data.get_basket(basket_id) if basket_id else None
    basket_id = basket["_id"] if basket else None

    payload = data.get_schedules(basket)
    schedules = payload["schedules"]
    sample = payload.get("sample", False)
    if not schedules:
        return render_template(
            "results.html", schedule=None, index=0, total=0,
            days=DAYS, basket_id=basket_id, audit=None, sample=sample,
            error=payload.get("error"),
        )
    index = request.args.get("i", default=0, type=int)
    index = max(0, min(index, len(schedules) - 1))
    schedule = schedules[index]
    other = request.args.get("compare", type=int)
    if other is not None and 0 <= other < len(schedules) and other != index:
        program_id = basket["program_id"] if basket else None
        return render_template(
            "compare.html", index=index, other=other, total=len(schedules),
            basket_id=basket_id, **compare_schedules(schedules, index, other, program_id),
        )
    audit = None
    if basket and basket["program_id"]:
        codes = sorted({s["course_code"] for s in schedule["sections"]})
        audit = data.get_audit(basket["program_id"], codes)
    return render_template(
        "results.html",
        schedule=schedule,
        index=index,
        total=len(schedules),
        days=DAYS,
        basket_id=basket_id,
        audit=audit,
        schedule_ids=",".join(s["section_id"] for s in schedule["sections"]),
        sample=sample,
    )

@bp.route("/section/<section_id>")
def section_detail(section_id):
    section = data.get_section(section_id)
    if section is None:
        abort(404)
    schedule_ids = [s for s in request.args.get("schedule", "").split(",") if s]
    backups = data.get_backups(section_id, schedule_ids)
    alternatives = [a for a in map(data.get_section, backups["alternatives"]) if a]
    return render_template(
        "section.html",
        section=section,
        alternatives=alternatives,
        backups_failed=backups.get("error", False),
        basket_id=request.args.get("b"),
        results_index=request.args.get("i", default=0, type=int),
    )