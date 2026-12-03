# ✈️ Aviation Safety Analytics — Power BI · SQL · Power Query · DAX

**A config-driven Power BI solution on the real NTSB aviation accident database (Kaggle, 88,889 records, 1948–2022):**
requirements → Python/SQL ETL with a data-quality gate → star schema with two fact grains → config-driven Power Query →
41 DAX measures → **ready-to-open Power BI project** (5 pages + drill-through) → auto-generated insights and KPI reconciliation → 17 automated tests.

> **Business question:** *Is aviation getting safer — and which conditions turn an accident into a fatal one?*

![Overview](preview/page1_overview.png)

| | |
|---|---|
| ![Risk factors](preview/page2_risk_factors.png) | ![Data quality](preview/page3_data_quality.png) |

<sub>Previews are rendered from the warehouse with the same KPI definitions as the DAX (`preview/render_preview.py`).</sub>

## Open the Power BI report
[`report/AviationSafety.pbip`](report) is a complete Power BI Project: star-schema model, Power Query, all measures,
What-If parameters, row-level security, theme, and 5 report pages plus a drill-through page. Open it in Power BI
Desktop, set the `ProjectFolder` parameter to your clone, and click **Refresh**. *File → Save as* produces a `.pbix`.
The project is generated from the repo's own SQL output, M scripts and DAX library by `report/build_pbip.py`, and is
validated against Microsoft's published report schemas. Step-by-step instructions are in [`report/README.md`](report/README.md).

## Key findings
*Auto-generated from the data by `python -m analysis.report` — see [`docs/insights.md`](docs/insights.md).*

1. **84,183 accidents and 48,570 fatalities (1982–2022); 20.8% of accidents were fatal.**
2. **Accidents per year fell 29%** from the 1990s to the 2010s, **but the fatal share rose from 20.4% to 23.1%** — fewer accidents, not less severe ones.
3. **Weather is the strongest severity signal:** accidents in instrument conditions (IMC) are fatal **60.5%** of the time vs **16.1%** in visual conditions — **3.8×**.
4. **Manoeuvring** accidents are the deadliest phase (39% fatal); **landing** accidents are the most common but rarely fatal (1.9%).
5. **Amateur-built aircraft:** 27.8% fatal vs 20.0% for type-certificated (1.39×).
6. **Modelling matters:** summing injuries per aircraft row would invent **1,615 fatalities** (+3.3%), because 936 events involve more than one aircraft. The two-fact model prevents this.

## Built to work on any valid dataset — nothing hard-coded
| What changes | Where you change it | Code change? |
|---|---|---|
| Source file, encoding, Kaggle reference | `config/settings.json → source` | No |
| Column names / order | `config/column_map.csv` (logical ↔ source) | No |
| Codes & spelling variants (`VMC`, `UNK`, `091` …) | `config/value_maps.csv` | No |
| Date formats, casing rules, allowed domains, analysis window | `config/settings.json` | No |
| KPI targets | `config/targets.csv` (loaded into the model) | No |
| Date dimension range, report window, headlines | derived from the data | — |

The same config files are read by **both** the Python ETL and Power Query (`Json.Document` on `settings.json`,
CSV config tables), so the two paths can never drift apart. Tests prove it: the pipeline is re-run on a copy of the
data with **renamed and re-ordered columns**, with **optional columns removed**, with a **new date format**, and with a
different analysis window — each handled by config alone, while a missing required column fails with a clear message.

## What this project demonstrates

| Skill (job requirement) | Evidence |
|---|---|
| **Power BI dashboards** | ready-to-open [`report/AviationSafety.pbip`](report) (5 pages + drill-through), design spec [`docs/03_dashboard_design.md`](docs/03_dashboard_design.md), accessible theme, previews |
| **DAX** | [`dax/measures.dax`](dax/measures.dax) — CROSSFILTER inside measures for a two-fact model, time intelligence (SAMEPERIODLASTYEAR, DATESINPERIOD rolling 5-yr), RANKX with a minimum-sample What-If, TOPN, data-driven targets via LOOKUPVALUE, relative-risk measure, dynamic titles & narrative headline, field parameter, RLS |
| **Power Query** | [`powerquery/`](powerquery) — parameterised project folder, JSON settings, config-driven rename / clean / case / value-map / multi-format date parsing, typing by naming convention, custom functions |
| **Data modelling** | [`docs/02_data_model.md`](docs/02_data_model.md) — star schema, event vs aircraft grain, junk dimensions, "Not reported" members, single-direction relationships |
| **SQL / ETL** | [`sql/01_star_schema.sql`](sql/01_star_schema.sql) (recursive CTE date dim, window functions, grain-aware aggregation), [`etl/`](etl) extract → conform → load → validate → export, data-quality gate that blocks bad refreshes |
| **Requirements gathering** | [`docs/01_requirements.md`](docs/01_requirements.md) — stakeholder questions → traceability matrix → KPI dictionary |
| **Maintaining & refreshing** | [`docs/05_runbook.md`](docs/05_runbook.md), `run_all.py`, Kaggle downloader |
| **Accuracy** | [`docs/kpi_reconciliation.md`](docs/kpi_reconciliation.md) (independent pandas re-computation), 17 pytest tests incl. Power BI project consistency |
| **Documentation** | this README, build guide, insights |

## Data-quality issues found in the real data (and fixed by config)
| Issue | Rows | Rule |
|---|---:|---|
| Manufacturer spelling variants (`Cessna` / `CESSNA`) | 21,874 | title-case rule |
| Coded weather values (`VMC`, `IMC`, `UNK`, `Unk`) | 84,397 | value map |
| Regulation codes vs labels mixed (`091` vs `Part 91: General Aviation`) | 24,462 | value map |
| Narrative text leaking into the *report status* field | 18,596 | domain rule |
| Coordinates in two formats (decimal and `332739N`) | ~22,000 | coordinate parser |
| Injury totals repeated on each aircraft row | 936 events | event-grain fact |
| Sparse pre-1982 records | 7 | analysis window |

## Run it
```bash
pip install -r requirements.txt
python run_all.py --download      # Kaggle → warehouse → insights → previews → tests
# or step by step:
python scripts/kaggle_download.py --config config/settings.json
python -m etl.build_warehouse     # [--input other_file.csv] [--config-dir other_config/]
python -m analysis.report
python -m preview.render_preview
python -m pytest -q
```
Kaggle credentials: `~/.kaggle/kaggle.json`, or `KAGGLE_USERNAME` + `KAGGLE_KEY`, or `KAGGLE_API_TOKEN`.
Then build the report with [`docs/04_build_guide.md`](docs/04_build_guide.md).

## Repository layout
```
config/      settings.json · column_map.csv · value_maps.csv · targets.csv · security_user_country.csv
etl/         config loader · extract/conform · build_warehouse orchestrator
sql/         01 star schema · 02 data-quality checks
powerquery/  config-driven M scripts          dax/  measures.dax
report/      AviationSafety.pbip (Power BI Project) + build_pbip.py generator
analysis/    independent KPI calc + auto-generated insights      preview/  page renders
docs/        requirements · data model · dashboard design · build guide · runbook · insights · reconciliation · theme
data/        raw/ (download) · sample/ (test fixture) · warehouse/ (curated CSVs for Power BI)
tests/       17 pytest tests (pipeline + Power BI project consistency)
```

**Data:** [NTSB aviation accident database via Kaggle](https://www.kaggle.com/datasets/yassereleraky/aviation-accident-ntsb) — CC0 Public Domain.
