"""How likely is a missed connection?

A change is missed when   arrival delay + minutes needed to change > planned buffer + departure delay
or when either train is cancelled. Both delays come from real October 2026 delays, as full
distributions rather than averages, because it is the long tail that breaks connections.

A station or line with few observations is pulled towards the average for its train type
(shrinkage), so rare lines and one-off disruptions do not produce extreme values.

Fit:  python -m planner.risk fit
Tune: python -m planner.risk tune     (smoothing and calibration, on 1-10 November)
Test: python -m planner.risk test     (11-30 November, used for neither)
"""
import json
import pickle
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "risk.pkl"
LOW, HIGH = -5, 90
BINS = HIGH - LOW + 1            # plus one last slot for "cancelled"
# Observations at which local data weighs as much as the average of its train type.
# The result barely changes between 50 and 200, see tune().
SHRINK_DELAY, SHRINK_CANCEL = 200, 200
# A line with more cancellations than this was closed (engineering works), not unreliable. Closures
# end, and future timetables already contain planned ones, so the average rate is used instead.
CLOSURE = 0.30
LEVELS = ("type", "station", "line")


def daypart(minute):
    """Night, morning, midday, afternoon, evening"""
    return int(np.searchsorted([300, 600, 900, 1140], minute % 1440, side="right"))


def norm(name):
    name = name.lower().replace("ß", "ss").replace("hauptbahnhof", "hbf")
    name = re.sub(r"^(s\+u|s|u)\s+", "", name)
    return re.sub(r"[^a-z0-9äöü]", "", name)


def squeeze(p, ab):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return 1 / (1 + np.exp(-(ab[0] + ab[1] * np.log(p / (1 - p)))))


def histogram(con, src, keys, until=None):
    sql = (ROOT / "sql" / "delay_histograms.sql").read_text().replace("{src}", str(src)).replace("{keys}", keys)
    if until:
        sql = sql.replace("FROM events", f"FROM events WHERE plan < TIMESTAMP '{until}'")
    df = con.execute(sql).df()
    cols = [c for c in df.columns if c not in ("bin", "n")]
    codes = df.groupby(cols, sort=False).ngroup().to_numpy()
    table = np.zeros((codes.max() + 1, BINS + 1), np.float32)
    slot = np.where(df.bin == 999, BINS, df.bin - LOW).astype(int)
    np.add.at(table, (codes, slot), df.n.to_numpy())
    keys_ = df[cols].drop_duplicates().itertuples(index=False, name=None)
    return {k: table[i] for i, k in enumerate(keys_)}


class Risk:
    def __init__(self, tables, shrink=None, closure_rule=True):
        self.closure_rule = closure_rule
        self.t = tables
        self.kd, self.kc = shrink or (SHRINK_DELAY, SHRINK_CANCEL)
        self.cache = {}

    @classmethod
    def load(cls):
        with open(OUT, "rb") as fh:
            return cls(pickle.load(fh))

    def dist(self, side, cat, minute, eva=None, line="", level="line"):
        """Probability of each delay (last slot: cancelled) for one train at one station."""
        key = (side, cat, daypart(minute), eva, line, level)
        if key in self.cache:
            return self.cache[key]
        if level == "none":
            h = self.t["all"][(side,)]
            p = h / h.sum()
        else:
            h = self.t["type"][(side, cat, daypart(minute))]
            p = h / h.sum()
            steps = [("station", (side, eva, cat)), ("line", (side, eva, cat, line))]
            for name, k in steps[:LEVELS.index(level)]:
                h = self.t[name].get(k)
                if h is not None and (name == "station" or line):
                    p = self.blend(h, p)
        self.cache[key] = p
        return p

    def blend(self, h, prior):
        n, ran = h.sum(), h[:BINS].sum()
        cancel = (h[BINS] + self.kc * prior[BINS]) / (n + self.kc)
        if self.closure_rule and h[BINS] > CLOSURE * n:
            cancel = prior[BINS]
        shape = (h[:BINS] + self.kd * prior[:BINS] / prior[:BINS].sum()) / (ran + self.kd)
        return np.append(shape * (1 - cancel), cancel)

    def miss(self, arr, dep, buffer, need):
        """Probability that the change fails, from two delay distributions."""
        ok_arr, ok_dep = arr[:BINS], dep[:BINS]
        # still caught when dep_delay >= arr_delay + need - buffer
        tail = np.append(np.cumsum(ok_dep[::-1])[::-1], 0.0)
        idx = np.clip(np.arange(BINS) + int(need - buffer), 0, BINS)
        p = float(1 - (ok_arr * tail[idx]).sum())
        ab = self.t.get("calibration")
        return float(squeeze(p, ab)) if ab else p

    def station_id(self, name):
        """Delay data and timetable spell stations differently: "S Ostkreuz" / "Berlin Ostkreuz"."""
        variants = [name, "Berlin " + re.sub(r"^(S\+U|S|U)\s+", "", name), "Berlin-" + name, "Hamburg " + name,
                    name.replace("(M)", "(Main)"), name.replace("(M)", " (Main) "), re.sub(r"\(.*?\)", "", name),
                    re.sub(r"\s*(Bahnhof|Bf|Bhf|Hbf)$", "", name), name + " Hbf"]
        if not re.match(r"(S\+U|S|U)\s", name):
            variants = [v for v in variants if not v.startswith("Berlin") or name.startswith("Berlin")]
        return next((self.t["names"][norm(v)] for v in variants if norm(v) in self.t["names"]), None)


def category(line, paid):
    return "long" if paid else "sbahn" if re.match(r"S\d", line) else "regional"


def tables_from(con, src, until=None):
    clock = "(hour(plan) * 60 + minute(plan))"
    part = f"""CASE WHEN {clock} < 300 THEN 0 WHEN {clock} < 600 THEN 1 WHEN {clock} < 900 THEN 2
               WHEN {clock} < 1140 THEN 3 ELSE 4 END AS part"""
    t = {"all": histogram(con, src, "1 AS one", until), "type": histogram(con, src, f"cat, {part}", until),
         "station": histogram(con, src, "eva, cat", until), "line": histogram(con, src, "eva, cat, line", until)}
    t["all"] = {(k[0],): v for k, v in t["all"].items()}
    t["line"] = {k: v for k, v in t["line"].items() if k[3] and v.sum() >= 20}
    return t


def connections(con, src, every, limit, since, until):
    sql = (ROOT / "sql" / "test_connections.sql").read_text()
    sql = sql.replace("{src}", str(src)).replace("{every}", str(every)).replace("{need}", "3")
    df = con.execute(f"""SELECT * FROM ({sql}) WHERE arr_plan >= TIMESTAMP '{since}' AND arr_plan < TIMESTAMP '{until}'
                         ORDER BY hash(eva, arr_plan, line_out, buffer) LIMIT {limit}""").df()
    df["minute"] = df.arr_plan.dt.hour * 60 + df.arr_plan.dt.minute
    return df


def predict(risk, df, level="line"):
    return np.array([risk.miss(risk.dist("arr", ci, m, e, li, level), risk.dist("dep", co, m + b, e, lo, level), b, 3)
                     for e, ci, li, co, lo, b, m in zip(df.eva, df.cat_in, df.line_in, df.cat_out, df.line_out,
                                                        df.buffer, df.minute)])


def scores(y, p):
    from sklearn.metrics import roc_auc_score
    q = np.clip(p, 1e-4, 1 - 1e-4)
    return dict(brier=round(float(((p - y) ** 2).mean()), 5),
                log_loss=round(float(-(y * np.log(q) + (1 - y) * np.log(1 - q)).mean()), 5),
                auc=round(float(roc_auc_score(y, p)), 4))


def fit():
    import duckdb
    con, src = duckdb.connect(), ROOT / "data" / "stops_2026_10.parquet"
    tables = tables_from(con, src)
    names = con.execute(f"""SELECT station, eva, count(*) n FROM read_parquet('{src}')
                            WHERE station IS NOT NULL GROUP BY ALL ORDER BY n""").fetchall()
    tables["names"] = {norm(s): e for s, e, _ in names}
    with open(OUT, "wb") as fh:
        pickle.dump(tables, fh)
    print({k: len(v) for k, v in tables.items()})


def tune():
    """Compare shrinkage settings, then fit the calibration: raw probabilities are too extreme at
    the top, so they are pulled in with  logit(p) -> a + b * logit(p)."""
    import duckdb
    from scipy.optimize import minimize
    tables = pickle.loads(OUT.read_bytes())
    tables.pop("calibration", None)
    df = connections(duckdb.connect(), ROOT / "data" / "stops_2026_11.parquet", 200, 20000, "2026-11-01", "2026-11-11")
    y, grid = df.missed.to_numpy().astype(float), []
    for kd in (50, 200, 2000):
        for kc in (50, 200, 2000):
            grid.append(dict(delay=kd, cancel=kc, **scores(y, predict(Risk(tables, (kd, kc)), df))))
    raw = predict(Risk(tables), df)

    def loss(ab):
        q = np.clip(squeeze(raw, ab), 1e-6, 1 - 1e-6)
        return -(y * np.log(q) + (1 - y) * np.log(1 - q)).mean()

    tables["calibration"] = tuple(float(v) for v in minimize(loss, [0, 1], method="Nelder-Mead").x)
    OUT.write_bytes(pickle.dumps(tables))
    out = dict(shrinkage=grid, calibration=dict(zip("ab", tables["calibration"])))
    (ROOT / "results" / "risk_tuning.json").write_text(json.dumps(out, indent=1))
    print("\n".join(map(str, grid)), "\ncalibration", tables["calibration"])


def test():
    import duckdb
    import pandas as pd
    df = connections(duckdb.connect(), ROOT / "data" / "stops_2026_11.parquet", 250, 200000,
                     "2026-11-11", "2026-12-01")
    risk, y = Risk.load(), df.missed.to_numpy().astype(float)
    out = {"connections": len(df), "missed_share": round(float(y.mean()), 4), "models": {}}
    label = {"none": "Buffer only", "type": "+ train type and time of day", "station": "+ station", "line": "+ line"}
    for level in ("none", *LEVELS):
        df["p"] = predict(risk, df, level)
        out["models"][label[level]] = scores(y, df.p.to_numpy())
    raw = Risk({k: v for k, v in risk.t.items() if k != "calibration"})
    out["models"]["Full model before calibration"] = scores(y, predict(raw, df))
    df["without_rule"] = predict(Risk(risk.t, closure_rule=False), df)
    out["models"]["Full model without the closure rule"] = scores(y, df.without_rule.to_numpy())
    out["models"]["Always the average"] = dict(brier=round(float(((y.mean() - y) ** 2).mean()), 5))
    stats = dict(predicted=("p", "mean"), actual=("missed", "mean"), n=("p", "size"))
    bins = pd.cut(df.p, [0, .05, .1, .15, .2, .3, .4, .5, .6, 1])
    out["calibration"] = df.groupby(bins, observed=True).agg(**stats).round(4).to_dict("records")
    show = {"long": "ICE/IC", "regional": "Regional", "sbahn": "S-Bahn"}
    kinds = df.cat_in.map(show) + " to " + df.cat_out.map(show)
    out["by_pair"] = df.groupby(kinds).agg(**stats).round(4).to_dict("index")
    b = pd.cut(df.buffer, [2, 5, 8, 12, 16, 20, 30, 45],
               labels=["3-5", "6-8", "9-12", "13-16", "17-20", "21-30", "31-45"])
    table = df.groupby([b, "cat_in"], observed=True).agg(**stats).round(4)
    out["by_buffer"] = [dict(buffer=str(k[0]), arriving=k[1], **v) for k, v in table.to_dict("index").items()]
    (ROOT / "results" / "risk_test.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out["models"], indent=0))
    print(pd.DataFrame(out["calibration"]).to_string())


if __name__ == "__main__":
    {"fit": fit, "tune": tune, "test": test}[sys.argv[1]]()
