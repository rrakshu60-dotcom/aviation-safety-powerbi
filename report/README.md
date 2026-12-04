# Power BI report: `AviationSafety.pbip`

A complete **Power BI Project**: semantic model, Power Query, 42 library measures plus 2 parameter measures,
5 report pages plus a drill-through page, and the theme. A `.pbip` is Power BI Desktop's text-based, git-friendly
project format. It opens like a `.pbix`, and **File → Save as** turns it into a `.pbix` whenever you need a single file.

**Just want to look at it?** Open [`AviationSafety.pbix`](AviationSafety.pbix): a single-file copy with the data
already loaded, so no parameter or refresh is needed.

## Open it (about 2 minutes)
1. Run the ETL once so `data/warehouse/*.csv` exists. The CSVs are committed, so this is only needed for new data:
   `python run_all.py`.
2. Install **Power BI Desktop** (free, Windows; Microsoft Store or microsoft.com/power-bi/desktop). If it asks, enable
   *File → Options → Preview features → Power BI Project (.pbip) save option*.
3. Double-click `report/AviationSafety.pbip`.
4. **Transform data → Edit parameters → `ProjectFolder`**: set it to the folder you cloned this repo into, ending with
   a backslash, e.g. `C:\Users\you\aviation-safety-powerbi\`. This is the only machine-specific value.
5. Click **Refresh**. Every table loads from `data/warehouse/` and `config/`.
6. Optional: **File → Save as → .pbix**, then *Publish* to the Power BI service.

## What's inside
| Page | Visuals |
|---|---|
| Overview | computed title, year range / aircraft category / country slicers, 5 KPI cards, target status, accidents per year, 5-year rolling fatal rate, fatal rate by weather |
| Risk Factors | computed weather headline, *Min accidents* parameter, fatal rate by phase / purpose / operation class, coloured by `Relative Fatal Risk Colour` |
| Aircraft | *Top N* and *Min accidents* parameters, top manufacturers, ranking table (`RANKX`), fatal rate by engine type |
| Geography | domestic/international slicer, coordinate-coverage card, bubble chart by average coordinates per state, state and country bars |
| Data Quality | naive vs correct fatalities, injury-data coverage, ETL cleaning log, data-quality checks |
| Event Detail (drill-through) | right-click any event → *Drill through* → event facts and every aircraft involved |

Model: star schema with two facts (`FactEvent`, `FactAircraft`); single-direction relationships; `DimDate` marked as
the date table; auto date/time off; *What-If* tables `Min Accidents` and `Top N`; a row-level-security role
*Country Scoped* driven by `config/security_user_country.csv`. See `docs/02_data_model.md`.

## How it is built
`report/build_pbip.py` generates the whole project from the sources that are already version-controlled:

| Project part | Source |
|---|---|
| tables and column types | headers of `data/warehouse/*.csv` + the naming convention in `powerquery/04_Functions.pq` |
| Power Query (M) | `powerquery/*.pq` |
| measures, display folders, formats | `dax/measures.dax` |
| theme | `docs/theme/aviation_safety_theme.json` |
| relationships, pages, visual layout | `report/build_pbip.py` |

If the warehouse gains a column or the DAX library gains a measure, rerun `python report/build_pbip.py`. Nothing is
edited by hand.

**Validation.** Every report file (`definition.pbir`, `report.json`, `pages.json`, `page.json`, `visual.json`) is
validated against Microsoft's published PBIR JSON schemas ([microsoft/json-schemas](https://github.com/microsoft/json-schemas),
`fabric/item/report`). `tests/test_pbip.py` checks what a schema cannot: that every field used by a visual and every
reference in every DAX measure exists in the model, that relationship key types match, and that the drill-through
binding targets its page filter.

If you edit the report in Desktop and save, Desktop rewrites these files in place. That is expected; commit the result.
