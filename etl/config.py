"""Loads the project configuration. Nothing dataset-specific lives in code: paths, column names,
date formats, value standardisation and thresholds all come from config/."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = ROOT / "config"


@dataclass
class Config:
    settings: dict
    column_map: pd.DataFrame
    value_maps: pd.DataFrame
    root: Path

    @property
    def raw_path(self) -> Path:
        s = self.settings["source"]
        return self.root / s["raw_dir"] / s["raw_file"]

    @property
    def db_path(self) -> Path:
        return self.root / self.settings["warehouse"]["db_file"]

    @property
    def export_dir(self) -> Path:
        return self.root / self.settings["warehouse"]["export_dir"]

    def logical(self, dtype: str | None = None, required: bool | None = None) -> list[str]:
        m = self.column_map
        if dtype:
            m = m[m.dtype == dtype]
        if required is not None:
            m = m[m.required == required]
        return m.logical_name.tolist()


def load(config_dir: Path | None = None, root: Path | None = None) -> Config:
    d = Path(config_dir or CONFIG_DIR)
    settings = json.loads((d / "settings.json").read_text())
    cmap = pd.read_csv(d / "column_map.csv", dtype=str, keep_default_na=False)
    cmap["required"] = cmap["required"].str.lower().eq("true")
    vmap = pd.read_csv(d / "value_maps.csv", dtype=str, keep_default_na=False)
    return Config(settings, cmap, vmap, Path(root or d.parent))
