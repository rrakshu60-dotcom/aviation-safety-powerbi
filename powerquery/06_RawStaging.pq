// RawStaging — the Python conform step re-implemented in M, driven entirely by the config tables.
// Use it to show Power Query skills or to run the model without Python (then build facts from it).
let
    Src       = Settings[source],
    RawPath   = ProjectFolder & Text.Replace(Src[raw_dir], "/", "\") & "\" & Src[raw_file],
    Encoding  = if Text.Lower(Src[encoding]) = "latin-1" then 1252 else 65001,
    Source    = Csv.Document(File.Contents(RawPath), [Delimiter = Src[delimiter], Encoding = Encoding, QuoteStyle = QuoteStyle.Csv]),
    Promoted  = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),

    // 1. rename source -> logical columns using ColumnMap (fails loudly if a required column is missing)
    Present   = Table.SelectRows(ColumnMap, each List.Contains(Table.ColumnNames(Promoted), [source_column])),
    MissingRequired = Table.SelectRows(ColumnMap, each [required] = "true" and not List.Contains(Table.ColumnNames(Promoted), [source_column])),
    Guard     = if Table.RowCount(MissingRequired) > 0
                then error Error.Record("Schema", "Required columns missing", Text.Combine(MissingRequired[source_column], ", "))
                else Promoted,
    Selected  = Table.SelectColumns(Guard, Present[source_column]),
    Renamed   = Table.RenameColumns(Selected, List.Zip({Present[source_column], Present[logical_name]})),

    // 2. trim + strip control characters on text columns
    TextCols  = List.Intersect({Table.SelectRows(Present, each [dtype] = "text")[logical_name], Table.ColumnNames(Renamed)}),
    Cleaned   = Table.TransformColumns(Renamed, List.Transform(TextCols, (c) => {c, each if _ = null then null else Text.Trim(Text.Clean(_)), type nullable text})),

    // 3. casing rules from settings.json (title / upper / lower)
    CaseRules = Record.ToTable(Settings[text_case]),
    Cased     = List.Accumulate(Table.ToRecords(CaseRules), Cleaned, (t, r) =>
                    if List.Contains(Table.ColumnNames(t), r[Name]) then
                        Table.TransformColumns(t, {{r[Name], (v) => if v = null then null
                            else if r[Value] = "title" then Text.Proper(v) else if r[Value] = "upper" then Text.Upper(v) else Text.Lower(v), type nullable text}})
                    else t),

    // 4. code/synonym -> standard label (whole-cell match), one pass per mapping row
    Mapped    = List.Accumulate(Table.ToRecords(ValueMaps), Cased, (t, r) =>
                    if List.Contains(Table.ColumnNames(t), r[logical_name])
                    then Table.ReplaceValue(t, r[source_value], r[standard_value], Replacer.ReplaceValue, {r[logical_name]})
                    else t),

    // 5. blanks -> null, numbers typed
    Blanks    = Table.ReplaceValue(Mapped, "", null, Replacer.ReplaceValue, Table.ColumnNames(Mapped)),
    NumCols   = List.Intersect({Table.SelectRows(Present, each [dtype] = "number")[logical_name], Table.ColumnNames(Blanks)}),
    Numbers   = Table.TransformColumnTypes(Blanks, List.Transform(NumCols, each {_, type number}), "en-US"),

    // 6. dates with the configured format list per column
    DateCols  = List.Intersect({Table.SelectRows(Present, each [dtype] = "date")[logical_name], Table.ColumnNames(Numbers)}),
    Dates     = List.Accumulate(DateCols, Numbers, (t, c) =>
                    Table.TransformColumns(t, {{c, (v) => fnParseDate(v, Record.FieldOrDefault(Settings[date_formats], c, {"%Y-%m-%d"})), type nullable date}})),

    // 7. optional analysis window from settings
    StartYear = Settings[analysis_start_year],
    Windowed  = if StartYear = null then Dates else Table.SelectRows(Dates, each [event_date] <> null and Date.Year([event_date]) >= StartYear)
in
    Windowed
