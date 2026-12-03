# Refresh & maintenance runbook

| Step | Command | On failure |
|---|---|---|
| 1. Get data | `python scripts/kaggle_download.py --config config/settings.json` | 401/403 → check Kaggle credentials (`~/.kaggle/kaggle.json` or `KAGGLE_USERNAME`/`KAGGLE_KEY`) |
| 2. Build warehouse | `python -m etl.build_warehouse` | `SchemaError` names the missing column / bad date format → fix `config/`; `Data-quality gate failed` → read the `[FAIL]` line; curated CSVs are **not** overwritten, so the report keeps the last good data |
| 3. Insights & reconciliation | `python -m analysis.report` | — |
| 4. Tests | `python -m pytest -q` | fix before publishing |
| 5. Power BI refresh | Service scheduled refresh after step 2 | check gateway / file path parameter |

| Change request | Where | Code change? |
|---|---|---|
| Source column renamed | `config/column_map.csv` | No |
| New code value (e.g. new FAR part) | `config/value_maps.csv` | No |
| New date format | `settings.json → date_formats` | No |
| Different analysis window | `settings.json → analysis_start_year` | No |
| New target | `config/targets.csv` | No |
| New KPI | `dax/measures.dax` + KPI dictionary + `analysis/kpis.py` | Yes (reviewed) |
