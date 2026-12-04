# Insights

*Computed by `python -m analysis.report` from 1982–2022 data; groups with < 200 accidents are excluded.*

1. **84,183 accidents** and **48,570 fatalities** recorded; **20.8%** of accidents were fatal.
2. **Accidents per year fell 29%** from the 1990s (2,202/yr) to the 2010s (1,562/yr), but the **share that are fatal moved from 20.4% to 23.1%** — fewer accidents, but not less severe ones.
3. **Weather is the strongest severity signal:** accidents in *Instrument (IMC)* are fatal 60.5% of the time vs 16.1% in *Visual (VMC)* — **3.8× the rate**.
4. **Phase of flight:** *Maneuvering* accidents are the deadliest (39.0% fatal) while *Landing* accidents are common but rarely fatal (1.9%).
5. **Amateur-built** aircraft have a fatal-accident rate of 27.8% vs 20.0% for **Type-certificated** (1.39×).
6. By purpose, *Aerial Observation* flights have the highest fatal rate (28.1%).
7. **Modelling note:** summing injuries on the aircraft grain would report 50,185 fatalities instead of 48,570 (+1,615) because 936 events involve more than one aircraft.

**Caveat:** the NTSB data has no exposure measure (flight hours), so these are *severity* rates (share of accidents that are fatal), not accident *risk per hour flown*.

### Weather

| weather_condition   |   accidents |   fatal | fatal_rate   |   relative_risk |
|:--------------------|------------:|--------:|:-------------|----------------:|
| Instrument (IMC)    |        5705 |    3454 | 60.5%        |            2.91 |
| Unknown             |         965 |     567 | 58.8%        |            2.83 |
| Not reported        |        3124 |    1515 | 48.5%        |            2.33 |
| Visual (VMC)        |       74389 |   11966 | 16.1%        |            0.77 |

### Phase of flight

| phase_of_flight   |   accidents |   fatal | fatal_rate   |   relative_risk |
|:------------------|------------:|--------:|:-------------|----------------:|
| Maneuvering       |        8036 |    3134 | 39.0%        |            1.88 |
| Climb             |        1842 |     615 | 33.4%        |            1.61 |
| Cruise            |        9823 |    2724 | 27.7%        |            1.33 |
| Descent           |        1777 |     457 | 25.7%        |            1.24 |
| Approach          |        6229 |    1551 | 24.9%        |            1.2  |
| Go-around         |        1337 |     267 | 20.0%        |            0.96 |
| Takeoff           |       12109 |    1818 | 15.0%        |            0.72 |
| Standing          |         842 |     101 | 12.0%        |            0.58 |
| Taxi              |        1693 |      38 | 2.2%         |            0.11 |
| Landing           |       15010 |     286 | 1.9%         |            0.09 |

### Build type

| build_type        |   accidents |   fatal | fatal_rate   |   relative_risk |
|:------------------|------------:|--------:|:-------------|----------------:|
| Amateur-built     |        8413 |    2342 | 27.8%        |            1.34 |
| Type-certificated |       75791 |   15151 | 20.0%        |            0.96 |

### Purpose of flight

| purpose_of_flight   |   accidents |   fatal | fatal_rate   |   relative_risk |
|:--------------------|------------:|--------:|:-------------|----------------:|
| Aerial Observation  |         790 |     222 | 28.1%        |            1.35 |
| Executive/corporate |         502 |     141 | 28.1%        |            1.35 |
| Business            |        3886 |    1057 | 27.2%        |            1.31 |
| Positioning         |        1552 |     387 | 24.9%        |            1.2  |
| Public Aircraft     |         690 |     172 | 24.9%        |            1.2  |
| Ferry               |         786 |     168 | 21.4%        |            1.03 |
| Flight Test         |         393 |      83 | 21.1%        |            1.02 |
| Personal            |       48907 |   10301 | 21.1%        |            1.01 |
| Other Work Use      |        1229 |     257 | 20.9%        |            1.01 |
| Aerial Application  |        4682 |     502 | 10.7%        |            0.52 |
| Instructional       |       10419 |    1002 | 9.6%         |            0.46 |

