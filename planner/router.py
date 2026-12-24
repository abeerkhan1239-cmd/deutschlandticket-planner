"""Multi-criteria route search (Operations Research: multi-objective shortest path).

A label is one way of reaching a station. It has four objectives:
    arrival (earlier), departure (later), trains used (fewer), paid km (fewer)
A label survives only if no other label at that station is at least as good on all four
(Pareto dominance). Trains are scanned in departure order, so each hop is looked at once
(Connection Scan Algorithm); the loops themselves are in kernels.py. Two bounds keep the search small:
    - hops that cannot be reached in time, or cannot reach the destination in time, are cut
    - labels that cannot beat a journey already found are cut (branch and bound)

The paid distance is an objective, not the fare itself: the fare rises with distance, so the
cheapest journey under ANY rising fare formula is always among the results.
"""
import pickle
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra

from . import kernels
from .kernels import INF

DAY = 1440


@dataclass
class Leg:
    line: str
    operator: str
    paid: bool
    frm: int
    to: int
    dep: int
    arr: int
    km: float
    trip: int
    stops: list = field(default_factory=list)


@dataclass
class Journey:
    legs: list
    dep: int
    arr: int
    paid_km: float

    @property
    def duration(self):
        return self.arr - self.dep

    @property
    def transfers(self):
        return len(self.legs) - 1

    @property
    def key(self):
        return tuple((l.trip, l.frm, l.to) for l in self.legs)


class Router:
    def __init__(self, net):
        self.net = net
        self.change = np.asarray(net["change"])
        self.walks = net["walks"]
        self.line = net["trips"].route_short_name.to_dict()
        self.operator = net["trips"].agency_name.to_dict()
        self.n = len(net["station_name"])
        c = net["conns"]
        n_trip = int(c["trip"].max()) + 1
        self.trip_paid = np.zeros(n_trip, bool)
        self.trip_paid[net["trips"].index[net["trips"].paid]] = True
        self.trip_dates = net["trips"].dates
        self.n_runs = 3 * n_trip       # a train is a new "run" on each service day
        ptr = np.cumsum([0] + [len(self.walks.get(s, ())) for s in range(self.n)])
        flat = [x for s in range(self.n) for x in self.walks.get(s, ())]
        self.w = (ptr, np.array([x[0] for x in flat], np.int64), np.array([x[1] for x in flat], np.int64))
        self._bounds = lru_cache(maxsize=64)(self._bounds_raw)
        self.day = lru_cache(maxsize=3)(self._day_raw)
        # Fastest hop ever scheduled between two neighbouring stations, plus walks
        f, t, w = [c["frm"]], [c["to"]], [np.maximum(c["arr"] - c["dep"], 0) + 0.001]
        for s, lst in self.walks.items():
            for r, m in lst:
                f.append([s]); t.append([r]); w.append([m])
        f, t, w = map(np.concatenate, (f, t, w))
        o = np.lexsort((w, t, f)); f, t, w = f[o], t[o], w[o]
        first = np.r_[True, (f[1:] != f[:-1]) | (t[1:] != t[:-1])]
        self.graph = coo_matrix((w[first], (f[first], t[first])), shape=(self.n, self.n)).tocsr()

    @classmethod
    def load(cls, path=Path(__file__).resolve().parent.parent / "data" / "network.pkl"):
        with open(path, "rb") as fh:
            return cls(pickle.load(fh))

    def find(self, name):
        """Station number for an exact name (the busiest one if several share it)."""
        hits = [i for i, n in enumerate(self.net["station_name"]) if n == name]
        if not hits:
            raise KeyError(name)
        return max(hits, key=lambda i: self.net["per_day"][i])

    def _bounds_raw(self, station, reverse):
        g = self.graph.T.tocsr() if reverse else self.graph
        return np.floor(dijkstra(g, indices=station))

    def _day_raw(self, date):
        """All hops from 00:00 on `date` until noon two days later, in departure order."""
        c, parts = self.net["conns"], []
        d = np.datetime64(f"{date[:4]}-{date[4:6]}-{date[6:]}")
        for shift in (-1, 0, 1):
            day = str(d + shift).replace("-", "")
            runs = np.zeros(len(self.trip_paid), bool)
            runs[self.trip_dates.index[self.trip_dates.map(lambda s: day in s)]] = True
            idx = np.where(runs[c["trip"]])[0]
            dep = c["dep"][idx] + shift * DAY
            ok = (dep >= 0) & (dep < 2.5 * DAY)
            idx, dep = idx[ok], dep[ok]
            parts.append((idx, dep, c["arr"][idx] + shift * DAY, c["trip"][idx] * 3 + shift + 1))
        idx, dep, arr, run = map(np.concatenate, zip(*parts))
        o = np.argsort(dep, kind="stable")   # stable: stops of one train stay in order
        idx = idx[o]
        return dict(dep=dep[o], arr=arr[o], run=run[o], frm=c["frm"][idx], to=c["to"][idx], km=c["km"][idx],
                    board=c["board"][idx], alight=c["alight"][idx], paid=self.trip_paid[c["trip"][idx]])

    def query(self, origin, target, date, start, window=0):
        """Prepare one trip request: which hops matter, and the exact time-to-go from each."""
        return Query(self, origin, target, date, start, window)

    def search(self, origin, target, date, start, window=0, **kw):
        return self.query(origin, target, date, start, window).journeys(**kw)

    def _scan(self, origin, target, start, window, extra, max_transfers, eps, i, best, d):
        cols = [d[k][i] for k in ("run", "frm", "to", "dep", "arr", "km", "paid", "board", "alight")]
        cap = 400_000
        while True:
            L, P, nxt, g = kernels.scan(*cols, best, self.change, *self.w, origin, target, start, window, extra,
                                        max_transfers + 1, eps, self.n, self.n_runs, cap)
            if g != -2:
                break
            cap *= 4
        out = []
        while g >= 0:
            out.append(self._unpack(g, L, P, d, i))
            g = nxt[g]
        return sorted(out, key=lambda j: (j.arr, j.transfers))

    def _unpack(self, goal, L, P, d, i):
        legs, e = [], goal
        while e >= 0:
            parent, run, b, a = P[e]
            hops = i[b:a + 1]
            hops = hops[d["run"][hops] == run]
            trip = int(run // 3)
            legs.append(Leg(self.line[trip], self.operator[trip], bool(self.trip_paid[trip]),
                            int(d["frm"][hops[0]]), int(d["to"][hops[-1]]), int(d["dep"][hops[0]]),
                            int(d["arr"][hops[-1]]), float(d["km"][hops].sum()), trip,
                            [int(d["frm"][hops[0]])] + d["to"][hops].tolist()))
            e = parent
        return Journey(legs[::-1], int(L[goal, 3]), int(L[goal, 0]), float(L[goal, 2]))


class Profile:
    """Earliest arrival at the target from any station at any time (backward scan)."""

    def __init__(self, router, target, d, i):
        cols = [d[k][i] for k in ("run", "frm", "to", "dep", "arr", "board", "alight")]
        self.best, *self.table = kernels.profile(*cols, router.change, *router.w, target, router.n, router.n_runs)

    def after(self, station, time):
        return kernels.after(*self.table, station, time)


class Query:
    def __init__(self, router, origin, target, date, start, window=0, max_hours=30):
        self.r, self.origin, self.target, self.start, self.window = router, origin, target, start, window
        r, d = router, router.day(date)
        from_o, to_t = r._bounds(origin, False), r._bounds(target, True)
        self.ok = np.isfinite(to_t[origin])
        if not self.ok:
            return
        # Generous horizon first: regional trains can take three times as long as the fastest route
        hours = min(max_hours, 8 + 3 * to_t[origin] / 60)
        end = start + window + int(hours * 60)
        lo, hi = np.searchsorted(d["dep"], [start, end + 1])
        s = slice(lo, hi)
        keep = (d["dep"][s] >= start + from_o[d["frm"][s]]) & (d["arr"][s] + to_t[d["to"][s]] <= end)
        self.i, self.d = np.where(keep)[0] + lo, d
        self.all = Profile(r, target, d, self.i)
        self.regional = Profile(r, target, d, self.i[~d["paid"][self.i]])

    def earliest(self, station, time, dticket_only=False):
        p = self.regional if dticket_only else self.all
        best = p.after(station, time)
        for w, m in self.r.walks.get(station, ()):
            best = min(best, time + m if w == self.target else p.after(w, time + m))
        return None if best == INF else best

    def journeys(self, *, extra=0, max_transfers=7, dticket_only=False, slack=90, eps_km=5.0, limit=None):
        """All Pareto-optimal journeys leaving between start and start+window.

        extra    minutes added to every change (a more relaxed plan)
        slack    how much later than the best regional-only journey still counts as an answer
        """
        if not self.ok:
            return []
        if limit is None:
            last = self.start + self.window
            limit = self.earliest(self.origin, last, True) or self.earliest(self.origin, last)
            if limit is None:
                limit = self.earliest(self.origin, self.start) or 0
            limit += slack + 3 * extra
        best = self.all.best
        keep = best <= limit
        if dticket_only:
            keep &= ~self.d["paid"][self.i]
        return self.r._scan(self.origin, self.target, self.start, self.window, extra, max_transfers,
                            eps_km, self.i[keep], best[keep], self.d)
