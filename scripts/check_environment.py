"""Check prerequisites without importing the project package."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

MINIMUM = (3, 11)
PACKAGES = ["pandas", "numpy", "openpyxl", "networkx", "scipy", "statsmodels"]
ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = ROOT / "data/raw/SIG_HBM_data_clean.xlsx"


def main() -> int:
    ok = True
    print(f"Python: {sys.version.split()[0]}")
    if sys.version_info < MINIMUM:
        print("ERROR: Python 3.11 or newer is required.")
        ok = False

    print(f"Source workbook: {'found' if WORKBOOK.exists() else 'missing'}")
    ok = ok and WORKBOOK.exists()
    for package in PACKAGES:
        installed = importlib.util.find_spec(package) is not None
        print(f"{package}: {'installed' if installed else 'missing'}")
        ok = ok and installed

    if not ok:
        print("Run `make setup` to create the project environment and install dependencies.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
