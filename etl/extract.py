"""EXTRACT + CONFORM: read the raw file, map source columns to logical names, validate the schema,
parse types and standardise values — all driven by config. Returns a tidy staging frame + a DQ log."""
from __future__ import annotations

import re

import pandas as pd

from .config import Config


class SchemaError(ValueError):
    pass


def read_raw(cfg: Config, path=None) -> pd.DataFrame:
    s = cfg.settings["source"]
    return pd.read_csv(path or cfg.raw_path, encoding=s.get("encoding", "utf-8"), sep=s.get("delimiter", ","),
                       dtype=str, keep_default_na=False, low_memory=False)


def map_columns(raw: pd.DataFrame, cfg: Config, log: list) -> pd.DataFrame:
    cm = cfg.column_map
    missing_req = cm[cm.required & ~cm.source_column.isin(raw.columns)]
    if len(missing_req):
        raise SchemaError("Required columns missing from source: "
                          + ", ".join(f"{r.logical_name} (expected '{r.source_column}')" for r in missing_req.itertuples())
                          + ". Fix config/column_map.csv or the input file.")
    present = cm[cm.source_column.isin(raw.columns)]
    df = raw[present.source_column.tolist()].rename(columns=dict(zip(present.source_column, present.logical_name)))
    for col in cm.logical_name[~cm.source_column.isin(raw.columns)]:
        df[col] = ""                                   # optional column absent -> empty, model still builds
        log.append({"step": "schema", "column": col, "rows": len(df), "action": "optional column absent; filled blank"})
    unmapped = sorted(set(raw.columns) - set(cm.source_column))
    if unmapped:
        log.append({"step": "schema", "column": ", ".join(unmapped), "rows": 0, "action": "source columns not in map; ignored"})
    return df[cm.logical_name.tolist()]


def _parse_dates(s: pd.Series, formats: list[str]) -> pd.Series:
    out = pd.Series(pd.NaT, index=s.index)
    for f in formats:
        todo = out.isna() & s.ne("")
        if not todo.any():
            break
        out[todo] = pd.to_datetime(s[todo], format=f, errors="coerce")
    return out


_DMS = re.compile(r"^(\d{2,3})(\d{2})(\d{2}(?:\.\d+)?)([NSEW])$")


def parse_coordinate(s: pd.Series) -> pd.Series:
    """Decimal degrees, or packed DMS such as 332739N / 1171415W -> signed decimal degrees."""
    s = s.str.strip().str.upper()
    num = pd.to_numeric(s, errors="coerce")
    m = s.str.extract(_DMS)
    dms = (m[0].astype(float) + m[1].astype(float) / 60 + m[2].astype(float) / 3600) * \
        m[3].map({"N": 1, "E": 1, "S": -1, "W": -1})
    return num.fillna(dms)


def conform(df: pd.DataFrame, cfg: Config, log: list) -> pd.DataFrame:
    df = df.copy()
    text_cols = cfg.logical("text")
    # 1. whitespace / control characters / empty-string-as-null
    for c in text_cols:
        before = df[c]
        df[c] = df[c].str.replace(r"[\r\n\t]+", " ", regex=True).str.strip()
        n = int((before != df[c]).sum())
        if n:
            log.append({"step": "trim", "column": c, "rows": n, "action": "whitespace/control chars removed"})
    # 2. casing rules
    for c, rule in cfg.settings.get("text_case", {}).items():
        if c in df:
            before = df[c]
            df[c] = getattr(df[c].str, rule)()
            n = int((before != df[c]).sum())
            if n:
                log.append({"step": "case", "column": c, "rows": n, "action": f"{rule}-cased (merges spelling variants)"})
    # 3. code -> label value maps
    for c, g in cfg.value_maps.groupby("logical_name"):
        if c in df:
            m = dict(zip(g.source_value, g.standard_value))
            n = int(df[c].isin(m).sum())
            df[c] = df[c].replace(m)
            log.append({"step": "value_map", "column": c, "rows": n, "action": "codes/synonyms mapped to standard labels"})
    # 4. domain enforcement (free text that leaked into a coded field)
    for c, rule in cfg.settings.get("domains", {}).items():
        bad = df[c].ne("") & ~df[c].isin(rule["allowed"])
        df.loc[bad, c] = rule["other_label"]
        log.append({"step": "domain", "column": c, "rows": int(bad.sum()), "action": f"out-of-domain -> '{rule['other_label']}'"})
    # 5. numbers
    for c in cfg.logical("number"):
        num = pd.to_numeric(df[c].str.replace(",", "", regex=False), errors="coerce")
        bad = df[c].ne("") & num.isna()
        if bad.any():
            log.append({"step": "number", "column": c, "rows": int(bad.sum()), "action": "unparseable -> null"})
        df[c] = num
    for c in cfg.logical("coordinate"):
        val = parse_coordinate(df[c])
        bad = df[c].str.strip().ne("") & val.isna()
        log.append({"step": "coordinate", "column": c, "rows": int(bad.sum()), "action": "unparseable coordinate -> null"})
        out_of_range = val.abs() > (90 if "lat" in c else 180)
        val[out_of_range] = None
        df[c] = val
    neg = [c for c in cfg.logical("number") if c.endswith("injuries") or c == "uninjured"]
    for c in neg:
        n = int((df[c] < 0).sum())
        if n:
            df.loc[df[c] < 0, c] = None
            log.append({"step": "number", "column": c, "rows": n, "action": "negative count -> null"})
    # 6. dates (formats from config, tried in order)
    min_rate = cfg.settings["data_quality"]["min_date_parse_rate"]
    for c in cfg.logical("date"):
        parsed = _parse_dates(df[c], cfg.settings["date_formats"].get(c, ["%Y-%m-%d"]))
        nonblank = df[c].ne("")
        rate = parsed[nonblank].notna().mean() if nonblank.any() else 1.0
        log.append({"step": "date", "column": c, "rows": int((nonblank & parsed.isna()).sum()),
                    "action": f"unparseable dates (parse rate {rate:.2%})"})
        if c in cfg.logical(required=True) and rate < min_rate:
            raise SchemaError(f"{c}: only {rate:.1%} of values parsed with formats "
                              f"{cfg.settings['date_formats'].get(c)} (minimum {min_rate:.0%}). Add the format to settings.json.")
        df[c] = parsed.dt.strftime("%Y-%m-%d")
    # 7. blanks -> NULL
    df[text_cols] = df[text_cols].replace("", None)
    # 8. optional analysis window
    start = cfg.settings.get("analysis_start_year")
    if start:
        keep = df["event_date"].str[:4].astype(float) >= start
        log.append({"step": "filter", "column": "event_date", "rows": int((~keep).sum()), "action": f"before {start} excluded"})
        df = df[keep]
    # 9. required not-null
    req = cfg.logical(required=True)
    nulls = df[req].isna().any(axis=1)
    if nulls.any():
        log.append({"step": "required", "column": ", ".join(req), "rows": int(nulls.sum()), "action": "rows with null required field dropped"})
        df = df[~nulls]
    return df.reset_index(drop=True)
