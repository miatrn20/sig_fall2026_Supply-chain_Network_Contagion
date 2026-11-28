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
    return parser


def main() -> None:
    args = build_parser().parse_args()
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
