// ---------- DimDate ----------
let Source = fnLoadWarehouseTable("dim_date") in Source

// ---------- DimLocation ----------
let Source = fnLoadWarehouseTable("dim_location") in Source

// ---------- DimAircraft ----------
let Source = fnLoadWarehouseTable("dim_aircraft") in Source

// ---------- DimFlightContext ----------
let Source = fnLoadWarehouseTable("dim_flight_context") in Source

// ---------- FactEvent ----------
let Source = fnLoadWarehouseTable("fact_event") in Source

// ---------- FactAircraft ----------
let Source = fnLoadWarehouseTable("fact_aircraft") in Source

// ---------- DataQualityLog ----------  (shown on the "Data quality" report page)
let
    Source = fnLoadWarehouseTable("data_quality_log"),
    Typed  = Table.TransformColumnTypes(Source, {{"rows", Int64.Type}})
in
    Typed

// ---------- DataQualityChecks ----------  (shown on the "Data quality" report page)
let
    Source = fnLoadWarehouseTable("data_quality_checks"),
    Typed  = Table.TransformColumnTypes(Source, {{"failing_rows", Int64.Type}})
in
    Typed
