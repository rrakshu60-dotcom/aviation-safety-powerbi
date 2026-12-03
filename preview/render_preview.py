"""Static previews of the report pages, computed from the warehouse with analysis/kpis.py
(same definitions as the DAX). Re-run after a data refresh:  python -m preview.render_preview"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec

from analysis import kpis

OUT = Path(__file__).resolve().parent
BLUE, ORANGE, CRIT = "#257de0", "#f47230", "#dc3c3d"
TEXT, MUTED, GRID, CANVAS, LGREY = "#191919", "#666666", "#e7e7e7", "#f4f5f7", "#d5d5d5"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                     "grid.color": GRID, "axes.axisbelow": True, "axes.edgecolor": "#c2c2c2",
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.titlelocation": "left",
                     "axes.titlesize": 11, "axes.titlecolor": TEXT})


def card(ax, label, value, sub=""):
    ax.set_axis_off()
    ax.add_patch(plt.Rectangle((0, 0), 1, 1, transform=ax.transAxes, color="white", zorder=0))
    ax.text(.06, .75, label, color=MUTED, transform=ax.transAxes)
    ax.text(.06, .36, value, fontsize=20, weight="bold", color=TEXT, transform=ax.transAxes)
    ax.text(.06, .1, sub, fontsize=8, color=MUTED, transform=ax.transAxes)


def header(fig, title, sub):
    fig.patch.set_facecolor(CANVAS)
    fig.text(.02, .965, title, fontsize=16, weight="bold", color=TEXT)
    fig.text(.02, .935, sub, fontsize=9, color=MUTED)


def hbar(ax, s, highlight_top=1, fmt="{:.0%}", title=""):
    s = s.sort_values()
    colours = [LGREY] * (len(s) - highlight_top) + [ORANGE] * highlight_top
    ax.barh(s.index.astype(str), s.values, color=colours, height=.65)
    for y, v in enumerate(s.values):
        ax.text(v, y, " " + fmt.format(v), va="center", fontsize=8, color=TEXT)
    ax.set_xlim(0, s.max() * 1.18); ax.grid(axis="y", visible=False); ax.set_title(title)
    if "%" in fmt:
        ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0%}")


def main(min_n: int = 200):
    t = kpis.load(); h = kpis.headline(t); y = kpis.by_year(t)
    window = f"NTSB occurrences {h['first_year']}–{h['last_year']}  ·  Kaggle: NTSB Aviation Accident Database"

    fig = plt.figure(figsize=(16, 9), dpi=110); header(fig, "Aviation Safety — Overview", window)
    gs = GridSpec(3, 5, figure=fig, left=.04, right=.98, top=.9, bottom=.07, height_ratios=[.5, 1.5, 1.5], hspace=.5, wspace=.3)
    for i, (l, v, s) in enumerate([("Accidents", f"{h['accidents']:,}", "investigation type = Accident"),
                                   ("Fatal accidents", f"{h['fatal_accidents']:,}", ""),
                                   ("Fatal accident rate", f"{h['fatal_accident_rate']:.1%}", "share of accidents with ≥1 death"),
                                   ("Fatalities", f"{h['fatalities']:,}", "counted once per event"),
                                   ("Aircraft destroyed", f"{h['aircraft_destroyed_pct']:.1%}", "of aircraft involved")]):
        card(fig.add_subplot(gs[0, i]), l, v, s)
    ax = fig.add_subplot(gs[1, :3]); ax.plot(y.index, y.accidents, color=BLUE, lw=2)
    ax.set_title("Accidents per year are falling…"); ax.set_ylim(0, None)
    ax = fig.add_subplot(gs[2, :3]); ax.plot(y.index, y.fatal_rate, color=ORANGE, lw=2)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0%}"); ax.set_title("…but the share that are fatal is not")
    w = kpis.rate_by(t, "weather_condition", min_n).drop(index=["Not reported"], errors="ignore")
    hbar(fig.add_subplot(gs[1:, 3:]), w.fatal_rate, title="Fatal-accident rate by weather condition")
    fig.savefig(OUT / "page1_overview.png", facecolor=CANVAS); plt.close(fig)

    fig = plt.figure(figsize=(16, 9), dpi=110); header(fig, "Risk Factors", window + f"  ·  groups with ≥ {min_n} accidents")
    gs = GridSpec(2, 2, figure=fig, left=.12, right=.97, top=.88, bottom=.07, hspace=.35, wspace=.45)
    ph = kpis.rate_by(t, "phase_of_flight", min_n).drop(index=["Not reported", "Unknown"], errors="ignore")
    hbar(fig.add_subplot(gs[0, 0]), ph.fatal_rate, title="Fatal-accident rate by phase of flight")
    pu = kpis.rate_by(t, "purpose_of_flight", min_n).drop(index=["Not reported", "Unknown"], errors="ignore").head(10)
    hbar(fig.add_subplot(gs[0, 1]), pu.fatal_rate, title="Fatal-accident rate by purpose (top 10)")
    mk = kpis.rate_by(t, "make", min_n)
    hbar(fig.add_subplot(gs[1, 0]), mk.accidents.sort_values().tail(10), fmt="{:,.0f}", title="Accidents by manufacturer (top 10)")
    bt = kpis.rate_by(t, "build_type", min_n).drop(index=["Not reported"], errors="ignore")
    hbar(fig.add_subplot(gs[1, 1]), bt.fatal_rate, title="Fatal-accident rate: amateur-built vs certificated")
    fig.savefig(OUT / "page2_risk_factors.png", facecolor=CANVAS); plt.close(fig)

    import pandas as pd
    from etl import config as config_mod
    log = pd.read_csv(config_mod.load().export_dir / "data_quality_log.csv")
    log = log[log.rows > 0]
    fig = plt.figure(figsize=(16, 9), dpi=110); header(fig, "Data Quality & Model Integrity", window)
    gs = GridSpec(1, 2, figure=fig, left=.2, right=.97, top=.86, bottom=.08, wspace=.35, width_ratios=[1.6, 1])
    ax = fig.add_subplot(gs[0, 0])
    lab = (log.step + " · " + log.column).str.slice(0, 45)
    ax.barh(lab, log.rows, color=BLUE, height=.6); ax.invert_yaxis(); ax.set_xscale("log")
    ax.set_title("Rows touched by each cleaning rule (log scale)"); ax.grid(axis="y", visible=False)
    ax = fig.add_subplot(gs[0, 1])
    vals = [h["fatalities"], h["fatalities_naive_double_counted"]]
    ax.bar(["Correct\n(event grain)", "Naive\n(aircraft grain)"], vals, color=[BLUE, CRIT], width=.55)
    for i, v in enumerate(vals):
        ax.text(i, v, f"{v:,}", ha="center", va="bottom", fontsize=10)
    ax.set_ylim(0, max(vals) * 1.12)
    ax.set_title(f"Why two fact tables: summing on the aircraft grain\nadds {vals[1] - vals[0]:,} phantom fatalities ({vals[1] / vals[0] - 1:.1%})")
    ax.grid(axis="x", visible=False)
    fig.savefig(OUT / "page3_data_quality.png", facecolor=CANVAS); plt.close(fig)
    print("previews written")


if __name__ == "__main__":
    main()
