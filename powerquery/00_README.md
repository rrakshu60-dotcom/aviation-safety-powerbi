# Power Query (M) — config-driven

Create each query via **Transform data → New Source → Blank Query → Advanced Editor**, named as the file
(without number prefix). Files containing several `// ---------- Name ----------` blocks are one query per block.

| File | Query | Load? | Purpose |
|---|---|---|---|
| 01_ProjectFolder.pq | `ProjectFolder` | parameter | Repo root path; the only value you edit |
| 02_Settings.pq | `Settings` | no | Parses `config/settings.json` with `Json.Document` (same file the Python ETL uses) |
| 03_ConfigTables.pq | `ColumnMap`, `ValueMaps`, `Targets` | Targets only | Config CSVs as tables |
| 04_Functions.pq | `fnTypeByConvention`, `fnLoadWarehouseTable`, `fnPyToNetDateFormat`, `fnParseDate` | no | Reusable functions; **no table-specific column lists** — types are assigned by naming convention |
| 05_ModelTables.pq | `DimDate`, `DimLocation`, `DimAircraft`, `DimFlightContext`, `FactEvent`, `FactAircraft`, `DataQualityLog` | yes | Model tables loaded from the curated warehouse |
| 06_RawStaging.pq | `RawStaging` | no | Optional: the whole conform step re-implemented in M straight from the Kaggle file, driven by the config tables (rename via column map, trim/clean, case rules, value maps, multi-format dates). Row count must equal the warehouse's `fact_aircraft`. |

### Typing convention used by `fnTypeByConvention`
| Column name pattern | Type |
|---|---|
| `*_key`, `*_no`, `is_*`, `year`, `decade`, `*_injuries`, `uninjured`, `aircraft_involved`, `number_of_*`, `days_*`, `injuries_not_reported` | Whole number |
| `latitude`, `longitude`, `*_rate`, `*_pct` | Decimal |
| `date`, `*_date` | Date |
| everything else | Text |

So a new column added to the warehouse is typed automatically — no query edit needed.

**Query folding:** CSV sources do not fold. If the warehouse is moved to SQL Server/PostgreSQL, replace
`fnLoadWarehouseTable` with `Sql.Database(...){[Name=...]}[Data]`; all downstream steps stay foldable because
only type changes are applied after the source.
