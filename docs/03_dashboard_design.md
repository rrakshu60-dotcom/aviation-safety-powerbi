# Dashboard design

Canvas 1280×720 · theme `docs/theme/aviation_safety_theme.json` · previews in `preview/`.

| Page | Layout (top → bottom) | Notes |
|---|---|---|
| 1 Overview | Title + slicers (year range, aircraft category, country) · 5 KPI cards · *Accidents per year* line · *Fatal accident rate (5-yr rolling)* line · weather severity bar | Two separate line charts instead of a dual axis: different units, one y-scale each |
| 2 Risk Factors | Phase / purpose / operation class bars of `Fatal Accident Rate %` sorted desc, coloured by `Relative Fatal Risk Colour`; `Headline – Weather` card | Bars start at zero; `Min Accidents` slider hides tiny groups |
| 3 Aircraft | Top-N manufacturers by accidents · table make × accidents × fatal rate × rank · engine-type bar | Field parameter switches the measure |
| 4 Geography | Map bubbles (lat/long, size = accidents) · state bar (domestic) · country bar (international) | Lat/long populated for ~39% of events — noted in subtitle |
| 5 Data Quality | DQ log table (rule, column, rows) · checks table · *naive vs correct fatalities* cards · `Injury Data Not Reported %` | Builds trust; explains the model |
| Drill-through: Event Detail | Event id, date, location, aircraft list, injuries, damage | From any visual on Event/Aircraft |

## Chart-selection rationale
| Message | Chart | Rejected |
|---|---|---|
| Trend of volume and severity | two aligned line charts | dual-axis combo (implies false correlation; two scales) |
| Compare a rate across 5–15 categories | sorted horizontal bar | pie/donut (rates don't sum to 100%) |
| Rank manufacturers | Top-N bar with a minimum-sample rule | treemap (hard to compare) |
| Where | bubble map + bars | filled map (area bias: big states look worse) |

## Accessibility
Colour-blind-safe categorical palette; severity colour always paired with text (`▲ above target`); alt text on every
visual; tab order set; minimum 9 pt labels; table view available for every chart (*Show as table*).
