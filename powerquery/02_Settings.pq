// Settings: the same settings.json the Python ETL reads — single source of truth for paths & rules.
let
    Source = Json.Document(File.Contents(ProjectFolder & "config\settings.json"))
in
    Source
