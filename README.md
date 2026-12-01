# Supply-chain Network Contagion

This repository is the shared research workspace for studying how shocks propagate across the AI hardware and memory supply chain. The baseline combines weekly public-market returns with quarterly operating and balance-sheet measures, then leaves a clean interface for adding a sourced supplier-customer network.

## Current baseline

The source workbook contains:

- weekly percentage returns for 16 firms and SPY from the week ending January 6, 2023 through November 27, 2026;
- quarterly revenue, cost of revenue, gross margin, inventory, and debt for seven firms from 2021 Q4 through 2026 Q3; and
- notes describing provenance, calendar alignment, and known limitations.

The repository provides a reproducible path from that workbook to validated, analysis-ready tables. The network and contagion modules are deliberately small scaffolds: the team should add supply-chain edges only when a defensible source and direction are documented.

## Repository map

```text
configs/                     Versioned analysis settings
data/
  raw/                       Immutable source files
  interim/                   Reproducible cleaned/reshaped files
  processed/                 Model-ready datasets
docs/                        Charter, data dictionary, and analysis plan
notebooks/                   Exploration and communication notebooks
outputs/                     Generated figures and tables
scripts/                     Lightweight environment checks
src/supply_chain_contagion/  Reusable Python package
tests/                       Unit tests for data contracts and models
```

## Quick start

Python 3.11 or newer and `uv` are required for the locked development environment.

```bash
make setup
make check-env
make validate
make prepare
make test
```

The setup command creates `.venv` from `uv.lock` and installs the project with development tools. Activate it manually with `source .venv/bin/activate` when working interactively. If `uv` is unavailable, the fallback is `python -m venv .venv` followed by `.venv/bin/pip install -e ".[dev]"`.

The main commands are also available directly:

```bash
python -m supply_chain_contagion validate --config configs/baseline.toml
python -m supply_chain_contagion prepare --config configs/baseline.toml
```

### Exploratory return analysis

```bash
uv run python -m supply_chain_contagion explore --output /absolute/path/to/new-results
```

This writes an offline HTML report, CSV tables, PNG figures, and a provenance manifest.
The output directory must be new. Group memberships and specifications are proposed
exploratory choices awaiting team methods review. The primary run excludes the uncertain
final week and also reports an all-week sensitivity. It compares raw and market-controlled
relationships, rolling windows, single and joint lags, reverse directions, and expanding
forecasts. These results do not identify supply shocks.

For a sourced event study, also pass `--events events.csv --exposures exposures.csv`.
The required columns and windows are documented in `events.event_study`. The event CSV
must explicitly assign Friday event weeks and explain announcement/session timing.
No synthetic event inputs are used in real-data reports.

`prepare` writes two reproducible files to `data/interim/`:

- `weekly_returns_long.csv`: one firm-week observation per row, including simple and log returns;
- `financials_features.csv`: source financials plus transparent inventory, debt, and cost ratios.

## Team workflow

1. Open or claim an issue before beginning material work.
2. Branch from `main` using `feature/<short-name>`, `analysis/<short-name>`, or `fix/<short-name>`.
3. Keep raw data unchanged. Put reusable logic in `src/`, tests in `tests/`, and exploration in `notebooks/`.
4. Run `make check` before opening a pull request.
5. Require one reviewer for code and two reviewers for changes to the research design, variable definitions, or sample construction.
6. Record consequential methodology decisions in `docs/DECISIONS.md`.

See [CONTRIBUTING.md](CONTRIBUTING.md) for the full collaboration contract and [docs/PROJECT_CHARTER.md](docs/PROJECT_CHARTER.md) for scope and ownership.

## Important data cautions

- Weekly returns are percentages. A value of `13.6` means 13.6%, not 0.136.
- The final week may be incomplete if it was pulled before the Friday close.
- Fiscal quarter-end months were inferred and mapped to aligned calendar quarters.
- Several financial headers say `$mm`, while the stored magnitudes appear to be raw currency units. The baseline preserves source values and flags the ambiguity; do not rescale until the team verifies it.
- The workbook does not contain supply-chain edges or a memory price index.

## Definition of done for analysis changes

An analysis change is complete when its assumptions are documented, inputs are traceable, code is reproducible from raw data, tests cover the main transformation, generated results are excluded from ad hoc manual edits, and the pull request states limitations and reviewer checks.
