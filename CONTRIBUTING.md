# Contributing

## Before starting

- Confirm the task is represented by an issue with an owner and acceptance criteria.
- Check `docs/DECISIONS.md` for choices that constrain the work.
- For a new variable or source, document provenance, units, frequency, transformations, and licensing or redistribution limits.

## Branches and commits

Use one of these prefixes:

- `feature/` for reusable capabilities;
- `analysis/` for a research question or empirical extension;
- `data/` for a sourced data addition;
- `fix/` for corrections;
- `docs/` for documentation-only changes.

Keep commits small and use an imperative subject, for example `Add market-adjusted return feature`.

## Where work belongs

- `data/raw/`: source files exactly as received. Never edit them in place.
- `data/interim/`: deterministic reshaping, normalization, and joins.
- `data/processed/`: final model inputs produced by code.
- `src/`: reusable and reviewed transformations or models.
- `notebooks/`: exploration and presentation. Move stable logic into `src/`.
- `outputs/`: generated figures and tables. Do not treat these as primary data.

Notebook names use `NN_<owner-or-topic>_<description>.ipynb`, such as `01_returns_event_screen.ipynb`. Restart and run all cells before review, clear irrelevant outputs, and avoid hidden state.

## Local checks

```bash
make check
```

This runs linting, static type checks, and tests. Run `make format` before it when needed, and run `make prepare` as well when changing a data transformation.

## Pull requests

Describe the research question, data changes, method, validation performed, and known limitations. Link the issue and include a small result or screenshot only when it helps reviewers verify the change.

One approval is required for normal changes. Require a second methods reviewer when a pull request changes any of the following:

- sample inclusion or exclusion;
- event or shock definitions;
- network direction, weights, or edge sources;
- outcome construction or benchmark adjustment;
- statistical specification or inference;
- units, currency conversion, or temporal alignment.

Do not merge with failing checks or unresolved review comments.
