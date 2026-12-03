"""
ETL orchestrator (config-driven):
    python -m etl.build_warehouse [--config-dir config] [--input path/to/file.csv]

EXTRACT raw file -> CONFORM (column map, casing, value maps, types; etl/extract.py)
-> LOAD staging into SQLite -> TRANSFORM (sql/01) -> VALIDATE (sql/02; 'error' checks block)
-> EXPORT dims/facts + data_quality_log.csv to the warehouse folder (Power BI import source).
"""
from __future__ import annotations

import argparse
import re
import sqlite3
import sys
from pathlib import Path

import pandas as pd

from . import config as config_mod
from .extract import SchemaError, conform, map_columns, read_raw

EXPORT = ["dim_date", "dim_location", "dim_aircraft", "dim_flight_context", "fact_event", "fact_aircraft"]


def render_sql(text: str, settings: dict) -> str:
    def sub(m):
        key = m.group(1)
        if key not in settings:
            raise KeyError(f"SQL placeholder {{{{{key}}}}} has no value in settings.json")
        return str(settings[key]).replace("'", "''")
    return re.sub(r"\{\{(\w+)\}\}", sub, text)


def run(config_dir: Path | None = None, input_path: Path | None = None, quiet: bool = False) -> dict:
    say = (lambda *a: None) if quiet else print
    cfg = config_mod.load(config_dir)
    log: list[dict] = []
    raw = read_raw(cfg, input_path)
    say(f"EXTRACT   {len(raw):,} rows x {raw.shape[1]} cols from {input_path or cfg.raw_path}")
    stg = conform(map_columns(raw, cfg, log), cfg, log)
    say(f"CONFORM   {len(stg):,} rows after standardisation")
    cfg.export_dir.mkdir(parents=True, exist_ok=True)
    if cfg.db_path.exists():
        cfg.db_path.unlink()
    con = sqlite3.connect(cfg.db_path)
    stg.to_sql("stg_aircraft_events", con, index=False)
    sql_dir = cfg.root / "sql"
    con.executescript(render_sql((sql_dir / "01_star_schema.sql").read_text(), cfg.settings))
    say("TRANSFORM star schema built")
    checks = pd.read_sql(render_sql((sql_dir / "02_data_quality_checks.sql").read_text(), cfg.settings), con)
    for r in checks.itertuples():
        status = "PASS" if r.failing_rows == 0 else ("FAIL" if r.severity == "error" else "WARN")
        say(f"VALIDATE  [{status}] {r.check_name:<55} {r.failing_rows}")
    if ((checks.severity == "error") & (checks.failing_rows > 0)).any():
        con.close()
        raise RuntimeError("Data-quality gate failed: curated files were NOT refreshed.")
    counts = {}
    for t in EXPORT:
        df = pd.read_sql(f"SELECT * FROM {t}", con)
        df.to_csv(cfg.export_dir / f"{t}.csv", index=False)
        counts[t] = len(df)
        say(f"EXPORT    {t:<22} {len(df):>8,} rows")
    pd.DataFrame(log).to_csv(cfg.export_dir / "data_quality_log.csv", index=False)
    checks.to_csv(cfg.export_dir / "data_quality_checks.csv", index=False)
    con.close()
    return {"rows_raw": len(raw), "rows_staged": len(stg), "tables": counts, "checks": checks, "log": pd.DataFrame(log)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config-dir", type=Path)
    ap.add_argument("--input", type=Path, help="override the raw file path in settings.json")
    a = ap.parse_args()
    try:
        run(a.config_dir, a.input)
    except (SchemaError, RuntimeError, FileNotFoundError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
