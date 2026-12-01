# Decision log

Record decisions that materially affect the research design or data contract. Append entries; do not silently rewrite prior decisions.

## Template

### YYYY-MM-DD — Short decision title

- **Status:** Proposed / Accepted / Superseded
- **Owners:** Names or roles
- **Decision:** What was chosen
- **Reason:** Why this option best answers the research question
- **Alternatives considered:** Other credible choices
- **Consequences:** Expected benefits, limitations, and work created
- **Evidence:** Issue, pull request, source, or analysis link

## 2026-11-28 — Establish repository baseline

- **Status:** Accepted
- **Owners:** Project team
- **Decision:** Preserve the provided workbook as immutable raw data; use a Python package for reusable transformations and models; require sourced directed edges before network inference.
- **Reason:** This separates provenance, exploration, and reviewed analysis while the network dataset is still missing.
- **Alternatives considered:** Notebook-only workflow; inferred edges from returns.
- **Consequences:** Initial setup is slightly heavier, but analyses become testable and less likely to mix exploration with production logic.
- **Evidence:** Initial repository structure.

## 2026-11-30 - Exploratory modeling choices for methods review

- **Status:** Proposed
- **Owners:** Laksh modeling workstream, pending team confirmation
- **Decision:** Compare analyst-proposed equal-weight HBM, accelerator, server and cloud
  baskets alongside individual firms. Use SPY-controlled OLS with four-lag HAC errors,
  trailing 13/26/52-week correlations, one-to-four-week single and joint lag models,
  reverse directions, future-return placebos and expanding one-week forecasts.
- **Reason:** Separate same-week association, delayed association and out-of-sample
  prediction before sourced supply events and network edges are available.
- **Alternatives considered:** Raw returns and unit-beta SPY subtraction, individual firms
  instead of baskets, shorter/longer windows, single versus joint lags, historical-mean
  and own-return-plus-lagged-SPY forecast baselines.
- **Consequences:** These are exploratory comparisons rather than accepted final design
  changes. Exclude the uncertain final week in the primary run and include it in a
  sensitivity. Keep original data and baseline configuration unchanged. Correct test
  families with Benjamini-Hochberg and expose all results, including reverse signals.
  Financial moderators and physical-output claims await verified inputs. Final sample,
  classifications, shock definitions and inference still require two methods reviewers.
- **Evidence:** `explore` command, manifest, exported strategy tables and timing tests.
  Tracking: [analysis issue #1](https://github.com/miatrn20/sig_fall2026_Supply-chain_Network_Contagion/issues/1).
