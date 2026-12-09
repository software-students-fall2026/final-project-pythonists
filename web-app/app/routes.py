from flask import Blueprint, render_template, request
from . import data

bp = Blueprint("main", __name__)

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]

@bp.route("/")
def index():
    query = request.args.get("q", "")
    results = data.search_sections(query)
    return render_template("index.html", query=query, results=results)

@bp.route("/results")
def results():
    payload = data.get_schedules()
    schedules = payload["schedules"]
    if not schedules:
        return render_template("results.html", schedule=None, index=0, total=0, days=DAYS)
    index = request.args.get("i", default=0, type=int)
    index = max(0, min(index, len(schedules) - 1))
    return render_template(
        "results.html",
        schedule=schedules[index],
        index=index,
        total=len(schedules),
        days=DAYS,
    )