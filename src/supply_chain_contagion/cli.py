"""Command-line entry point for the shared research workflow."""

from __future__ import annotations

import argparse
from pathlib import Path

from supply_chain_contagion.pipeline import prepare, validate
from supply_chain_contagion.validation import has_errors


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="supply-chain-contagion")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "prepare"):
        command = subparsers.add_parser(name)
        command.add_argument("--config", type=Path, default=Path("configs/baseline.toml"))
    explore = subparsers.add_parser(
        "explore", help="Generate exploratory tables and an offline report"
    )
    explore.add_argument("--config", type=Path, default=Path("configs/baseline.toml"))
    explore.add_argument("--output", type=Path, required=True, help="New output directory")
    explore.add_argument("--events", type=Path, help="Verified supply-news CSV")
    explore.add_argument("--exposures", type=Path, help="Sourced event-company exposure CSV")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.command == "explore":
        from supply_chain_contagion.exploratory_report import run_exploration

        print(run_exploration(args.config, args.output, args.events, args.exposures))
        return
    if args.command == "validate":
        issues = validate(args.config)
        if not issues:
            print("Validation passed with no issues.")
            return
        for issue in issues:
            print(f"{issue.severity.upper():7} {issue.code}: {issue.message}")
        if has_errors(issues):
            raise SystemExit(1)
        return

    paths = prepare(args.config)
    for label, path in paths.items():
        print(f"{label}: {path}")
