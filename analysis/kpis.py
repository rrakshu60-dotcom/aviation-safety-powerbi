"""Independent pandas implementation of the DAX KPI definitions (used for reconciliation, previews,
auto-generated insights and tests). Reads whatever the warehouse contains — no fixed years or labels."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from etl import config as config_mod

ACCIDENT = "Accident"      # NTSB classification value (domain constant, not a tunable)


def load(cfg=None) -> dict[str, pd.DataFrame]:
    cfg = cfg or config_mod.load()
    d = cfg.export_dir
    t = {n: pd.read_csv(d / f"{n}.csv", low_memory=False) for n in
         ["dim_date", "dim_location", "dim_aircraft", "dim_flight_context", "fact_event", "fact_aircraft"]}
    # aircraft-grain view with all attributes, and event-grain view with date/location
    t["aircraft"] = (t["fact_aircraft"].merge(t["dim_aircraft"], on="aircraft_key")
                     .merge(t["dim_flight_context"], on="context_key")
                     .merge(t["fact_event"][["event_key", "investigation_type", "is_fatal", "fatal_injuries"]], on="event_key"))
    t["event"] = t["fact_event"].merge(t["dim_date"][["date_key", "year", "decade"]], on="date_key") \
                               .merge(t["dim_location"][["location_key", "country", "domestic_flag"]], on="location_key")
    return t


def headline(t) -> dict:
    e = t["event"]; a = t["aircraft"]
    acc = e[e.investigation_type == ACCIDENT]
    return {
        "events": len(e), "accidents": len(acc), "fatal_accidents": int(acc.is_fatal.sum()),
        "fatal_accident_rate": acc.is_fatal.mean(), "fatalities": int(e.fatal_injuries.sum()),
        "fatalities_naive_double_counted": int(t["fact_aircraft"].merge(e[["event_key", "fatal_injuries"]], on="event_key").fatal_injuries.sum()),
        "aircraft_involved": len(a), "aircraft_destroyed_pct": a.is_destroyed.mean(),
        "multi_aircraft_events": int((e.aircraft_involved > 1).sum()),
        "first_year": int(e.year.min()), "last_year": int(e.year.max()),
    }


def rate_by(t, col: str, min_n: int) -> pd.DataFrame:
    """Fatal-accident rate by an aircraft-grain attribute, counting each event once per group."""
    a = t["aircraft"][t["aircraft"].investigation_type == ACCIDENT]
    g = a.drop_duplicates(["event_key", col]).groupby(col).agg(accidents=("event_key", "nunique"), fatal=("is_fatal", "sum"))
    g["fatal_rate"] = g.fatal / g.accidents
    overall = a.drop_duplicates("event_key").is_fatal.mean()
    g["relative_risk"] = g.fatal_rate / overall
    return g[g.accidents >= min_n].sort_values("fatal_rate", ascending=False)


def by_year(t) -> pd.DataFrame:
    e = t["event"][t["event"].investigation_type == ACCIDENT]
    y = e.groupby("year").agg(accidents=("event_key", "count"), fatal=("is_fatal", "sum"), fatalities=("fatal_injuries", "sum"))
    y["fatal_rate"] = y.fatal / y.accidents
    return y


def by_decade(t) -> pd.DataFrame:
    e = t["event"][t["event"].investigation_type == ACCIDENT]
    d = e.groupby("decade").agg(accidents=("event_key", "count"), fatal=("is_fatal", "sum"),
                                years=("year", "nunique"))
    d["accidents_per_year"] = d.accidents / d.years
    d["fatal_rate"] = d.fatal / d.accidents
    return d
