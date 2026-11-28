"""Read the source workbook without mutating it."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from supply_chain_contagion.settings import ProjectSettings


@dataclass(frozen=True)
class SourceData:
    weekly_returns: pd.DataFrame
    financials: pd.DataFrame
    notes: pd.DataFrame


def load_source_data(settings: ProjectSettings) -> SourceData:
    """Load the three source sheets named in the project configuration."""
    if not settings.data.workbook.exists():
        raise FileNotFoundError(f"Source workbook not found: {settings.data.workbook}")

    sheets = pd.read_excel(
        settings.data.workbook,
        sheet_name=[
            settings.data.weekly_sheet,
            settings.data.financials_sheet,
            settings.data.notes_sheet,
        ],
        engine="openpyxl",
    )
    return SourceData(
        weekly_returns=sheets[settings.data.weekly_sheet],
        financials=sheets[settings.data.financials_sheet],
        notes=sheets[settings.data.notes_sheet],
    )
