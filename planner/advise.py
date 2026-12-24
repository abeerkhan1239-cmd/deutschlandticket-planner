"""From routes to advice: price, missed-connection risk, what happens if it goes wrong, and a
recommendation that fits the traveller.

Every journey gets one number, its total cost in euro:

    ticket + time * value of an hour + changes * comfort penalty
           + expected cost of missed connections (extra time and lost tickets)

The recommendation is the journey with the lowest total cost.
"""
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from .fares import Fares
from .risk import Risk, category
from .router import INF, Profile, Router

BUFFERS = (0, 5, 12)     # extra minutes per change: the search is run tight, normal and relaxed


@dataclass(frozen=True)
class Preferences:
    hour_value: float = 12.0        # euro a traveller would pay to arrive one hour sooner
    change_penalty: float = 3.0     # euro-equivalent annoyance per change
    ticket: str = "saver"           # early | saver | flex
    card: str = "none"              # none | bc25 | bc50
    max_changes: int = 6
    max_price: float | None = None


class Planner:
    def __init__(self, router=None, risk=None, fares=None):
        self.router = router or Router.load()
        self.risk = risk or Risk.load()
        self.fares = fares or Fares.load()
        self.names = self.router.net["station_name"]
        self.eva = [self.risk.station_id(n) for n in self.names]
        self.routes = lru_cache(maxsize=64)(self._routes)

    def _routes(self, origin, target, date, start, window):
        q = self.router.query(origin, target, date, start, window)
        found = {}
        for extra in BUFFERS:
            for j in q.journeys(extra=extra):
                found.setdefault(j.key, j)
        return q, list(found.values())

    # ---- risk ------------------------------------------------------------------------------
    def changes(self, journey):
        out = []
        for a, b in zip(journey.legs, journey.legs[1:]):
            walk = 0
            if a.to != b.frm:
                walk = dict(self.router.walks.get(a.to, ()))[b.frm]
            need = max(3, int(self.router.change[b.frm]) - 2) if not walk else walk
            arr = self.risk.dist("arr", category(a.line, a.paid), a.arr, self.eva[a.to], a.line if not a.paid else "")
            dep = self.risk.dist("dep", category(b.line, b.paid), b.dep, self.eva[b.frm], b.line if not b.paid else "")
            out.append(dict(station=b.frm, at=self.names[b.frm], minutes=b.dep - a.arr, walk=walk,
                            miss=self.risk.miss(arr, dep, b.dep - a.arr, need)))
        return out

    def fallback(self, q, journey, k, prefs, price):
        """If change k fails: when do you arrive, and what does it cost on top?

        A Deutschlandticket and a separate ICE ticket are two contracts (bahn.de FAQ). If a late
        regional train makes you miss a train-specific ICE ticket, that ticket is worthless.
        Between two long-distance trains on one ticket, DB lets you take the next one.
        """
        legs, station, now = journey.legs, journey.legs[k + 1].frm, journey.legs[k + 1].dep + 1
        rest = legs[k + 1:]
        first_paid = next((l for l in rest if l.paid), None)
        regional = q.earliest(station, now, dticket_only=True)
        anything = q.earliest(station, now)
        if anything is None:
            return dict(arr=None, delay=600, extra=0.0, lost=False)
        if first_paid is None:
            arr = regional if regional is not None else anything
            return dict(arr=arr, delay=max(0, arr - journey.arr), extra=0.0, lost=False)
        if prefs.ticket == "flex" or legs[k].paid and rest[0].paid:
            return dict(arr=anything, delay=max(0, anything - journey.arr), extra=0.0, lost=False)
        if first_paid is not rest[0]:
            there = self._reach(q, first_paid.frm).after(station, now)
            if there + int(self.router.change[first_paid.frm]) <= first_paid.dep:
                return dict(arr=journey.arr, delay=0, extra=0.0, lost=False)
        # Ticket lost: carry on with regional trains, or buy a new flexible ticket
        new = self.fares.price(sum(l.km for l in rest if l.paid), "flex", prefs.card)
        options = [dict(arr=anything, delay=max(0, anything - journey.arr), extra=new, lost=True)]
        if regional is not None:
            options.append(dict(arr=regional, delay=max(0, regional - journey.arr), extra=0.0, lost=True))
        return min(options, key=lambda o: o["extra"] + o["delay"] / 60 * prefs.hour_value)

    def _reach(self, q, station):
        cache = q.__dict__.setdefault("reach", {})
        if station not in cache:
            i = q.i[~q.d["paid"][q.i]]
            cache[station] = Profile(self.router, station, q.d, i)
        return cache[station]

    # ---- advice ----------------------------------------------------------------------------
    def assess(self, q, j, prefs, prices):
        """prices: {trains_of(journey): real price / estimate}. A price seen for one route also
        corrects every other route on the same long-distance trains."""
        ratio = prices.get(trains_of(j))
        price = round(self.fares.price(j.paid_km, prefs.ticket, prefs.card) * (1 if ratio is None else ratio), 2)
        changes, ok, delay, extra = self.changes(j), 1.0, 0.0, 0.0
        for k, c in enumerate(changes):
            f = self.fallback(q, j, k, prefs, price)
            c.update(fallback=f, protected=not f["lost"])
            delay += ok * c["miss"] * f["delay"]
            extra += ok * c["miss"] * f["extra"]
            ok *= 1 - c["miss"]
        total = (price + j.duration / 60 * prefs.hour_value + j.transfers * prefs.change_penalty
                 + extra + delay / 60 * prefs.hour_value)
        return dict(key=key_of(j), journey=j, price=price, own_price=ratio is not None, changes=changes,
                    works=ok, expected_delay=delay, expected_extra=extra, total=total)

    def plan(self, origin, target, date, start, window=120, prefs=Preferences(), prices=None):
        q, journeys = self.routes(origin, target, date, start, window)
        seen = {}
        for j in journeys:
            if key_of(j) in (prices or {}) and j.paid_km:
                seen[trains_of(j)] = prices[key_of(j)] / self.fares.price(j.paid_km, prefs.ticket, prefs.card)
        rows = [self.assess(q, j, prefs, seen) for j in journeys if j.transfers <= prefs.max_changes]
        if prefs.max_price is not None:
            rows = [r for r in rows if r["price"] <= prefs.max_price]
        if not rows:
            return dict(options=[], found=len(journeys))
        rows.sort(key=lambda r: r["total"])
        minutes = lambda r: r["journey"].duration
        fastest = min(rows, key=lambda r: (minutes(r), r["total"]))
        free = [r for r in rows if r["price"] == 0]
        picks = [("best", rows[0]), ("fastest", fastest)]
        if free:
            picks.append(("ticket_only", free[0]))
        # Safest of the sensible ones (at most half as long again as the fastest), in steps of 5%
        sensible = [r for r in rows if minutes(r) <= 1.5 * minutes(fastest)]
        picks.append((None, max(sensible, key=lambda r: (round(r["works"] * 20), -r["total"]))))
        chosen = {}
        for tag, r in picks:
            tags = chosen.setdefault(r["key"], dict(r, tags=[]))["tags"]
            if tag:
                tags.append(tag)
        # Fill up with good alternatives that are really different from what is already shown
        for r in rows:
            if len(chosen) >= 6:
                break
            if r["key"] not in chosen and all(different(r, c) for c in chosen.values()):
                chosen[r["key"]] = dict(r, tags=[])
        options = sorted(chosen.values(), key=lambda r: r["total"])
        max(options, key=lambda r: (r["works"], -r["total"]))["tags"].append("safest")
        reference = free[0]["journey"].duration if free else None
        for r in options:
            r["saved"] = reference - minutes(r) if reference is not None else None
        return dict(options=options, found=len(journeys))


def key_of(j):
    return "-".join(f"{l.trip}.{l.frm}.{l.to}" for l in j.legs)


def trains_of(j):
    return tuple(l.trip for l in j.legs if l.paid)


def different(a, b):
    ja, jb = a["journey"], b["journey"]
    return abs(a["price"] - b["price"]) >= 5 or abs(ja.duration - jb.duration) >= 25 or abs(ja.dep - jb.dep) >= 40
