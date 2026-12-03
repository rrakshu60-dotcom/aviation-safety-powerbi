# Data model

```mermaid
erDiagram
    DimDate ||--o{ FactEvent : date_key
    DimLocation ||--o{ FactEvent : location_key
    FactEvent ||--o{ FactAircraft : event_key
    DimAircraft ||--o{ FactAircraft : aircraft_key
    DimFlightContext ||--o{ FactAircraft : context_key
```

| Table | Grain | Built in |
|---|---|---|
| FactEvent | one occurrence (`event_id`) — injuries, date, location, aircraft count | `sql/01_star_schema.sql` |
| FactAircraft | one aircraft in an occurrence (`accident_number`) — damage, severity text | same |
| DimDate | day; range derived from MIN/MAX event date | recursive CTE |
| DimLocation | country × state × location | |
| DimAircraft | make × model × category × engine type × engines × build type | |
| DimFlightContext | phase × purpose × weather × FAR part × schedule (+ derived operation class) | junk dimension |

## Why two facts?
The source has one row per aircraft, but injury totals are recorded **per event** and repeated on each aircraft row of a
multi-aircraft collision. Summing injuries on rows over-counts fatalities by 3.3% (see the Data Quality page and
`docs/kpi_reconciliation.md`). FactEvent stores injuries once; FactAircraft holds per-aircraft attributes.

## Relationship direction
All relationships are single-direction. Event-level measures enable `CROSSFILTER(..., BOTH)` *inside the measure* so
aircraft attributes (make, phase, weather) can filter events, without making the model ambiguous for every visual.

## Design rules
- Integer surrogate keys; text natural keys kept only for drill-through.
- `Not reported` members instead of blanks, so missing data is visible and countable.
- Auto date/time off; DimDate marked as date table on `date`.
- Columns typed by naming convention in Power Query (`fnTypeByConvention`) → new warehouse columns need no query edits.
- No calculated columns: everything derived upstream in SQL.
