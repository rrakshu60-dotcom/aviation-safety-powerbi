// ---------- fnTypeByConvention ----------
// Assigns column types from naming conventions (see 00_README.md) — no per-table column lists.
(t as table) as table =>
let
    Names = Table.ColumnNames(t),
    IsInt = (n as text) as logical =>
        Text.EndsWith(n, "_key") or Text.EndsWith(n, "_no") or Text.StartsWith(n, "is_")
        or List.Contains({"year", "decade", "uninjured", "aircraft_involved", "injuries_not_reported"}, n)
        or Text.EndsWith(n, "_injuries") or Text.StartsWith(n, "number_of_") or Text.StartsWith(n, "days_"),
    IsDec  = (n as text) as logical => List.Contains({"latitude", "longitude"}, n) or Text.EndsWith(n, "_rate") or Text.EndsWith(n, "_pct"),
    IsDate = (n as text) as logical => n = "date" or Text.EndsWith(n, "_date"),
    Pairs  = List.Transform(Names, (n) =>
                {n, if IsInt(n) then Int64.Type else if IsDec(n) then type number else if IsDate(n) then type date else type text}),
    Typed  = Table.TransformColumnTypes(t, Pairs, "en-US")
in
    Typed

// ---------- fnLoadWarehouseTable ----------
(name as text) as table =>
let
    Folder   = ProjectFolder & Text.Replace(Settings[warehouse][export_dir], "/", "\") & "\",
    Source   = Csv.Document(File.Contents(Folder & name & ".csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Blanks   = Table.ReplaceValue(Promoted, "", null, Replacer.ReplaceValue, Table.ColumnNames(Promoted)),
    Typed    = fnTypeByConvention(Blanks)
in
    Typed

// ---------- fnPyToNetDateFormat ----------
// settings.json stores Python strftime formats (shared with the ETL); convert to .NET format strings.
(fmt as text) as text =>
    List.Accumulate({{"%Y", "yyyy"}, {"%m", "MM"}, {"%d", "dd"}, {"%H", "HH"}, {"%M", "mm"}, {"%S", "ss"}}, fmt,
        (s, p) => Text.Replace(s, p{0}, p{1}))

// ---------- fnParseDate ----------
// Tries each configured format in order; returns null for blanks and for values no format matches.
(value as nullable text, formats as list) as nullable date =>
let
    v = if value = null then null else Text.Trim(value),
    Attempts = List.Transform(formats, (f) => try Date.FromText(v, [Format = fnPyToNetDateFormat(f), Culture = "en-US"]) otherwise null),
    Result = if v = null or v = "" then null else List.First(List.RemoveNulls(Attempts), null)
in
    Result
