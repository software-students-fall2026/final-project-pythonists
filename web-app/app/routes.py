from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from . import data
from .comparison import compare_schedules
from .utils import parse_time

bp = Blueprint("main", __name__)

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]

@bp.route("/")
def index():
    query = request.args.get("q", "")
    basket_id = request.args.get("b")
    basket = data.get_basket(basket_id) if basket_id else None
    in_basket = {c["code"] for c in basket["courses"]} if basket else set()
    results = data.search_sections(query)
    return render_template(
        "index.html", query=query, results=results, basket=basket, in_basket=in_basket
    )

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