"""Explicit data contracts for the source workbook."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Literal

import pandas as pd

from supply_chain_contagion.data import SourceData
from supply_chain_contagion.settings import ProjectSettings

Severity = Literal["error", "warning"]

WEEK_COLUMN = "Week ending (Fri)"
FINANCIAL_COLUMNS = {
    "Ticker",
    "Fiscal quarter ends",
    "Calendar quarter (aligned)",
    "Revenue ($mm)",
    "Cost of revenue ($mm)",
    "Gross margin",
    "Inventory ($mm)",
    "Total debt ($mm)",
}


@dataclass(frozen=True)
class ValidationIssue:
    severity: Severity
    code: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


def validate_source_data(source: SourceData, settings: ProjectSettings) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    issues.extend(_validate_weekly(source.weekly_returns, settings))
    issues.extend(_validate_financials(source.financials))
    if source.notes.empty:
        issues.append(ValidationIssue("warning", "notes.empty", "The Notes sheet is empty."))
    return issues


def _validate_weekly(frame: pd.DataFrame, settings: ProjectSettings) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    required = {WEEK_COLUMN, settings.analysis.market_ticker}
    missing = sorted(required - set(frame.columns))
    if missing:
        return [
            ValidationIssue(
                "error", "weekly.missing_columns", f"Missing weekly columns: {', '.join(missing)}"
            )
        ]

    dates = pd.to_datetime(frame[WEEK_COLUMN], errors="coerce")
    if dates.isna().any():
        issues.append(
            ValidationIssue(
                "error", "weekly.invalid_dates", "Weekly dates contain blanks or invalid values."
            )
        )
    if dates.duplicated().any():
        issues.append(
            ValidationIssue("error", "weekly.duplicate_dates", "Weekly dates are not unique.")
        )
    if not dates.is_monotonic_increasing:
        issues.append(
            ValidationIssue(
                "warning", "weekly.unsorted", "Weekly dates are not sorted oldest to newest."
            )
        )

    return_columns = [column for column in frame.columns if column != WEEK_COLUMN]
    numeric = frame[return_columns].apply(pd.to_numeric, errors="coerce")
    invalid = frame[return_columns].notna() & numeric.isna()
    if invalid.any().any():
        issues.append(
            ValidationIssue(
                "error", "weekly.non_numeric", "Weekly return cells contain non-numeric values."
            )
        )
    if numeric.lt(-100).any().any():
        issues.append(
            ValidationIssue(
                "error", "weekly.below_minus_100", "A simple percentage return is below -100%."
            )
        )
    if frame[settings.analysis.market_ticker].isna().any():
        issues.append(
            ValidationIssue(
                "warning", "weekly.market_missing", "The market benchmark has missing weeks."
            )
        )
    return issues


def _validate_financials(frame: pd.DataFrame) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    missing = sorted(FINANCIAL_COLUMNS - set(frame.columns))
    if missing:
        return [
            ValidationIssue(
                "error",
                "financials.missing_columns",
                f"Missing financial columns: {', '.join(missing)}",
            )
        ]

    key = ["Ticker", "Calendar quarter (aligned)"]
    if frame.duplicated(key).any():
        issues.append(
            ValidationIssue(
                "error", "financials.duplicate_key", "Ticker-quarter keys are not unique."
            )
        )

    numeric_columns = [
        "Revenue ($mm)",
        "Cost of revenue ($mm)",
        "Gross margin",
        "Inventory ($mm)",
        "Total debt ($mm)",
    ]
    numeric = frame[numeric_columns].apply(pd.to_numeric, errors="coerce")
    invalid = frame[numeric_columns].notna() & numeric.isna()
    if invalid.any().any():
        issues.append(
            ValidationIssue(
                "error", "financials.non_numeric", "Financial measures contain non-numeric values."
            )
        )
    if numeric["Revenue ($mm)"].le(0).any():
        issues.append(
            ValidationIssue("error", "financials.nonpositive_revenue", "Revenue must be positive.")
        )
    if numeric["Gross margin"].lt(-1).any() or numeric["Gross margin"].gt(1).any():
        issues.append(
            ValidationIssue(
                "warning", "financials.margin_range", "Gross margin falls outside [-1, 1]."
            )
        )
    if numeric["Revenue ($mm)"].median() > 100_000_000:
        issues.append(
            ValidationIssue(
                "warning",
                "financials.unit_ambiguity",
                "Financial headers say $mm, but magnitudes appear to be unscaled "
                "currency units. Values were preserved.",
            )
        )
    return issues


def has_errors(issues: list[ValidationIssue]) -> bool:
    return any(issue.severity == "error" for issue in issues)
