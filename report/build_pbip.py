"""Generate the Power BI Project (AviationSafety.pbip) from the version-controlled sources.

Everything in the project is derived, nothing is typed in twice:
  * tables and columns   <- headers of data/warehouse/*.csv (+ the typing convention used by Power Query)
  * Power Query (M)      <- powerquery/*.pq
  * measures             <- dax/measures.dax (names, expressions, display folders, format strings)
  * theme                <- docs/theme/aviation_safety_theme.json
  * report pages         <- PAGES below (layout only: which field goes in which visual)

Run:  python report/build_pbip.py
Open: report/AviationSafety.pbip in Power BI Desktop, set the ProjectFolder parameter, Refresh.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
NAME = "AviationSafety"
SM_DIR = OUT / f"{NAME}.SemanticModel"
RP_DIR = OUT / f"{NAME}.Report"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric"
V_REPORT, V_PAGE, V_VISUAL = "3.0.0", "2.0.0", "2.3.0"
PAGE_W, PAGE_H = 1280, 720

SETTINGS = json.loads((ROOT / "config/settings.json").read_text(encoding="utf-8"))
WAREHOUSE = ROOT / SETTINGS["warehouse"]["export_dir"]

# warehouse file -> model table name (the M query names in powerquery/05_ModelTables.pq)
WAREHOUSE_TABLES = {
    "dim_date": "DimDate",
    "dim_location": "DimLocation",
    "dim_aircraft": "DimAircraft",
    "dim_flight_context": "DimFlightContext",
    "fact_event": "FactEvent",
    "fact_aircraft": "FactAircraft",
    "data_quality_log": "DataQualityLog",
    "data_quality_checks": "DataQualityChecks",
}
CONFIG_TABLES = {"Targets": "config/targets.csv", "SecurityUserCountry": "config/security_user_country.csv"}

RELATIONSHIPS = [  # from (many) -> to (one); all single direction, see docs/02_data_model.md
    ("FactEvent", "date_key", "DimDate", "date_key"),
    ("FactEvent", "location_key", "DimLocation", "location_key"),
    ("FactAircraft", "event_key", "FactEvent", "event_key"),
    ("FactAircraft", "aircraft_key", "DimAircraft", "aircraft_key"),
    ("FactAircraft", "context_key", "DimFlightContext", "context_key"),
]
SORT_BY = {("DimDate", "month_name"): "month_no", ("DimDate", "weekday_name"): "weekday_no"}
WHAT_IF = [  # (table, min, max, step, default) — documented in dax/measures.dax
    ("Min Accidents", 10, 1000, 10, 100),
    ("Top N", 5, 25, 1, 10),
]


# --------------------------------------------------------------------------- semantic model
def m_type(col: str) -> str:
    """Python port of fnTypeByConvention (powerquery/04_Functions.pq) -> TOM data type."""
    is_int = (col.endswith("_key") or col.endswith("_no") or col.startswith("is_")
              or col in {"year", "decade", "uninjured", "aircraft_involved", "injuries_not_reported"}
              or col.endswith("_injuries") or col.startswith("number_of_") or col.startswith("days_"))
    if is_int:
        return "int64"
    if col in {"latitude", "longitude"} or col.endswith("_rate") or col.endswith("_pct"):
        return "double"
    if col == "date" or col.endswith("_date"):
        return "dateTime"
    return "string"


def csv_header(path: Path) -> list[str]:
    with path.open(encoding="utf-8", newline="") as f:
        return next(csv.reader(f))


def pq_sections() -> dict[str, str]:
    """Split powerquery/*.pq into named queries ('// ---------- Name ----------' markers, else file name)."""
    out: dict[str, str] = {}
    for f in sorted((ROOT / "powerquery").glob("*.pq")):
        text = f.read_text(encoding="utf-8")
        parts = re.split(r"^// -{5,} (\w+) -{5,}.*$", text, flags=re.M)
        if len(parts) == 1:
            out[f.stem.split("_", 1)[1]] = text.strip()
        else:
            for name, body in zip(parts[1::2], parts[2::2]):
                out[name] = body.strip()
    return out


def parse_measures() -> list[dict]:
    """Read dax/measures.dax: 'Name =' starts a measure, '// -- Folder: X' sets the folder,
    '// Format: fmt' sets the format string. Commented-out blocks (field parameter, RLS) are skipped."""
    measures, folder, cur = [], "", None
    for line in (ROOT / "dax/measures.dax").read_text(encoding="utf-8").splitlines():
        if m := re.match(r"^// -- Folder: (.+?) -+\s*$", line):
            folder, cur = m.group(1).strip(), None
            continue
        if line.startswith("// ====="):
            cur = None
            continue
        if m := re.match(r"^([^/\s][^=]*?) =\s*$", line):
            cur = {"name": m.group(1).strip(), "lines": [], "folder": folder, "format": None}
            measures.append(cur)
            continue
        if cur is None:
            continue
        if m := re.match(r"^// Format: (\S+)", line):
            cur["format"] = m.group(1)
            continue
        cur["lines"].append(line)
    for m in measures:
        while m["lines"] and not m["lines"][-1].strip():
            m["lines"].pop()
        m["expression"] = m.pop("lines")
    return measures


def build_model() -> dict:
    pq = pq_sections()
    tables = []

    def m_table(name: str, columns: list[str], m_expr: str, hidden=False, types=None) -> dict:
        cols = []
        for c in columns:
            col = {"name": c, "dataType": (types or {}).get(c, m_type(c)), "sourceColumn": c,
                   "summarizeBy": "none"}
            if c.endswith("_key"):
                col["isHidden"] = True
            if (name, c) in SORT_BY:
                col["sortByColumn"] = SORT_BY[(name, c)]
            if col["dataType"] == "dateTime":
                col["formatString"] = "yyyy-mm-dd"
            cols.append(col)
        t = {"name": name, "columns": cols,
             "partitions": [{"name": name, "mode": "import", "source": {"type": "m", "expression": m_expr.splitlines()}}]}
        if hidden:
            t["isHidden"] = True
        return t

    for file, table in WAREHOUSE_TABLES.items():
        cols = csv_header(WAREHOUSE / f"{file}.csv")
        expr = pq[table]  # every model table has its query in powerquery/
        types = {"rows": "int64", "failing_rows": "int64"}
        tables.append(m_table(table, cols, expr, types=types))

    for table, rel in CONFIG_TABLES.items():
        cols = csv_header(ROOT / rel)
        expr = pq[table]
        types = {"target": "double"} if table == "Targets" else {}
        tables.append(m_table(table, cols, expr, hidden=(table == "SecurityUserCountry"), types=types))

    date = next(t for t in tables if t["name"] == "DimDate")
    date["dataCategory"] = "Time"
    for c in date["columns"]:
        if c["name"] == "date":
            c["isKey"] = True

    for name, lo, hi, step, default in WHAT_IF:
        tables.append({
            "name": name,
            # isNameInferred must be False: GENERATESERIES names its column [Value], and an inferred name would
            # replace the column name the measures and slicers refer to
            "columns": [{"name": name, "dataType": "int64", "type": "calculatedTableColumn", "isNameInferred": False,
                         "isDataTypeInferred": True, "sourceColumn": "[Value]", "summarizeBy": "none", "formatString": "0"}],
            "partitions": [{"name": name, "mode": "import",
                            "source": {"type": "calculated", "expression": f"GENERATESERIES({lo}, {hi}, {step})"}}],
            "measures": [{"name": f"{name} Value", "expression": f"SELECTEDVALUE('{name}'[{name}], {default})",
                          "formatString": "0"}],
        })

    measures = []
    for m in parse_measures():
        md = {"name": m["name"], "expression": m["expression"] if len(m["expression"]) > 1 else m["expression"][0].strip()}
        if m["format"]:
            md["formatString"] = m["format"]
        if m["folder"]:
            md["displayFolder"] = m["folder"]
        measures.append(md)
    tables.append({
        "name": "_Measures",
        "columns": [{"name": "Column", "dataType": "string", "isHidden": True, "sourceColumn": "Column"}],
        "partitions": [{"name": "_Measures", "mode": "import", "source": {"type": "m", "expression": [
            "let", '    Source = #table(type table [Column = text], {})', "in", "    Source"]}}],
        "measures": measures,
    })

    expressions = []
    for name in ["ProjectFolder", "Settings", "ColumnMap", "ValueMaps", "fnTypeByConvention", "fnLoadWarehouseTable",
                 "fnPyToNetDateFormat", "fnParseDate", "RawStaging"]:
        expr = {"name": name, "kind": "m", "expression": pq[name].splitlines()}
        if name == "ProjectFolder":
            expr["annotations"] = [{"name": "PBI_ResultType", "value": "Text"}]
        expressions.append(expr)

    relationships = []
    for ft, fc, tt, tc in RELATIONSHIPS:
        rid = hashlib.md5(f"{ft}{fc}{tt}{tc}".encode()).hexdigest()
        relationships.append({"name": f"{rid[:8]}-{rid[8:12]}-{rid[12:16]}-{rid[16:20]}-{rid[20:32]}",
                              "fromTable": ft, "fromColumn": fc, "toTable": tt, "toColumn": tc})

    rls = ("[country] IN CALCULATETABLE ( VALUES ( SecurityUserCountry[country] ), "
           "SecurityUserCountry[user_email] = LOWER ( USERPRINCIPALNAME () ) )")
    return {
        "compatibilityLevel": 1567,
        "model": {
            "culture": "en-US",
            "dataAccessOptions": {"legacyRedirects": True, "returnErrorValuesAsNull": True},
            "defaultPowerBIDataSourceVersion": "powerBI_V3",
            "sourceQueryCulture": "en-US",
            "tables": tables,
            "relationships": relationships,
            "expressions": expressions,
            "roles": [{"name": "Country Scoped", "modelPermission": "read",
                       "tablePermissions": [{"name": "DimLocation", "filterExpression": rls}]}],
            "annotations": [{"name": "__PBI_TimeIntelligenceEnabled", "value": "0"},
                            {"name": "PBI_QueryOrder", "value": json.dumps(
                                [e["name"] for e in expressions] + [t["name"] for t in tables
                                                                    if t["partitions"][0]["source"]["type"] == "m"])}],
        },
    }


# --------------------------------------------------------------------------- report helpers
def lit(v):
    if isinstance(v, bool):
        s = "true" if v else "false"
    elif isinstance(v, (int, float)):
        s = f"{v}D"
    else:
        s = "'" + str(v).replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": s}}}


def col(table, column):
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": column}}


def mea(name, table="_Measures"):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": table}}, "Property": name}}


def proj(field):
    kind = "Column" if "Column" in field else "Measure"
    entity, prop = field[kind]["Expression"]["SourceRef"]["Entity"], field[kind]["Property"]
    return {"field": field, "queryRef": f"{entity}.{prop}", "nativeQueryRef": prop}


def uid(*parts) -> str:
    return hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:20]


def visual(page, idx, vtype, pos, roles, title, alt, objects=None, sort=None, filters=None, title_measure=None):
    x, y, w, h = pos
    v = {"visualType": vtype,
         "query": {"queryState": {r: {"projections": [proj(f) for f in fs]} for r, fs in roles.items()}},
         "visualContainerObjects": {
             "title": [{"properties": {"show": lit(True),
                                       "text": {"expr": mea(title_measure)} if title_measure else lit(title)}}],
             "general": [{"properties": {"altText": lit(alt)}}]}}
    if sort:
        fld, direction = sort
        v["query"]["sortDefinition"] = {"sort": [{"field": fld, "direction": direction}], "isDefaultSort": False}
    if objects:
        v["objects"] = objects
    c = {"$schema": f"{SCHEMA}/item/report/definition/visualContainer/{V_VISUAL}/schema.json",
         "name": uid(page, idx), "position": {"x": x, "y": y, "z": idx * 1000, "width": w, "height": h,
                                              "tabOrder": idx * 1000},
         "visual": v}
    if filters:
        c["filterConfig"] = {"filters": filters}
    return c


def card(page, idx, pos, measure, label):
    return visual(page, idx, "card", pos, {"Values": [mea(measure)]}, label, f"{label} (card)",
                  objects={"categoryLabels": [{"properties": {"show": lit(True)}}]})


def bar(page, idx, pos, cat, val, title, alt, colour_measure=None, title_measure=None):
    objects = None
    if colour_measure:
        objects = {"dataPoint": [{"properties": {"fill": {"solid": {"color": {"expr": mea(colour_measure)}}}},
                                  "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}}]}
    return visual(page, idx, "clusteredBarChart", pos, {"Category": [cat], "Y": [val]}, title, alt,
                  objects=objects, sort=(val, "Descending"), title_measure=title_measure)


def slicer(page, idx, pos, field, title, mode="Dropdown", single=False):
    # the slicer's own header repeats the raw column name; the visual title carries the readable label instead
    objects = {"data": [{"properties": {"mode": lit(mode)}}], "header": [{"properties": {"show": lit(False)}}]}
    if single:
        objects["selection"] = [{"properties": {"singleSelect": lit(True)}}]
    return visual(page, idx, "slicer", pos, {"Values": [field]}, title, f"Slicer: {title}", objects=objects)


def table(page, idx, pos, fields, title, alt, sort=None):
    return visual(page, idx, "tableEx", pos, {"Values": fields}, title, alt, sort=sort)


def textbox_title(page, idx, pos, measure_name, font_size=20):
    """Card bound to a text measure, used as a computed page heading (no visual title, no category label)."""
    v = visual(page, idx, "card", pos, {"Values": [mea(measure_name)]}, measure_name, f"Heading: {measure_name}",
               objects={"categoryLabels": [{"properties": {"show": lit(False)}}],
                        "labels": [{"properties": {"fontSize": lit(font_size)}}]})
    v["visual"]["visualContainerObjects"]["title"] = [{"properties": {"show": lit(False)}}]
    return v


# --------------------------------------------------------------------------- pages
def build_pages():
    pages = []

    def page(name, display, visuals, **extra):
        pages.append(({"$schema": f"{SCHEMA}/item/report/definition/page/{V_PAGE}/schema.json",
                       "name": name, "displayName": display, "displayOption": "FitToPage",
                       "height": PAGE_H, "width": PAGE_W, **extra}, visuals))

    # 1 Overview -----------------------------------------------------------------
    p = "overview"
    kpis = [("Accidents", "Accidents"), ("Fatal Accidents", "Fatal accidents"), ("Fatalities", "Fatalities"),
            ("Fatal Accident Rate %", "Fatal accident rate"), ("Aircraft Destroyed %", "Aircraft destroyed")]
    vs = [textbox_title(p, 1, (16, 8, 560, 64), "Title – Window"),
          slicer(p, 2, (592, 8, 220, 64), col("DimDate", "year"), "Year", mode="Between"),
          slicer(p, 3, (824, 8, 220, 64), col("DimAircraft", "aircraft_category"), "Aircraft category"),
          slicer(p, 4, (1056, 8, 208, 64), col("DimLocation", "country"), "Country")]
    for i, (m, label) in enumerate(kpis):
        vs.append(card(p, 10 + i, (16 + i * 251, 76, 239, 96), m, label))
    vs.append(card(p, 15, (16, 180, 300, 60), "Fatal Rate Status", "Fatal rate vs target"))
    vs.append(visual(p, 20, "lineChart", (16, 252, 620, 220), {"Category": [col("DimDate", "year")], "Y": [mea("Accidents")]},
                     "Accidents per year", "Line chart of accidents per year"))
    vs.append(visual(p, 21, "lineChart", (644, 252, 620, 220),
                     {"Category": [col("DimDate", "year")], "Y": [mea("Fatal Accident Rate % 5Y Rolling")]},
                     "Fatal accident rate (5-year rolling)", "Line chart of the 5-year rolling fatal accident rate"))
    vs.append(bar(p, 22, (16, 484, 1248, 220), col("DimFlightContext", "weather_condition"), mea("Fatal Accident Rate %"),
                  "Fatal accident rate by weather condition", "Bar chart of fatal accident rate by weather condition"))
    page(p, "Overview", vs)

    # 2 Risk factors -------------------------------------------------------------
    p = "risk_factors"
    rate = mea("Fatal Accident Rate % (min sample)")
    vs = [textbox_title(p, 1, (16, 8, 940, 72), "Headline – Weather", font_size=14),
          slicer(p, 2, (968, 8, 296, 72), col("Min Accidents", "Min Accidents"), "Minimum accidents per group", single=True),
          bar(p, 3, (16, 92, 410, 612), col("DimFlightContext", "phase_of_flight"), rate,
              "Fatal accident rate by phase of flight", "Bar chart of fatal accident rate by phase of flight",
              colour_measure="Relative Fatal Risk Colour"),
          bar(p, 4, (436, 92, 410, 612), col("DimFlightContext", "purpose_of_flight"), rate,
              "Fatal accident rate by purpose of flight", "Bar chart of fatal accident rate by purpose of flight",
              colour_measure="Relative Fatal Risk Colour"),
          bar(p, 5, (856, 92, 408, 612), col("DimFlightContext", "operation_class"), rate,
              "Fatal accident rate by operation class", "Bar chart of fatal accident rate by operation class",
              colour_measure="Relative Fatal Risk Colour")]
    page(p, "Risk Factors", vs)

    # 3 Aircraft -----------------------------------------------------------------
    p = "aircraft"
    vs = [slicer(p, 1, (16, 8, 240, 64), col("Top N", "Top N"), "Top N manufacturers", single=True),
          slicer(p, 2, (268, 8, 240, 64), col("Min Accidents", "Min Accidents"), "Minimum accidents", single=True),
          slicer(p, 3, (520, 8, 240, 64), col("DimAircraft", "aircraft_category"), "Aircraft category"),
          bar(p, 4, (16, 76, 620, 628), col("DimAircraft", "make"), mea("Accidents (Top N makes)"),
              "Top manufacturers by accidents", "Bar chart of the top manufacturers by number of accidents"),
          table(p, 5, (644, 76, 620, 380), [col("DimAircraft", "make"), mea("Accidents (min sample)"),
                                             mea("Fatal Accident Rate % (min sample)"),
                                             mea("Make Rank (Accidents)"), mea("Make Rank (Fatal Rate)")],
                "Manufacturer ranking", "Table of manufacturers with accidents, fatal rate and ranks",
                sort=(mea("Make Rank (Accidents)"), "Ascending")),
          bar(p, 6, (644, 464, 620, 240), col("DimAircraft", "engine_type"), mea("Fatal Accident Rate % (min sample)"),
              "Fatal accident rate by engine type", "Bar chart of fatal accident rate by engine type")]
    page(p, "Aircraft", vs)

    # 4 Geography ----------------------------------------------------------------
    p = "geography"
    vs = [slicer(p, 1, (16, 8, 300, 64), col("DimLocation", "domestic_flag"), "Domestic / international"),
          card(p, 2, (328, 8, 260, 64), "Coordinates Coverage %", "Events with coordinates"),
          visual(p, 3, "scatterChart", (16, 76, 760, 628),
                 {"Category": [col("DimLocation", "state_code")], "X": [mea("Avg Longitude")],
                  "Y": [mea("Avg Latitude")], "Size": [mea("Accidents")]},
                 "Where accidents happen (bubble = accidents, positioned by average coordinates)",
                 "Bubble chart positioned by average latitude and longitude per state, sized by accidents"),
          bar(p, 4, (784, 76, 480, 300), col("DimLocation", "state_code"), mea("Accidents"),
              "Accidents by state", "Bar chart of accidents by state"),
          bar(p, 5, (784, 384, 480, 320), col("DimLocation", "country"), mea("Accidents"),
              "Accidents by country", "Bar chart of accidents by country")]
    page(p, "Geography", vs)

    # 5 Data quality -------------------------------------------------------------
    p = "data_quality"
    vs = [card(p, 1, (16, 8, 300, 96), "Fatalities", "Fatalities (counted once per event)"),
          card(p, 2, (328, 8, 300, 96), "Fatalities (naive, double-counted)", "Fatalities if summed per aircraft"),
          card(p, 3, (640, 8, 300, 96), "Injury Data Not Reported %", "Events without injury data"),
          card(p, 4, (952, 8, 312, 96), "Multi-Aircraft Events", "Multi-aircraft events"),
          table(p, 5, (16, 116, 760, 588), [col("DataQualityLog", c) for c in csv_header(WAREHOUSE / "data_quality_log.csv")],
                "Cleaning log", "Table of every cleaning rule applied by the ETL"),
          table(p, 6, (784, 116, 480, 588),
                [col("DataQualityChecks", c) for c in csv_header(WAREHOUSE / "data_quality_checks.csv")],
                "Data-quality checks", "Table of data-quality checks with failing rows and severity")]
    page(p, "Data Quality", vs)

    # Drill-through: event detail ----------------------------------------------
    p = "event_detail"
    flt = "drill_event_id"
    vs = [table(p, 1, (16, 16, 1248, 140),
                [col("FactEvent", c) for c in ["event_id", "investigation_type", "weather_condition", "fatal_injuries",
                                               "serious_injuries", "minor_injuries", "uninjured", "highest_injury"]]
                + [col("DimDate", "date"), col("DimLocation", "location"), col("DimLocation", "country")],
                "Event", "Table with the selected event's date, location and injuries"),
          table(p, 2, (16, 168, 1248, 536),
                [col("FactAircraft", "accident_number"), col("FactAircraft", "registration"), col("DimAircraft", "make"),
                 col("DimAircraft", "model"), col("DimAircraft", "aircraft_category"), col("FactAircraft", "aircraft_damage"),
                 col("DimFlightContext", "phase_of_flight"), col("DimFlightContext", "purpose_of_flight"),
                 col("FactAircraft", "air_carrier")],
                "Aircraft involved", "Table of every aircraft involved in the selected event")]
    page(p, "Event Detail", vs, type="Drillthrough",
         pageBinding={"name": "drill_event", "type": "Drillthrough", "parameters": [
             {"name": "drill_event_param", "boundFilter": flt, "fieldExpr": col("FactEvent", "event_id")}]},
         filterConfig={"filters": [{"name": flt, "field": col("FactEvent", "event_id"), "type": "Categorical",
                                    "howCreated": "Drillthrough"}]})
    return pages


# --------------------------------------------------------------------------- write
def write_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    for d in (SM_DIR, RP_DIR):
        if d.exists():
            shutil.rmtree(d)

    write_json(OUT / f"{NAME}.pbip", {
        "$schema": f"{SCHEMA}/pbip/pbipProperties/1.0.0/schema.json", "version": "1.0",
        "artifacts": [{"report": {"path": f"{NAME}.Report"}}], "settings": {"enableAutoRecovery": True}})

    write_json(SM_DIR / "definition.pbism", {
        "$schema": f"{SCHEMA}/item/semanticModel/definitionProperties/1.0.0/schema.json", "version": "4.2",
        "settings": {}})
    write_json(SM_DIR / "model.bim", build_model())

    write_json(RP_DIR / "definition.pbir", {
        "$schema": f"{SCHEMA}/item/report/definitionProperties/2.0.0/schema.json", "version": "4.0",
        "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})

    theme_src = ROOT / "docs/theme/aviation_safety_theme.json"
    theme_name = theme_src.name
    res = RP_DIR / "StaticResources/RegisteredResources" / theme_name
    res.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(theme_src, res)

    d = RP_DIR / "definition"
    write_json(d / "version.json", {"$schema": f"{SCHEMA}/item/report/definition/versionMetadata/1.0.0/schema.json",
                                    "version": "2.0.0"})
    write_json(d / "report.json", {
        "$schema": f"{SCHEMA}/item/report/definition/report/{V_REPORT}/schema.json",
        "themeCollection": {"customTheme": {"name": theme_name, "type": "RegisteredResources",
                                            "reportVersionAtImport": {"visual": V_VISUAL, "page": V_PAGE,
                                                                      "report": V_REPORT}}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources",
                              "items": [{"name": theme_name, "path": theme_name, "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "defaultDrillFilterOtherVisuals": True,
                     "allowChangeFilterTypes": True, "useEnhancedTooltips": True}})

    pages = build_pages()
    write_json(d / "pages/pages.json", {"$schema": f"{SCHEMA}/item/report/definition/pagesMetadata/1.0.0/schema.json",
                                        "pageOrder": [p["name"] for p, _ in pages], "activePageName": pages[0][0]["name"]})
    for p, visuals in pages:
        write_json(d / "pages" / p["name"] / "page.json", p)
        for v in visuals:
            write_json(d / "pages" / p["name"] / "visuals" / v["name"] / "visual.json", v)

    (OUT / ".gitignore").write_text("**/.pbi/localSettings.json\n**/.pbi/cache.abf\n", encoding="utf-8")
    n_vis = sum(len(v) for _, v in pages)
    print(f"Wrote {OUT / (NAME + '.pbip')}: {len(pages)} pages, {n_vis} visuals")


if __name__ == "__main__":
    main()
