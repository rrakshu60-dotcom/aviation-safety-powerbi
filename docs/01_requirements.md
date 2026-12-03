# Reporting requirements

Stakeholder questions gathered before building, each traced to a page, visual and measure.

| Stakeholder | Question |
|---|---|
| Head of Flight Safety | Is aviation getting safer — fewer accidents *and* less severe ones? |
| Safety analysts | Which conditions (weather, phase of flight, operation type) make an accident more likely to be fatal? |
| Engineering / airworthiness | Which manufacturers, engine types and build types appear most, and how severe are their accidents? |
| Data governance | How complete and reliable is the source data? |

| ID | Requirement | Page | Visual | Measure(s) |
|---|---|---|---|---|
| R1 | Headline counts and severity for any period / filter | Overview | KPI cards | `Accidents`, `Fatal Accidents`, `Fatal Accident Rate %`, `Fatalities`, `Aircraft Destroyed %` |
| R2 | Long-term trend of volume vs severity | Overview | Two aligned line charts (not dual-axis) | `Accidents`, `Fatal Accident Rate % 5Y Rolling` |
| R3 | Compare against a target that management can change | Overview | Card + status text | `Target – Fatal Accident Rate` (from `config/targets.csv`), `Fatal Rate Status` |
| R4 | Severity by weather / phase / purpose / operation | Risk Factors | Sorted bars + `Relative Fatal Risk` | `Fatal Accident Rate %`, `Relative Fatal Risk`, `Relative Fatal Risk Colour` |
| R5 | Manufacturer comparison without small-sample noise | Aircraft | Top-N bar + table | `Make Rank (Accidents)`, `Make Rank (Fatal Rate)`, What-If `Min Accidents`, `Top N` |
| R6 | Where accidents happen | Geography | Map (lat/long) + state/country bars | `Accidents`, `Fatalities` |
| R7 | Show data coverage and cleaning | Data Quality | DQ log table, naive-vs-correct card | `Injury Data Not Reported %`, `Fatalities (naive, double-counted)` |
| R8 | Window, titles and headlines update with the data | All | Dynamic titles | `Title – Window`, `Title – Selection`, `Headline – Weather` |

**KPI dictionary**

| KPI | Definition | Grain |
|---|---|---|
| Accidents | Events with investigation type *Accident* | event |
| Fatal accident rate | Fatal accidents ÷ accidents | event |
| Fatalities | Σ event-level fatal injuries (each event once) | event |
| Aircraft destroyed % | Aircraft with damage *Destroyed* ÷ aircraft involved | aircraft |
| Relative fatal risk | Fatal rate of slice ÷ fatal rate of everything selected | event |

**Limitation agreed with stakeholders:** no flight-hours exposure exists in the source, so the report shows severity, not risk per hour flown.
