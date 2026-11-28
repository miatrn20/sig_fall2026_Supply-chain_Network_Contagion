from pathlib import Path

import pandas as pd

from supply_chain_contagion.data import SourceData
from supply_chain_contagion.settings import AnalysisSettings, DataSettings, ProjectSettings
from supply_chain_contagion.validation import has_errors, validate_source_data


def settings(tmp_path: Path) -> ProjectSettings:
    return ProjectSettings(
        root=tmp_path,
        data=DataSettings(
            tmp_path / "source.xlsx", "Weekly returns", "Financials", "Notes", tmp_path, tmp_path
        ),
        analysis=AnalysisSettings("SPY.P", "percent", 5.0, 4, 0.5),
        raw={},
    )


def valid_source() -> SourceData:
    weekly = pd.DataFrame(
        {
            "Week ending (Fri)": ["2026-01-02", "2026-01-09"],
            "FIRM": [1.0, -2.0],
            "SPY.P": [0.5, -1.0],
        }
    )
    financials = pd.DataFrame(
        {
            "Ticker": ["FIRM"],
            "Fiscal quarter ends": ["Dec 2025"],
            "Calendar quarter (aligned)": ["2025 Q4"],
            "Revenue ($mm)": [1_000.0],
            "Cost of revenue ($mm)": [700.0],
            "Gross margin": [0.3],
            "Inventory ($mm)": [100.0],
            "Total debt ($mm)": [50.0],
        }
    )
    return SourceData(weekly, financials, pd.DataFrame({"notes": ["source"]}))


def test_valid_source_has_no_errors(tmp_path: Path) -> None:
    issues = validate_source_data(valid_source(), settings(tmp_path))
    assert not has_errors(issues)


def test_duplicate_week_is_error(tmp_path: Path) -> None:
    source = valid_source()
    source.weekly_returns.loc[1, "Week ending (Fri)"] = source.weekly_returns.loc[
        0, "Week ending (Fri)"
    ]
    issues = validate_source_data(source, settings(tmp_path))
    assert "weekly.duplicate_dates" in {issue.code for issue in issues}
