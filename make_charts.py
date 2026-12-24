"""Draws the charts in charts/ from the files in results/ and the planner itself.   python make_charts.py"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).parent
INK, MUTE, LINE, REG, PAID, BAD = "#17212b", "#5a6875", "#d8dee4", "#1f7a6d", "#e0962a", "#b8322a"
plt.rcParams.update({"font.family": ["Helvetica Neue", "Arial", "DejaVu Sans"], "font.size": 12, "text.color": INK, "axes.labelcolor": MUTE,
                     "xtick.color": MUTE, "ytick.color": MUTE, "axes.edgecolor": LINE, "axes.spines.top": False,
                     "axes.spines.right": False, "figure.facecolor": "white", "savefig.dpi": 200})


def start(title, sub, size=(9, 5)):
    fig, ax = plt.subplots(figsize=size)
    fig.subplots_adjust(top=.80, left=.1, right=.95, bottom=.14)
    fig.text(.03, .93, title, fontsize=16, fontweight="bold"); fig.text(.03, .875, sub, fontsize=11.5, color=MUTE)
    ax.grid(axis="y", color=LINE, lw=.8); ax.set_axisbelow(True); ax.tick_params(length=0)
    return fig, ax


def save(fig, name):
    fig.savefig(ROOT / "charts" / name); plt.close(fig)


def buffer():
    d = pd.read_csv(ROOT / "results" / "buffer_before_ice.csv")
    r = d[(d.cat == "regional") & (d.buffer <= 45)]
    fig, ax = start("With 10 minutes to change, 1 in 8 travellers misses the ICE",
                    f"Regional train to ICE/IC, share of connections missed. {r.connections.sum() / 1e6:.1f} million real connections, November 2026")
    ax.bar(r.buffer, r.missed * 100, color=[BAD if b == 10 else REG for b in r.buffer], width=.75)
    for b in (5, 10, 15, 20, 30):
        v = float(r[r.buffer == b].missed.iloc[0]) * 100
        ax.annotate(f"{v:.0f}%", (b - .4, v), xytext=(0, 4), textcoords="offset points", ha="left", fontweight="bold")
    ax.set_xlabel("Planned minutes to change (5 needed to walk over, cancelled trains left out)")
    ax.yaxis.set_major_formatter("{x:.0f}%")
    save(fig, "buffer_before_ice.png")


def saving():
    b = json.loads((ROOT / "results" / "benchmark.json").read_text())
    x = [float(k) * 100 for k in b["share_of_saving"]]
    lo, mid, hi = zip(*[[v * 100 for v in q] for q in b["share_of_saving"].values()])
    fig, ax = start("Half the ICE distance gives about half the time saving",
                    f"{b['usable']} city pairs, 08:00 to 10:00 departures. Line: median. Band: middle half of city pairs")
    ax.fill_between(x, lo, hi, color=PAID, alpha=.25, lw=0); ax.plot(x, mid, color=PAID, lw=3)
    ax.plot([0, 100], [0, 100], color=MUTE, lw=1, ls=(0, (4, 4)))
    ax.annotate(f"{mid[5]:.0f}% of the saving", (50, mid[5]), xytext=(-12, 14), textcoords="offset points", ha="right", fontweight="bold")
    ax.plot(50, mid[5], "o", color=INK)
    ax.set_xlabel("ICE/IC distance ridden, as a share of the fastest route's"); ax.set_ylabel("Share of the possible time saving")
    ax.xaxis.set_major_formatter("{x:.0f}%"); ax.yaxis.set_major_formatter("{x:.0f}%"); ax.set_xlim(0, 100); ax.set_ylim(0, 102)
    save(fig, "time_saving.png")


def calibration():
    r = json.loads((ROOT / "results" / "risk_test.json").read_text())
    c = pd.DataFrame(r["calibration"])
    fig, ax = start("Predicted risk matches what happened, except at the very top",
                    f"{r['connections']:,} connections from 11 to 30 November 2026 that the model had not seen. Dot size: connections")
    ax.plot([0, 75], [0, 75], color=MUTE, lw=1, ls=(0, (4, 4)))
    ax.scatter(c.predicted * 100, c.actual * 100, s=30 + c.n / 30, color=REG, zorder=3)
    ax.text(62, 66, "perfect prediction", color=MUTE, ha="right", fontsize=11)
    ax.set_xlabel("Predicted chance of missing the connection"); ax.set_ylabel("Actually missed")
    ax.xaxis.set_major_formatter("{x:.0f}%"); ax.yaxis.set_major_formatter("{x:.0f}%"); ax.set_xlim(0, 75); ax.set_ylim(0, 75)
    save(fig, "risk_check.png")


def example():
    from planner.advise import Planner
    p = Planner()
    _, js = p.routes(p.router.find("Frankfurt (Oder)"), p.router.find("Erlangen"), "20270112", 480, 120)
    out = p.plan(p.router.find("Frankfurt (Oder)"), p.router.find("Erlangen"), "20270112", 480, 120)
    fig, ax = start("Frankfurt (Oder) to Erlangen: every sensible trade-off",
                    "Tuesday 12 January 2027, leaving 08:00 to 10:00. Prices are estimates for a saver ticket")
    ax.scatter([p.fares.price(j.paid_km) for j in js], [j.duration / 60 for j in js], s=26, color=LINE, edgecolor="#a9b5bf", lw=.6)
    label = {"best": "Recommended", "fastest": "Fastest", "ticket_only": "No extra ticket", "safest": "Most reliable"}
    for o in out["options"]:
        if not o["tags"]:
            continue
        x, y = o["price"], o["journey"].duration / 60
        ax.plot(x, y, "o", ms=11, color=REG if "best" in o["tags"] else INK)
        ax.annotate(f"{' / '.join(label[t] for t in o['tags'])}\n{int(y)} h {o['journey'].duration % 60:02d}, €{x:.0f}, {int(o['works'] * 100 + .5)}% reliable",
                    (x, y), xytext=(-10, -32) if "best" in o["tags"] else (12, -10) if "fastest" in o["tags"] else (10, 9),
                    ha="right" if "best" in o["tags"] else "left", textcoords="offset points",
                    bbox=dict(fc="white", ec="none", alpha=.85, pad=1.5), fontsize=11, fontweight="bold" if "best" in o["tags"] else "normal")
    ax.set_xlabel("Extra ticket on top of the Deutschlandticket (€)"); ax.set_ylabel("Travel time (hours)")
    ax.set_xlim(-2, 80); ax.set_ylim(3.3, 11.2)
    save(fig, "example_trip.png")


if __name__ == "__main__":
    buffer(); saving(); calibration(); example()
