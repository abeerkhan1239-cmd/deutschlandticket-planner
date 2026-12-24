"""How much long-distance train do you really need?

For 60 random city pairs: all best routes between 08:00 and 10:00 on a normal Tuesday, then how much
of the possible time saving is reached when only part of the distance is ridden on ICE/IC.
Uses timetable distances only, so the result does not depend on the fare estimate.

    python benchmark.py
"""
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from planner.advise import Planner, Preferences
from planner.network import metres

DATE, START, WINDOW = "20270112", 480, 120
SHARES = [0, .1, .2, .3, .4, .5, .6, .7, .8, .9, 1.0]
OUT = Path(__file__).parent / "results"
CITIES = """Berlin Hbf|Hamburg Hbf|München Hbf|Köln Hbf|Frankfurt(Main)Hbf|Stuttgart Hbf|Düsseldorf Hbf|Leipzig Hbf
Dortmund Hbf|Essen Hbf|Bremen Hbf|Dresden Hbf|Hannover Hbf|Nürnberg Hbf|Duisburg Hbf|Bochum Hbf|Bielefeld Hbf|Bonn Hbf
Mannheim Hbf|Karlsruhe Hbf|Augsburg Hbf|Braunschweig Hbf|Kiel Hbf|Aachen Hbf|Halle(Saale)Hbf|Magdeburg Hbf
Freiburg(Breisgau) Hbf|Erfurt Hbf|Mainz Hbf|Rostock Hbf|Kassel-Wilhelmshöhe|Potsdam Hbf|Osnabrück Hbf|Heidelberg Hbf
Regensburg Hbf|Ingolstadt Hbf|Würzburg Hbf|Ulm Hbf|Göttingen|Koblenz Hbf|Jena Paradies|Erlangen|Frankfurt (Oder)|Cottbus Hbf
Münster(Westf)Hbf|Lübeck Hbf|Chemnitz Hbf|Schwerin Hbf|Bamberg|Fulda"""
planner = None


def pairs(names, lat, lon):
    rng, ids, out = np.random.default_rng(7), [], []
    for c in CITIES.replace("\n", "|").split("|"):
        hits = [i for i, n in enumerate(names) if n == c]
        if hits:
            ids.append(hits[0])
        else:
            print("not in timetable:", c)
    while len(out) < 60:
        a, b = rng.choice(ids, 2, replace=False)
        if 150_000 < metres(lat[a], lon[a], lat[b], lon[b]) < 550_000 and (a, b) not in out:
            out.append((a, b))
    return [(int(a), int(b)) for a, b in out]


def one(pair):
    global planner
    planner = planner or Planner()
    _, js = planner.routes(*pair, DATE, START, WINDOW)
    free, name = [j for j in js if j.paid_km == 0], planner.names
    row = dict(start=name[pair[0]], goal=name[pair[1]])
    if not free or not js:
        return dict(row, note="no regional-only route")
    fast = min(js, key=lambda j: (j.duration, j.paid_km))
    slow = min(free, key=lambda j: j.duration)
    row.update(regional_min=slow.duration, fastest_min=fast.duration, fastest_km=round(fast.paid_km))
    if fast.paid_km == 0 or slow.duration - fast.duration < 30:
        return dict(row, note="ICE saves under 30 minutes")
    for s in SHARES:
        best = min(j.duration for j in js if j.paid_km <= s * fast.paid_km + 1e-6)
        row[f"share_{int(s * 100)}"] = (slow.duration - best) / (slow.duration - fast.duration)
    best = planner.plan(*pair, DATE, START, WINDOW, Preferences())["options"][0]
    row.update(best_min=best["journey"].duration, best_price=best["price"], best_paid_km=round(best["journey"].paid_km),
               fastest_price=planner.fares.price(fast.paid_km), best_works=round(best["works"], 3))
    return row


if __name__ == "__main__":
    from planner.router import Router
    net = Router.load().net
    todo = pairs(net["station_name"], net["lat"], net["lon"])
    with ProcessPoolExecutor(3) as pool:
        df = pd.DataFrame(list(pool.map(one, todo, chunksize=5)))
    df.to_csv(OUT / "benchmark.csv", index=False)
    ok = df[df.get("note").isna()] if "note" in df else df
    q = {s: ok[f"share_{int(s * 100)}"].quantile([.25, .5, .75]).round(3).tolist() for s in SHARES}
    mixed = ok[(ok.best_paid_km > 0) & (ok.best_paid_km < .9 * ok.fastest_km)]
    out = dict(pairs=len(df), usable=len(ok), median_regional_min=float(ok.regional_min.median()),
               median_fastest_min=float(ok.fastest_min.median()), share_of_saving=q,
               recommended=dict(regional_only=int((ok.best_paid_km == 0).sum()), mixed=len(mixed),
                                full_ice=int((ok.best_paid_km >= .9 * ok.fastest_km).sum())),
               mixed_median=dict(extra_minutes=float((mixed.best_min - mixed.fastest_min).median()),
                                 euros_saved=float((mixed.fastest_price - mixed.best_price).median())))
    (OUT / "benchmark.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out)); print(df.note.value_counts() if "note" in df else "")
