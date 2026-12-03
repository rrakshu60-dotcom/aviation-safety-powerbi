# KPI reconciliation

Expected values computed independently in pandas (`analysis/kpis.py`). After building the report, place each DAX
measure in a table visual and tick it off — any mismatch means a DAX or relationship bug.

| Measure | Expected |
|---|---:|
| Events | 87,944 |
| Accidents | 84,183 |
| Fatal Accidents | 17,502 |
| Fatal Accident Rate % | 20.8% |
| Fatalities | 48,570 |
| Fatalities (naive, double-counted) | 50,185 |
| Aircraft Involved | 88,882 |
| Aircraft Destroyed % | 20.9% |
| Multi-Aircraft Events | 936 |

### Last five years (Accidents, Fatal Accidents, Fatalities, Fatal Accident Rate %)

|   year |   accidents |   fatal |   fatalities | fatal_rate   |
|-------:|------------:|--------:|-------------:|:-------------|
|   2018 |        1562 |     356 |         1044 | 22.8%        |
|   2019 |        1503 |     375 |          960 | 25.0%        |
|   2020 |        1307 |     292 |          770 | 22.3%        |
|   2021 |        1446 |     290 |          589 | 20.1%        |
|   2022 |        1460 |     296 |          651 | 20.3%        |
