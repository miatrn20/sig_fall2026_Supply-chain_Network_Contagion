"""Project configuration and path resolution."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class DataSettings:
    workbook: Path
    weekly_sheet: str
    financials_sheet: str
    notes_sheet: str
    interim_dir: Path
    processed_dir: Path


@dataclass(frozen=True)
class AnalysisSettings:
    market_ticker: str
    return_unit: str
    event_threshold_pct: float
    max_lag_weeks: int
    contagion_threshold: float


@dataclass(frozen=True)
class ProjectSettings:
    root: Path
    data: DataSettings
    analysis: AnalysisSettings
    raw: dict[str, Any]


def load_settings(config_path: str | Path) -> ProjectSettings:
    """Load TOML settings and resolve repository-relative paths."""
    config_path = Path(config_path).resolve()
    root = config_path.parent.parent
    with config_path.open("rb") as handle:
        raw = tomllib.load(handle)

    data = raw["data"]
    analysis = raw["analysis"]
    return ProjectSettings(
        root=root,
        data=DataSettings(
            workbook=root / data["workbook"],
            weekly_sheet=data["weekly_sheet"],
            financials_sheet=data["financials_sheet"],
            notes_sheet=data["notes_sheet"],
            interim_dir=root / data["interim_dir"],
            processed_dir=root / data["processed_dir"],
        ),
        analysis=AnalysisSettings(
            market_ticker=analysis["market_ticker"],
            return_unit=analysis["return_unit"],
            event_threshold_pct=float(analysis["event_threshold_pct"]),
            max_lag_weeks=int(analysis["max_lag_weeks"]),
            contagion_threshold=float(analysis["contagion_threshold"]),
        ),
        raw=raw,
    )
