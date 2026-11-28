"""Orchestration for validation and deterministic preparation."""

from __future__ import annotations

import json
from pathlib import Path

from supply_chain_contagion.data import load_source_data
from supply_chain_contagion.prepare import add_financial_features, weekly_returns_to_long
from supply_chain_contagion.settings import load_settings
from supply_chain_contagion.validation import ValidationIssue, has_errors, validate_source_data


def validate(config_path: str | Path) -> list[ValidationIssue]:
    settings = load_settings(config_path)
    source = load_source_data(settings)
    return validate_source_data(source, settings)


def prepare(config_path: str | Path) -> dict[str, Path]:
    settings = load_settings(config_path)
    source = load_source_data(settings)
    issues = validate_source_data(source, settings)
    if has_errors(issues):
        messages = "; ".join(issue.message for issue in issues if issue.severity == "error")
        raise ValueError(f"Source validation failed: {messages}")

    settings.data.interim_dir.mkdir(parents=True, exist_ok=True)
    weekly_path = settings.data.interim_dir / "weekly_returns_long.csv"
    financials_path = settings.data.interim_dir / "financials_features.csv"
    report_path = settings.data.interim_dir / "validation_report.json"

    weekly_returns_to_long(source.weekly_returns, settings.analysis.market_ticker).to_csv(
        weekly_path, index=False
    )
    add_financial_features(source.financials).to_csv(financials_path, index=False)
    report_path.write_text(
        json.dumps([issue.to_dict() for issue in issues], indent=2) + "\n", encoding="utf-8"
    )
    return {"weekly": weekly_path, "financials": financials_path, "validation": report_path}
