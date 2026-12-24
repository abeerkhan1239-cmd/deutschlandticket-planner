"""Small web app around the planner.   python app.py   ->  http://localhost:4985"""
import os
import sqlite3
import time
import uuid
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

from planner.advise import Planner, Preferences
from planner.risk import norm

ROOT = Path(__file__).parent
app = Flask(__name__, static_folder="static")
P = Planner()
NET = P.router.net
ORDER = [i for i in sorted(range(len(P.names)), key=lambda i: -NET["per_day"][i]) if NET["per_day"][i] > 0]
SEARCHABLE = [(norm(P.names[i]), i) for i in ORDER]
DEMO_DATE = "20270112"


def log(**e):
    with sqlite3.connect(ROOT / "data" / "events.db") as db:
        db.execute("""CREATE TABLE IF NOT EXISTS events (at REAL, search_id TEXT, kind TEXT, is_best INT,
                      minutes_saved REAL, euros_saved REAL)""")
        db.execute("INSERT INTO events VALUES (?,?,?,?,?,?)",
                   (time.time(), e["search_id"], e["kind"], e.get("is_best"), e.get("minutes_saved"), e.get("euros_saved")))


@app.get("/")
def home():
    return send_from_directory("static", "index.html")


@app.get("/api/setup")
def setup():
    dates = NET["dates"]
    in_germany = [i for i in ORDER if 47.2 < NET["lat"][i] < 55.1 and 5.8 < NET["lon"][i] < 15.1]
    return jsonify(first=dates[0], last=dates[-1], date=DEMO_DATE if DEMO_DATE in dates else dates[len(dates) // 2],
                   origin=station(P.router.find("Frankfurt (Oder)")), target=station(P.router.find("Erlangen")),
                   dots=[[round(float(NET["lat"][i]), 2), round(float(NET["lon"][i]), 2)] for i in in_germany])


def station(i):
    return dict(id=int(i), name=P.names[i], lat=round(float(NET["lat"][i]), 4), lon=round(float(NET["lon"][i]), 4))


@app.get("/api/stations")
def stations():
    q = norm(request.args.get("q", ""))
    if len(q) < 2:
        return jsonify([])
    starts = [i for n, i in SEARCHABLE if n.startswith(q)][:8]
    inside = [i for n, i in SEARCHABLE if q in n and not n.startswith(q)][:8]
    return jsonify([station(i) for i in (starts + inside)[:8]])


@app.post("/api/plan")
def plan():
    b = request.get_json(force=True)
    try:
        origin, target, date = int(b["origin"]), int(b["target"]), str(b["date"]).replace("-", "")
        start, window = int(b["start"]), min(360, max(0, int(b.get("window", 120))))
        prefs = Preferences(hour_value=min(100.0, max(0.0, float(b.get("hour_value", 12)))),
                            ticket=b.get("ticket", "saver"), card=b.get("card", "none"),
                            max_changes=int(b.get("max_changes", 6)),
                            max_price=None if b.get("max_price") in (None, "") else float(b["max_price"]))
        prices = {str(k): float(v) for k, v in (b.get("prices") or {}).items()}
        valid = (0 <= origin < len(P.names) and 0 <= target < len(P.names) and 0 <= start < 1440
                 and prefs.ticket in ("early", "saver", "flex") and prefs.card in ("none", "bc25", "bc50"))
    except (KeyError, TypeError, ValueError):
        valid = False
    if not valid:
        return jsonify(error="invalid"), 400
    if date not in NET["dates"]:
        return jsonify(error="date"), 400
    if origin == target:
        return jsonify(error="same"), 400
    out = P.plan(origin, target, date, start, window, prefs, prices)
    search_id = b.get("search_id") or uuid.uuid4().hex
    if not b.get("search_id"):
        log(search_id=search_id, kind="search")
    return jsonify(search_id=search_id, found=out["found"], options=[option(o) for o in out["options"]])


def option(o):
    j = o["journey"]
    return dict(
        key=o["key"], tags=o["tags"], dep=j.dep, arr=j.arr, duration=j.duration, price=o["price"], own_price=o["own_price"],
        works=round(o["works"], 5), expected_delay=round(o["expected_delay"]), total=round(o["total"], 1), saved=o["saved"],
        paid_km=round(j.paid_km),
        legs=[dict(line=l.line, paid=l.paid, frm=P.names[l.frm], to=P.names[l.to], dep=l.dep, arr=l.arr,
                   path=[[round(float(NET["lat"][s]), 3), round(float(NET["lon"][s]), 3)] for s in l.stops]) for l in j.legs],
        changes=[dict(at=c["at"], minutes=c["minutes"], walk=c["walk"], miss=round(c["miss"], 3), lost=c["fallback"]["lost"],
                      arr=c["fallback"]["arr"], delay=c["fallback"]["delay"], extra=c["fallback"]["extra"])
                 for c in o["changes"]])


@app.post("/api/choose")
def choose():
    b = request.get_json(force=True)
    try:
        num = lambda v: None if v is None else float(v)
        log(search_id=str(b["search_id"])[:64], kind="choose", is_best=int(bool(b.get("is_best"))),
            minutes_saved=num(b.get("minutes_saved")), euros_saved=num(b.get("euros_saved")))
    except (KeyError, TypeError, ValueError):
        return jsonify(error="invalid"), 400
    return jsonify(ok=True)


@app.get("/api/metrics")
def metrics():
    if not (ROOT / "data" / "events.db").exists():
        return jsonify({})
    with sqlite3.connect(ROOT / "data" / "events.db") as db:
        db.row_factory = sqlite3.Row
        return jsonify(dict(db.execute((ROOT / "sql" / "product_metrics.sql").read_text()).fetchone()))


if __name__ == "__main__":
    # Warm up so that the first search is fast
    P.plan(P.router.find("Frankfurt (Oder)"), P.router.find("Erlangen"), DEMO_DATE if DEMO_DATE in NET["dates"] else NET["dates"][0], 480)
    app.run(port=int(os.environ.get("PORT", 4985)), threaded=False)
