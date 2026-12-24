"""Turns the raw GTFS timetables into one compact network the router can search.

Regional trains (Deutschlandticket valid) and long-distance trains (extra ticket
needed) come as two feeds that share station IDs, so they are merged here.

Run once:  python -m planner.network
"""
import math
import pickle
import re
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "network.pkl"

# These long-distance operators sell their own tickets, so the DB fare estimate would be wrong.
OTHER_FARES = {"Flixtrain", "EUROSTAR", "European Sleeper", "WESTbahn", "LEO Express",
               "BahnTouristikExpress", "Nachtzug"}
NIGHT = {"EN", "NJ", "ES", "UEX"}

CHANGE_MIN = 5        # assumed minimum change time at a normal station
CHANGE_MIN_HUB = 8    # assumed at the busiest stations
HUB_STOPS = 900       # train stops per average day that make a station a "hub"
WALK_LIMIT_M = 400    # neighbouring stations this close can be walked between


def metres(lat1, lon1, lat2, lon2):
    x = np.radians(np.asarray(lon2) - lon1) * np.cos(np.radians((np.asarray(lat2) + lat1) / 2))
    y = np.radians(np.asarray(lat2) - lat1)
    return np.hypot(x, y) * 6_371_000


def clean_name(name):
    name = re.sub(r"\s+(Gl\.?|Gleis)\s*\S+$", "", name)
    name = re.sub(r"\s*\((tief|FlixTrain|oben|S-Bahn)\)$", "", name)
    name = re.sub(r",?\s*Hauptbahnhof$", " Hbf", name) if name != "Hauptbahnhof" else name
    name = re.sub(r"\s+Bhf$", "", name)
    return name.strip()


def best_name(names):
    """Most common name, but never a bare "Hauptbahnhof" if a name with the city exists."""
    counts = names.value_counts()
    specific = [n for n in counts.index if n not in ("Hauptbahnhof", "Bahnhof", "Bhf", "Hbf")]
    rail = [n for n in specific if n.endswith(("Hbf", "Hauptbahnhof")) and "," not in n]
    return (rail or specific or list(counts.index))[0]


def to_minutes(series):
    parts = series.str.split(":", expand=True).astype(int)
    return (parts[0] * 60 + parts[1]).to_numpy(np.int32)


def merge_stations(stops):
    """Map every platform to one station: by parent first, then same name within 600 m."""
    stops = stops.copy()
    stops["key"] = stops.parent_station.fillna(stops.stop_id)
    stops["clean"] = stops.stop_name.map(clean_name)
    st = stops.groupby("key").agg(name=("clean", best_name),
                                  lat=("stop_lat", "mean"), lon=("stop_lon", "mean"))
    parent = {k: k for k in st.index}

    def find(k):
        while parent[k] != k:
            k = parent[k]
        return k

    for _, g in st.groupby("name"):
        keys = list(g.index)
        for i, a in enumerate(keys):
            for b in keys[i + 1:]:
                if metres(g.lat[a], g.lon[a], g.lat[b], g.lon[b]) < 600:
                    parent[find(b)] = find(a)
    st["root"] = [find(k) for k in st.index]
    root_ids = {r: i for i, r in enumerate(sorted(set(st.root)))}
    stops["station"] = stops.key.map(st.root).map(root_ids)
    info = stops.groupby("station").agg(name=("clean", best_name),
                                        lat=("stop_lat", "mean"), lon=("stop_lon", "mean"))
    return dict(zip(stops.stop_id, stops.station)), info


def build():
    read = lambda feed, f: pd.read_csv(RAW / feed / f"{f}.txt", dtype=str)
    stops = pd.concat([read("fv", "stops"), read("rv", "stops")]).drop_duplicates("stop_id")
    stops[["stop_lat", "stop_lon"]] = stops[["stop_lat", "stop_lon"]].astype(float)
    stop_to_station, info = merge_stations(stops)

    trip_frames, time_frames, service_dates = [], [], {}
    for feed in ("fv", "rv"):
        routes = read(feed, "routes").merge(read(feed, "agency")[["agency_id", "agency_name"]], on="agency_id")
        trips = read(feed, "trips").merge(routes, on="route_id")
        trips["paid"] = feed == "fv"
        if feed == "fv":
            kind = trips.route_short_name.str.split().str[0]
            trips = trips[~trips.agency_name.isin(OTHER_FARES) & ~kind.isin(NIGHT)]
            # Only numbers appear as names for some ICE/TGV lines
            trips["route_short_name"] = trips.route_short_name.where(
                ~trips.route_short_name.str.fullmatch(r"\d+"), "ICE " + trips.route_short_name)
            # "EC EC" -> "EC"
            trips["route_short_name"] = trips.route_short_name.str.replace(r"^(\w+) \1$", r"\1", regex=True)
        for c in ("trip_id", "service_id"):
            trips[c] = feed + trips[c]
        times = read(feed, "stop_times")
        times["trip_id"] = feed + times.trip_id
        trip_frames.append(trips[["trip_id", "service_id", "route_short_name", "agency_name", "paid"]])
        time_frames.append(times)

        cal = read(feed, "calendar")
        days = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
        for r in cal.itertuples(index=False):
            on = [getattr(r, d) == "1" for d in days]
            service_dates[feed + r.service_id] = {
                d.strftime("%Y%m%d") for d in pd.date_range(r.start_date, r.end_date) if on[d.weekday()]}
        for r in read(feed, "calendar_dates").itertuples(index=False):
            s = service_dates.setdefault(feed + r.service_id, set())
            (s.add if r.exception_type == "1" else s.discard)(r.date)

    trips = pd.concat(trip_frames, ignore_index=True)
    trips["dates"] = trips.service_id.map(lambda s: frozenset(service_dates.get(s, ())))
    trips = trips[trips.dates.map(len) > 0].reset_index(drop=True)
    trips["tid"] = np.arange(len(trips))

    st = pd.concat(time_frames, ignore_index=True)
    st["tid"] = st.trip_id.map(dict(zip(trips.trip_id, trips.tid)))
    st = st[st.tid.notna()]
    st["tid"] = st.tid.astype(np.int32)
    st["seq"] = st.stop_sequence.astype(int)
    st = st.sort_values(["tid", "seq"], kind="stable")
    st["station"] = st.stop_id.map(stop_to_station).astype(np.int32)
    st["arr"], st["dep"] = to_minutes(st.arrival_time), to_minutes(st.departure_time)

    # The same train can be listed twice (e.g. by DB and by OEBB). Keep one per identical
    # calling pattern, joining the days on which it runs.
    sig = st.groupby("tid").agg(a=("station", tuple), b=("dep", tuple))
    trips["sig"] = trips.tid.map(sig.apply(lambda r: hash((r.a, r.b)), axis=1))
    before = len(trips)
    dates = trips.groupby(["paid", "sig"]).dates.agg(lambda x: frozenset().union(*x))
    trips = trips.drop_duplicates(["paid", "sig"]).copy()
    trips["dates"] = [dates[(p, s)] for p, s in zip(trips.paid, trips.sig)]
    print(f"trips {before:,} -> {len(trips):,} after removing duplicates")
    st = st[st.tid.isin(trips.tid)]

    # Connections: one row per hop between neighbouring stops of a trip
    same = st.tid.to_numpy()[:-1] == st.tid.to_numpy()[1:]
    a, b = st.iloc[:-1][same], st.iloc[1:][same]
    lat, lon = info.lat.to_numpy(), info.lon.to_numpy()
    f, t = a.station.to_numpy(), b.station.to_numpy()
    conns = dict(
        trip=a.tid.to_numpy(np.int32), frm=f.astype(np.int32), to=t.astype(np.int32),
        dep=a.dep.to_numpy(np.int32), arr=b.arr.to_numpy(np.int32),
        km=(metres(lat[f], lon[f], lat[t], lon[t]) / 1000).astype(np.float32),
        board=(a.pickup_type.fillna("0") != "1").to_numpy(), alight=(b.drop_off_type.fillna("0") != "1").to_numpy())

    # Busy stations need longer to change trains
    n_dates = trips.set_index("tid").dates.map(len)
    all_dates = sorted(set().union(*trips.dates))
    per_day = np.bincount(st.station, weights=st.tid.map(n_dates).to_numpy(), minlength=len(info)) / len(all_dates)
    change = np.where(per_day >= HUB_STOPS, CHANGE_MIN_HUB, CHANGE_MIN).astype(np.int32)

    walks = defaultdict(list)
    used = np.where(per_day > 0)[0]
    order = used[np.argsort(lat[used])]
    for i, s in enumerate(order):
        for r in order[i + 1:]:
            if (lat[r] - lat[s]) * 111_000 > WALK_LIMIT_M:
                break
            d = float(metres(lat[s], lon[s], lat[r], lon[r]))
            if d <= WALK_LIMIT_M:
                mins = math.ceil(d * 1.3 / 70) + 3
                walks[int(s)].append((int(r), mins))
                walks[int(r)].append((int(s), mins))

    net = dict(conns=conns, station_name=info.name.tolist(), lat=lat, lon=lon, per_day=per_day,
               change=change, walks=dict(walks), dates=all_dates,
               trips=trips.set_index("tid")[["route_short_name", "agency_name", "paid", "dates"]])
    with open(OUT, "wb") as fh:
        pickle.dump(net, fh)
    print(f"{len(info):,} stations, {len(conns['dep']):,} hops, {all_dates[0]} to {all_dates[-1]}")
    top = np.argsort(-per_day)[:25]
    print([(net["station_name"][i], int(per_day[i]), int(change[i])) for i in top])


if __name__ == "__main__":
    build()
