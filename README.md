# Aviation Safety Analytics

A Power BI report on the NTSB aviation accident database, built on a SQL star schema, config-driven Power Query and a DAX measure library.

![Overview page](screenshots/overview.jpg)

| | |
|---|---|
| ![Risk factors page](screenshots/risk_factors.jpg) | ![Aircraft page](screenshots/aircraft.jpg) |
| ![Geography page](screenshots/geography.jpg) | ![Data quality page](screenshots/data_quality.jpg) |

## Business question

Is aviation getting safer, and which conditions turn an accident into a fatal one?

## Data

NTSB aviation accident database, downloaded from [Kaggle](https://www.kaggle.com/datasets/yassereleraky/aviation-accident-ntsb). It has 88,889 records from 1948 to 2022 and is released as CC0 Public Domain. The analysis uses 1982 to 2022, because earlier years are sparse.

## Key findings

These come from [`docs/insights.md`](docs/insights.md), which `python -m analysis.report` writes from the warehouse.

1. There were 84,183 accidents and 48,570 fatalities from 1982 to 2022. 20.8% of accidents were fatal.
2. Accidents per year fell 29% from the 1990s to the 2010s. Over the same time the fatal share rose from 20.4% to 23.1%, so there are fewer accidents but they are not less severe.
3. Weather is the strongest severity signal. Accidents in instrument conditions (IMC) were fatal 60.5% of the time, against 16.1% in visual conditions.
4. Maneuvering is the deadliest phase of flight (39.0% fatal). Landing accidents are the most common but rarely fatal (1.9%).
5. Amateur-built aircraft had a fatal rate of 27.8%, against 20.0% for type-certificated aircraft.
6. Summing injuries per aircraft row would add 1,615 fatalities (+3.3%), because 936 events involve more than one aircraft. The model keeps events and aircraft in separate fact tables to avoid this.

The data has no flight-hours figure, so these are severity rates (share of accidents that are fatal), not risk per hour flown.

## How it was built

1. **Requirements.** Stakeholder questions, a traceability matrix and a KPI dictionary are in [`docs/01_requirements.md`](docs/01_requirements.md).
2. **ETL.** Python and SQL load the raw CSV into SQLite, clean it and run data-quality checks. A failed error-level check stops the refresh. Column names, value codes, date formats and the analysis window are all set in `config/`, not in code.
3. **Star schema.** [`sql/01_star_schema.sql`](sql/01_star_schema.sql) builds an event fact, an aircraft fact and the date, location, aircraft and flight-context dimensions. The design notes are in [`docs/02_data_model.md`](docs/02_data_model.md).
4. **Power Query.** The M scripts in [`powerquery/`](powerquery) read the same config files as the Python ETL, so both paths apply the same rules.
5. **DAX.** [`dax/measures.dax`](dax/measures.dax) holds 42 measures: time intelligence (prior year, 5-year rolling rate), RANKX with a minimum-sample threshold, Top N, targets read from a table, relative risk, dynamic titles and a computed headline.
6. **Report.** [`report/AviationSafety.pbip`](report) is a Power BI Project with five pages and a drill-through page. `report/build_pbip.py` writes it from the SQL output, M scripts and DAX library.
7. **Checks.** [`docs/kpi_reconciliation.md`](docs/kpi_reconciliation.md) recomputes every KPI in pandas and compares the results. There are 17 pytest tests.

### Data-quality issues found and fixed

| Issue | Rows | Fix |
|---|---:|---|
| Manufacturer spelling variants (`Cessna` / `CESSNA`) | 21,874 | title-case rule |
| Coded weather values (`VMC`, `IMC`, `UNK`) | 84,397 | value map |
| Regulation codes mixed with labels (`091` / `Part 91`) | 24,462 | value map |
| Narrative text in the report status field | 18,596 | domain rule |
| Injury totals repeated on each aircraft row | 936 events | event-level fact table |
| Records before 1982 | 7 | analysis window |

## How to run

```bash
pip install -r requirements.txt
python run_all.py --download      # download, build the warehouse, write insights, run tests
```

Or step by step:

```bash
python scripts/kaggle_download.py --config config/settings.json
python -m etl.build_warehouse
python -m analysis.report
python -m pytest -q
```

Kaggle credentials go in `~/.kaggle/kaggle.json` or the `KAGGLE_USERNAME` and `KAGGLE_KEY` environment variables.

To view the report, open `report/AviationSafety.pbix` in Power BI Desktop; the data is already loaded. To work on it, open `report/AviationSafety.pbip` instead, then set the `ProjectFolder` parameter to your clone's folder (Transform data, Edit parameters) and click Refresh. [`report/README.md`](report/README.md) has the details.

## Repository layout

```
config/      settings, column map, value maps, KPI targets
etl/         extract, conform and load into the warehouse
sql/         star schema and data-quality checks
powerquery/  M scripts
dax/         measures.dax
report/      AviationSafety.pbip, AviationSafety.pbix and the script that builds them
analysis/    pandas KPI calculation and the insights report
preview/     static page previews drawn with matplotlib
docs/        requirements, data model, dashboard design, build guide, runbook, insights
data/        raw download, test sample, warehouse CSVs
tests/       pytest tests
screenshots/ report pages in Power BI Desktop
```

## Skills

Power BI, DAX, Power Query (M), SQL, data modelling, Python (pandas), data-quality testing, requirements documentation.

## Licence

MIT. See [LICENSE](LICENSE).
