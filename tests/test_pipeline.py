"""Tests run on a committed sample of the real Kaggle file (data/sample) with a temporary config,
so they are fast and don't need Kaggle credentials."""
import json
import shutil
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from etl import build_warehouse
from etl.extract import SchemaError, parse_coordinate

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample" / "AviationData_sample.csv"


def make_config(tmp: Path, raw: Path, column_map: pd.DataFrame | None = None, **overrides) -> Path:
    cfg = tmp / "config"
    shutil.copytree(ROOT / "config", cfg)
    s = json.loads((cfg / "settings.json").read_text())
    s["source"]["raw_dir"] = str(raw.parent.relative_to(tmp)) if raw.is_relative_to(tmp) else str(raw.parent)
    s["source"]["raw_file"] = raw.name
    s["warehouse"] = {"db_file": "wh/test.db", "export_dir": "wh"}
    s.update(overrides)
    (cfg / "settings.json").write_text(json.dumps(s))
    if column_map is not None:
        column_map.to_csv(cfg / "column_map.csv", index=False)
    (tmp / "sql").symlink_to(ROOT / "sql")
    return cfg


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("wh")
    shutil.copy(SAMPLE, tmp / SAMPLE.name)
    res = build_warehouse.run(make_config(tmp, tmp / SAMPLE.name), quiet=True)
    return tmp, res


def test_all_error_checks_pass(built):
    _, res = built
    c = res["checks"]
    assert (c[c.severity == "error"].failing_rows == 0).all()


def test_rows_conserved(built):
    tmp, res = built
    raw = pd.read_csv(SAMPLE, encoding="latin-1", low_memory=False)
    raw = raw[raw["Event.Date"].str[:4].astype(int) >= 1982]
    assert res["tables"]["fact_aircraft"] == len(raw)
    assert res["tables"]["fact_event"] == raw["Event.Id"].nunique()


def test_fatalities_not_double_counted(built):
    """Independent check from the RAW file: injuries are event-level, so dedupe events before summing."""
    tmp, _ = built
    raw = pd.read_csv(SAMPLE, encoding="latin-1", low_memory=False)
    raw = raw[raw["Event.Date"].str[:4].astype(int) >= 1982]
    expected = raw.groupby("Event.Id")["Total.Fatal.Injuries"].max().fillna(0).sum()
    got = pd.read_csv(tmp / "wh" / "fact_event.csv").fatal_injuries.sum()
    assert got == expected
    assert raw["Total.Fatal.Injuries"].fillna(0).sum() > got     # the naive sum would be wrong


def test_spelling_variants_merged(built):
    tmp, _ = built
    makes = pd.read_csv(tmp / "wh" / "dim_aircraft.csv").make.drop_duplicates()
    assert not makes.str.upper().duplicated().any()      # 'Cessna' and 'CESSNA' collapse to one member


def test_value_maps_applied(built):
    tmp, _ = built
    w = set(pd.read_csv(tmp / "wh" / "dim_flight_context.csv").weather_condition)
    assert not w & {"VMC", "IMC", "UNK", "Unk"}


def test_works_with_renamed_source_columns(tmp_path):
    """Generality: a source with different column names works after editing ONLY column_map.csv."""
    raw = pd.read_csv(SAMPLE, encoding="latin-1", dtype=str, keep_default_na=False)
    raw.columns = [f"SRC_{c.upper().replace('.', '_')}" for c in raw.columns]
    raw = raw[raw.columns[::-1]]                               # different column order too
    p = tmp_path / "renamed.csv"; raw.to_csv(p, index=False, encoding="latin-1")
    cmap = pd.read_csv(ROOT / "config" / "column_map.csv", dtype=str, keep_default_na=False)
    cmap["source_column"] = "SRC_" + cmap.source_column.str.upper().str.replace(".", "_", regex=False)
    res = build_warehouse.run(make_config(tmp_path, p, cmap), quiet=True)
    base = pd.read_csv(SAMPLE, encoding="latin-1", low_memory=False)
    assert res["tables"]["fact_aircraft"] == (base["Event.Date"].str[:4].astype(int) >= 1982).sum()


def test_optional_columns_may_be_missing(tmp_path):
    raw = pd.read_csv(SAMPLE, encoding="latin-1", dtype=str, keep_default_na=False)
    raw = raw.drop(columns=["Weather.Condition", "Latitude", "Longitude", "Broad.phase.of.flight"])
    p = tmp_path / "slim.csv"; raw.to_csv(p, index=False, encoding="latin-1")
    res = build_warehouse.run(make_config(tmp_path, p), quiet=True)
    assert res["tables"]["fact_event"] > 0
    assert (res["log"].action.str.contains("optional column absent")).sum() == 4


def test_missing_required_column_fails_clearly(tmp_path):
    raw = pd.read_csv(SAMPLE, encoding="latin-1", dtype=str, keep_default_na=False).drop(columns=["Event.Date"])
    p = tmp_path / "bad.csv"; raw.to_csv(p, index=False, encoding="latin-1")
    with pytest.raises(SchemaError, match="event_date"):
        build_warehouse.run(make_config(tmp_path, p), quiet=True)


def test_unknown_date_format_fails_clearly(tmp_path):
    raw = pd.read_csv(SAMPLE, encoding="latin-1", dtype=str, keep_default_na=False)
    raw["Event.Date"] = pd.to_datetime(raw["Event.Date"]).dt.strftime("%Y.%m.%d")
    p = tmp_path / "dates.csv"; raw.to_csv(p, index=False, encoding="latin-1")
    with pytest.raises(SchemaError, match="parsed"):
        build_warehouse.run(make_config(tmp_path, p), quiet=True)
    # ...and adding the format to settings.json fixes it, without code changes
    fmts = json.loads((ROOT / "config" / "settings.json").read_text())["date_formats"]
    fmts["event_date"] = ["%Y.%m.%d"]
    t2 = tmp_path / "fixed"; t2.mkdir(); shutil.copy(p, t2 / p.name)
    res = build_warehouse.run(make_config(t2, t2 / p.name, date_formats=fmts), quiet=True)
    assert res["tables"]["fact_event"] > 0


def test_analysis_window_from_config(tmp_path):
    shutil.copy(SAMPLE, tmp_path / SAMPLE.name)
    res = build_warehouse.run(make_config(tmp_path, tmp_path / SAMPLE.name, analysis_start_year=2010), quiet=True)
    d = pd.read_csv(tmp_path / "wh" / "dim_date.csv")
    assert d.year.min() == 2010


def test_coordinate_parser():
    s = pd.Series(["36.92", "332739N", "1171415W", "", "bad"])
    v = parse_coordinate(s)
    assert v[0] == pytest.approx(36.92) and v[1] == pytest.approx(33.4608, 1e-3) and v[2] == pytest.approx(-117.2375, 1e-3)
    assert v[3:].isna().all()


def test_sql_placeholder_must_exist():
    with pytest.raises(KeyError):
        build_warehouse.render_sql("SELECT '{{not_a_setting}}'", {})
