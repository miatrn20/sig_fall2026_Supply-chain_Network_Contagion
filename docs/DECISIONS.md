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
