"""Generates docs/insights.md and docs/kpi_reconciliation.md from the current warehouse.
Every number and every sentence is computed — re-run after loading a new dataset.
    python -m analysis.report [--min-n 200]"""
from __future__ import annotations

import argparse

import pandas as pd

from etl import config as config_mod

from . import kpis


def pct(x): return f"{x:.1%}"


def build(min_n: int = 200) -> str:
    cfg = config_mod.load()
    t = kpis.load(cfg)
    h = kpis.headline(t)
    weather = kpis.rate_by(t, "weather_condition", min_n)
    phase = kpis.rate_by(t, "phase_of_flight", min_n).drop(index=["Not reported", "Unknown"], errors="ignore")
    build_t = kpis.rate_by(t, "build_type", min_n).drop(index=["Not reported"], errors="ignore")
    purpose = kpis.rate_by(t, "purpose_of_flight", min_n).drop(index=["Not reported", "Unknown"], errors="ignore")
    dec = kpis.by_decade(t)
    full = dec[dec.years >= 10]
    first, last = (full.iloc[0], full.iloc[-1]) if len(full) >= 2 else (dec.iloc[0], dec.iloc[-1])
    w_top = weather.drop(index=["Not reported", "Unknown"], errors="ignore")
    lines = [
        "# Insights", "",
        f"*Computed by `python -m analysis.report` from {h['first_year']}–{h['last_year']} data; groups with < {min_n} accidents are excluded.*", "",
        f"1. **{h['accidents']:,} accidents** and **{h['fatalities']:,} fatalities** recorded; "
        f"**{pct(h['fatal_accident_rate'])}** of accidents were fatal.",
        f"2. **Accidents per year fell {1 - last.accidents_per_year / first.accidents_per_year:.0%}** "
        f"from the {int(first.name)}s ({first.accidents_per_year:,.0f}/yr) to the {int(last.name)}s ({last.accidents_per_year:,.0f}/yr), "
        f"{'but' if last.fatal_rate >= first.fatal_rate else 'and'} the **share that are fatal moved from {pct(first.fatal_rate)} to {pct(last.fatal_rate)}**"
        + (" — fewer accidents, but not less severe ones." if last.fatal_rate >= first.fatal_rate else " — fewer and less severe accidents."),
    ]
    if len(w_top) >= 2:
        hi, lo = w_top.iloc[0], w_top.iloc[-1]
        lines.append(f"3. **Weather is the strongest severity signal:** accidents in *{hi.name}* are fatal {pct(hi.fatal_rate)} of the time "
                     f"vs {pct(lo.fatal_rate)} in *{lo.name}* — **{hi.fatal_rate / lo.fatal_rate:.1f}× the rate**.")
    if len(phase) >= 2:
        hp, lp = phase.iloc[0], phase.iloc[-1]
        lines.append(f"4. **Phase of flight:** *{hp.name}* accidents are the deadliest ({pct(hp.fatal_rate)} fatal) while "
                     f"*{lp.name}* accidents are common but rarely fatal ({pct(lp.fatal_rate)}).")
    if len(build_t) >= 2:
        b = build_t.sort_values("fatal_rate", ascending=False)
        lines.append(f"5. **{b.index[0]}** aircraft have a fatal-accident rate of {pct(b.iloc[0].fatal_rate)} vs "
                     f"{pct(b.iloc[1].fatal_rate)} for **{b.index[1]}** ({b.iloc[0].fatal_rate / b.iloc[1].fatal_rate:.2f}×).")
    if len(purpose):
        lines.append(f"6. By purpose, *{purpose.index[0]}* flights have the highest fatal rate ({pct(purpose.iloc[0].fatal_rate)}).")
    lines.append(f"7. **Modelling note:** summing injuries on the aircraft grain would report {h['fatalities_naive_double_counted']:,} "
                 f"fatalities instead of {h['fatalities']:,} (+{h['fatalities_naive_double_counted'] - h['fatalities']:,}) because "
                 f"{h['multi_aircraft_events']:,} events involve more than one aircraft.")
    lines += ["", "**Caveat:** the NTSB data has no exposure measure (flight hours), so these are *severity* rates "
              "(share of accidents that are fatal), not accident *risk per hour flown*.", ""]
    for name, df in [("Weather", weather), ("Phase of flight", phase), ("Build type", build_t), ("Purpose of flight", purpose)]:
        lines += [f"### {name}", "", df.assign(fatal_rate=df.fatal_rate.map(pct), relative_risk=df.relative_risk.round(2)).to_markdown(), ""]
    (cfg.root / "docs" / "insights.md").write_text("\n".join(lines) + "\n")

    yr = kpis.by_year(t).tail(5)
    rec = ["# KPI reconciliation", "",
           "Expected values computed independently in pandas (`analysis/kpis.py`). After building the report, place each DAX",
           "measure in a table visual and tick it off — any mismatch means a DAX or relationship bug.", "",
           "| Measure | Expected |", "|---|---:|"]
    for k, label in [("events", "Events"), ("accidents", "Accidents"), ("fatal_accidents", "Fatal Accidents"),
                     ("fatal_accident_rate", "Fatal Accident Rate %"), ("fatalities", "Fatalities"),
                     ("fatalities_naive_double_counted", "Fatalities (naive, double-counted)"),
                     ("aircraft_involved", "Aircraft Involved"), ("aircraft_destroyed_pct", "Aircraft Destroyed %"),
                     ("multi_aircraft_events", "Multi-Aircraft Events")]:
        v = h[k]
        rec.append(f"| {label} | {pct(v) if isinstance(v, float) else f'{v:,}'} |")
    rec += ["", "### Last five years (Accidents, Fatal Accidents, Fatalities, Fatal Accident Rate %)", "",
            yr.assign(fatal_rate=yr.fatal_rate.map(pct)).to_markdown()]
    (cfg.root / "docs" / "kpi_reconciliation.md").write_text("\n".join(rec) + "\n")
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--min-n", type=int, default=200)
    print(build(ap.parse_args().min_n))
