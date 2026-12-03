# Build guide (Power BI Desktop, ~45 min)

The `.pbix` is a binary produced by Power BI Desktop on Windows; everything needed to rebuild it is version-controlled
as text (SQL, M, DAX, theme, config). Save your build as **`report/AviationSafety.pbip`** (Power BI Project — git-diffable).

1. `pip install -r requirements.txt` then `python run_all.py --download` (or place `AviationData.csv` in `data/raw/`).
2. Power BI Desktop → File → Options → Current file → Data load → untick *Auto date/time*.
3. Create the queries from `powerquery/` in file order; set `ProjectFolder` to your repo path. Disable load on
   `Settings`, `ColumnMap`, `ValueMaps`, functions and `RawStaging`.
4. Model view: relationships per `docs/02_data_model.md` (all single direction, one-to-many). Mark `DimDate` as date table on `date`.
5. Hide all `*_key` columns. Sort `month_name` by `month_no`, `weekday_name` by `weekday_no`.
6. Enter data → table `_Measures` → add the measures from `dax/measures.dax` with their display folders and formats.
7. What-If parameters `Min Accidents` (10–1000, default 100) and `Top N` (5–25, default 10); field parameter `Trend Measure`.
8. View → Themes → Browse → `docs/theme/aviation_safety_theme.json`.
9. Build pages per `docs/03_dashboard_design.md`.
10. Reconcile every card against `docs/kpi_reconciliation.md` (regenerated each run, so it always matches your data).
11. Optional RLS: load `config/security_user_country.csv`, create role *Country Scoped* (expression in `measures.dax`), test with *View as*.
12. Publish → schedule refresh after the ETL job (see runbook).

**Using a different/new NTSB extract:** drop the file in `data/raw/`, adjust `config/column_map.csv` if column names
differ (and `settings.json` for encoding/date formats), run `python run_all.py`, then *Refresh* in Power BI. No code or
DAX changes are needed.
