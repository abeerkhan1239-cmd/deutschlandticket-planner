"""Checks on the real timetable, risk model and advice. Needs data/network.pkl and data/risk.pkl."""
import heapq
from collections import defaultdict

import numpy as np
import pytest

from planner.advise import Planner, Preferences

DATE = "20270112"


@pytest.fixture(scope="module")
def planner():
    return Planner()


def dijkstra_arrival(router, origin, target, start, regional):
    """Plain time-dependent Dijkstra over (station, train) states, written independently."""
    d = router.day(DATE)
    sel = np.where((d["dep"] >= start) & (d["dep"] < start + 1100) & (~d["paid"] | (not regional)))[0]
    follow, leave, last = {}, defaultdict(list), {}
    for h in sel.tolist():
        run = int(d["run"][h])
        if run in last:
            follow[last[run]] = h
        last[run] = h
        if d["board"][h]:
            leave[int(d["frm"][h])].append((int(d["dep"][h]), h))
    heap, seen, ready = [(start, -1, origin)], set(), {}
    while heap:
        time, hop, station = heapq.heappop(heap)
        if station == target:
            return time
        if hop >= 0:                                   # sitting on a train that just arrived
            if hop in seen:
                continue
            seen.add(hop)
            if hop in follow:
                n = follow[hop]
                heapq.heappush(heap, (int(d["arr"][n]), n, int(d["to"][n]) if d["alight"][n] else -1))
            if station < 0:
                continue
            places = [(station, time + int(router.change[station]))]
            places += [(w, time + m) for w, m in router.walks.get(station, ())]
        else:
            places = [(station, time)] + [(w, time + m) for w, m in router.walks.get(station, ())]
        for place, at in places:
            if place == target and place != station:
                heapq.heappush(heap, (at, -1, target))
            if at >= ready.get(place, 1e9):
                continue
            for dep, h in leave[place]:
                if at <= dep < ready.get(place, 1e9):
                    heapq.heappush(heap, (int(d["arr"][h]), h, int(d["to"][h]) if d["alight"][h] else -1))
            ready[place] = at
    return None


@pytest.mark.parametrize("a,b", [("Frankfurt (Oder)", "Erlangen"), ("Potsdam Hbf", "Göttingen"),
                                 ("Leipzig Hbf", "Ulm Hbf"), ("Kassel-Wilhelmshöhe", "Rostock Hbf")])
@pytest.mark.parametrize("regional", [False, True])
def test_earliest_arrival_matches_dijkstra(planner, a, b, regional):
    r = planner.router
    q = r.query(r.find(a), r.find(b), DATE, 480)
    assert q.earliest(r.find(a), 480, regional) == dijkstra_arrival(r, r.find(a), r.find(b), 480, regional)


def test_deutschlandticket_routes_cost_nothing_extra(planner):
    r = planner.router
    out = planner.plan(r.find("Frankfurt (Oder)"), r.find("Erlangen"), DATE, 480)
    for o in out["options"]:
        assert (o["price"] == 0) == (not any(l.paid for l in o["journey"].legs))
        assert 0 <= o["works"] <= 1


def test_preferences_move_the_recommendation(planner):
    r = planner.router
    trip = (r.find("Frankfurt (Oder)"), r.find("Erlangen"), DATE, 480, 120)
    thrifty = planner.plan(*trip, prefs=Preferences(hour_value=0))["options"][0]
    hurried = planner.plan(*trip, prefs=Preferences(hour_value=60))["options"][0]
    assert thrifty["price"] == 0
    assert hurried["journey"].duration < thrifty["journey"].duration


def test_longer_buffer_is_safer(planner):
    risk = planner.risk
    a, b = risk.dist("arr", "regional", 600), risk.dist("dep", "long", 600)
    p = [risk.miss(a, b, m, 3) for m in range(0, 60, 5)]
    assert all(x >= y for x, y in zip(p, p[1:]))


def test_miss_probability_by_simulation(planner):
    risk, rng = planner.risk, np.random.default_rng(1)
    a, b = risk.dist("arr", "regional", 600), risk.dist("dep", "long", 600)
    draw = lambda p: rng.choice(len(p), 400_000, p=np.asarray(p, float) / np.sum(p, dtype=float))
    x, y = draw(a), draw(b)
    missed = (x == 96) | (y == 96) | (x + 3 > y + 10)
    saved = risk.t.pop("calibration")
    try:
        assert risk.miss(a, b, 10, 3) == pytest.approx(missed.mean(), abs=0.004)
    finally:
        risk.t["calibration"] = saved


def test_lost_ticket_rule(planner):
    """Regional to ICE on a saver ticket: ticket lost. Flexible ticket: never lost."""
    r = planner.router
    trip = (r.find("Frankfurt (Oder)"), r.find("Erlangen"), DATE, 480, 120)
    for ticket in ("saver", "flex"):
        q, js = planner.routes(*trip)
        for j in js:
            row = planner.assess(q, j, Preferences(ticket=ticket), {})
            for k, c in enumerate(row["changes"]):
                direct = not j.legs[k].paid and j.legs[k + 1].paid
                if ticket == "flex":
                    assert not c["fallback"]["lost"]
                elif direct:
                    assert c["fallback"]["lost"]


def test_real_price_applies_to_every_route_on_the_same_train(planner):
    r = planner.router
    trip = (r.find("Frankfurt (Oder)"), r.find("Erlangen"), DATE, 480, 120)
    best = planner.plan(*trip)["options"][0]
    paid = [l.trip for l in best["journey"].legs if l.paid]
    assert paid
    again = planner.plan(*trip, prices={best["key"]: 90.0})["options"]
    for o in again:
        if [l.trip for l in o["journey"].legs if l.paid] == paid:
            assert o["own_price"] and o["price"] > 60
