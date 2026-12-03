// ---------- ColumnMap ----------
let
    Source   = Csv.Document(File.Contents(ProjectFolder & "config\column_map.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true])
in
    Promoted

// ---------- ValueMaps ----------
let
    Source   = Csv.Document(File.Contents(ProjectFolder & "config\value_maps.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true])
in
    Promoted

// ---------- Targets ----------  (loaded; feeds target measures — targets are data, not DAX literals)
let
    Source   = Csv.Document(File.Contents(ProjectFolder & "config\targets.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed    = Table.TransformColumnTypes(Promoted, {{"target", type number}}, "en-US")
in
    Typed

// ---------- SecurityUserCountry ----------  (optional row-level security demo: role "Country Scoped")
let
    Source   = Csv.Document(File.Contents(ProjectFolder & "config\security_user_country.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true])
in
    Promoted
