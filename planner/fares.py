"""Estimated long-distance fares. There is no open DB price feed, so this is an ESTIMATE.

`python -m planner.fares` fits  price = c * km^p  to the median and lowest bahn.de prices that
zug-ticket-kaufen.de published for 36 routes (2,982 price checks, March to July 2026, 2nd class,
no BahnCard, booked 1 to 3 days ahead, CC BY-SA 4.0). km is the straight-line distance between
the stops of the long-distance trains, taken from this project's own timetable.

"flex" has no fit: vzbv recorded 99.90 to 185.10 euro for Berlin-Cologne in 2025, and the
middle of that range (142.50 euro) is scaled with distance.
"""
import csv
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
FIT = ROOT / "results" / "fare_fit.json"
FLOOR = 6.99                         # cheapest long-distance fare DB advertises, December 2026
CARDS = {"none": 1.0, "bc25": 0.75, "bc50": 0.75}      # BahnCard 50 gives 25% on saver fares
CARDS_FLEX = {"none": 1.0, "bc25": 0.75, "bc50": 0.5}


class Fares:
    def __init__(self, params):
        self.p = params

    @classmethod
    def load(cls):
        return cls(json.loads(FIT.read_text()))

    def price(self, km, ticket="saver", card="none"):
        """ticket: early (lucky, cheapest seen) | saver (typical, tied to one train) | flex (any train)"""
        if km <= 0:
            return 0.0
        q = self.p[ticket]
        base = q["c"] * km ** q["p"]
        cards = CARDS_FLEX if ticket == "flex" else CARDS
        return round(max(FLOOR * cards[card], base * cards[card]), 2)


def fit():
    from .router import Router
    r = Router.load()
    rows = list(csv.DictReader(open(ROOT / "data" / "fares_2026.csv")))
    km = []
    for row in rows:
        js = r.search(r.find(row["from"]), r.find(row["to"]), "20270112", 480, 180, max_transfers=3)
        fast = [j for j in js if j.paid_km > 0]
        km.append(min(fast, key=lambda j: j.duration + 20 * j.transfers).paid_km)
    km, out = np.array(km), {}
    for ticket, col in (("saver", "median"), ("early", "lowest")):
        y = np.array([float(x[col]) for x in rows])
        p, logc = np.polyfit(np.log(km), np.log(y), 1)
        err = np.array([abs(np.exp(np.polyval(np.polyfit(np.log(np.delete(km, i)), np.log(np.delete(y, i)), 1),
                                              np.log(km[i]))) - y[i]) for i in range(len(y))])
        out[ticket] = dict(c=float(np.exp(logc)), p=float(p), typical_error_eur=round(float(np.median(err)), 2),
                           mean_error_eur=round(float(err.mean()), 2), routes=len(y))
    bk = km[[i for i, x in enumerate(rows) if (x["from"], x["to"]) == ("Berlin Hbf", "Köln Hbf")][0]]
    out["flex"] = dict(c=float(142.5 / bk), p=1.0)
    FIT.write_text(json.dumps(out, indent=1))
    f = Fares(out)
    print(json.dumps(out), [(k, f.price(k, "early"), f.price(k), f.price(k, "flex")) for k in (60, 150, 300, 500)])


if __name__ == "__main__":
    fit()
