# Deutschlandticket journey planner

You have a Deutschlandticket. Should you still pay for an ICE, and for which part of the trip?

Python, SQL, multi-objective route optimization, delay statistics, Flask

![Every sensible trade-off for one trip](charts/example_trip.png)

## In plain words

- **The problem:** the Deutschlandticket covers every regional train in Germany, but not the fast ones (ICE, IC, EC). A long trip is a choice between slow and free, fast and expensive, or a mix. Planners show the routes. They do not tell you which mix is worth it.
- **Where it comes from:** my own trips from Frankfurt (Oder) to Erlangen. Regional trains only take 8 h 24 min. Adding one ICE from Berlin to Erfurt for about €24 brings it down to 5 h 36 min.
- **What I built:** a planner that searches the real German timetable, estimates the extra ticket, works out how likely each change is to fail from real delays, and recommends one route based on what an hour is worth to you.
- **What I found:** no single rule works. Across 57 city pairs the best choice was regional only 19 times, a mix 21 times and mostly ICE 17 times.

## The trap most travellers do not know

A Deutschlandticket and an ICE ticket are [two separate contracts](https://www.bahn.de/faq/deutschlandticket-kombi-fv-dt). If your regional train is late and you miss the ICE, a saver ticket (Sparpreis) is lost. The planner shows this for every change and counts it in the recommendation.

How much time should you leave? From 1.5 million real connections in November 2026:

![Missed ICE connections by buffer](charts/buffer_before_ice.png)

## Results

Frankfurt (Oder) to Erlangen, Tuesday 12 January 2027, leaving between 08:00 and 10:00, one hour valued at €12:

| Route | Time | Extra cost (estimate) | Changes | All changes work |
|---|---|---|---|---|
| Regional trains only | 8 h 24 min | €0 | 3 | 72% |
| **ICE from Berlin to Erfurt only (recommended)** | **5 h 36 min** | **€24** | **2** | **85%** |
| Regional to Berlin, then direct ICE | 4 h 43 min | €43 | 1 | 93% |
| EC and ICE | 4 h 24 min | €52 | 1 | 79% |

I expected a short ICE hop to give most of the time saving everywhere. It does not: on the median city pair, half the ICE distance gives 52% of the saving. When a mix is recommended, it is typically 44 minutes slower and €16 cheaper than the fastest route. So the answer depends on the traveller, which is the case for asking about preferences.

![Time saving by ICE distance](charts/time_saving.png)

## How it works

```
gtfs.de timetable ──> network ──> multi-criteria search ─┐
DB delays (DuckDB SQL) ──> missed-connection model ──────┼─> total cost ─> recommendation ─> web app
published fares ──> fare estimate ───────────────────────┘
```

- **Search (Operations Research):** a multi-objective shortest path over 8,292 stations. It keeps every route that no other route beats on arrival, departure, number of trains *and* paid distance. Bounds from a backward scan cut hopeless branches early (branch and bound). Hamburg to Munich went from 24 seconds to about 1.
- **Missed connections:** full delay distributions per train type, time of day, station and line. A change fails if the arriving delay eats the buffer, or if either train is cancelled.
- **If a change fails:** the planner looks up the next arrival, and whether your ticket is still valid.
- **Recommendation:** ticket + travel time × what your hour is worth + a small penalty per change + the expected cost of missed connections. Lowest total wins.

| Part | Tools |
|---|---|
| Timetable and search | Python, NumPy, Numba |
| 29 million train stops | SQL on DuckDB ([`sql/`](sql)) |
| App | Flask, plain JavaScript, English and German |
| Tests | pytest, SciPy integer programming |

## How I checked the output

| Check | Outcome |
|---|---|
| Search against an integer program on 60 random networks, 4 weightings each | same optimum every time |
| Earliest arrivals on the real timetable against a separately written Dijkstra (4 routes, with and without ICE) | equal |
| Every result is a valid route and none is beaten by another | pass |
| Missed-connection formula against 400,000 simulated connections | within 0.4 points |
| Longer buffer never means more risk; valuing time more never gives a slower recommendation in the test trip | pass |

104 tests. The risk model was fitted on October 2026, adjusted on 1 to 10 November and tested on 63,436 connections from 11 to 30 November:

| Model | Error (Brier, lower is better) | Ranking (AUC) |
|---|---|---|
| Always the average | 0.1199 | 0.50 |
| Buffer time only | 0.1164 | 0.64 |
| + train type and time of day | 0.1136 | 0.67 |
| + station | 0.1113 | 0.70 |
| **+ line (used)** | **0.1103** | **0.72** |

![Predicted and actual risk](charts/risk_check.png)

**What went wrong first:** the first version was far too pessimistic for some connections. The cause was a corridor in the Ruhr area (Essen, Mülheim, Wattenscheid) with mass cancellations in October that later ended. The model now treats lines with over 30% cancellations as closed, not unreliable. I found this rule by looking at the test period, so the final scores are slightly optimistic. Without the rule the error is 0.1154.

## Product metrics

The app logs searches and choices, and [`sql/product_metrics.sql`](sql/product_metrics.sql) computes the four numbers I would track. There are no real users yet, so there are no results to report.

| Metric | Question it answers |
|---|---|
| Search-to-selection rate | Do people find a route they want? |
| Recommendation acceptance | Is the recommended route the one they pick? |
| Minutes saved against regional trains only | Does it save time? |
| Euros saved against the fastest route | Does it save money? |

## Limitations

- **Prices are estimates.** There is no open DB price feed. The formula is fitted to 36 published route prices and is typically about €8 off. Enter the real price from bahn.de in the app and the recommendation updates.
- The timetable covers 19 December 2026 to 18 January 2027 and is not live. It does not know today's delays.
- Change times (5 minutes, 8 at the busiest stations) are assumptions, not official values.
- Delays of the two trains in a change are treated as independent.
- Above 60% predicted risk the model is still too pessimistic. This affects under 1% of connections.
- Night trains and Flixtrain are left out, because they have their own tickets.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python app.py        # http://localhost:4985
```

Rebuild from the raw data: `python -m planner.download`, `python -m planner.network`, `python -m planner.risk fit`, `python -m planner.risk tune`, `python -m planner.risk test`, `python -m planner.fares`, `python benchmark.py`, `python make_charts.py`. gtfs.de only offers the current timetable, so a rebuild gives newer dates.

## Data and credits

Timetable: [gtfs.de](https://gtfs.de), data from DELFI e.V. (CC BY 4.0). Delays: [piebro/deutsche-bahn-data](https://huggingface.co/datasets/piebro/deutsche-bahn-data), source Deutsche Bahn (CC BY 4.0). Fares: [zug-ticket-kaufen.de](https://www.zug-ticket-kaufen.de/studien/preis-pro-km-2026) (CC BY-SA 4.0). Flexible fare range: [vzbv, via teltarif.de](https://www.teltarif.de/deutschebahn-super-sparpreis-flexpreis-vzbv/news/105126.html).

Independent student project, not affiliated with Deutsche Bahn. Built by Muhammad Abeer Khan.
