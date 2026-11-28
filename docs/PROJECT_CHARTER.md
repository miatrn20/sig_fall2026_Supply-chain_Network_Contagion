# Project charter

## Objective

Estimate and explain how firm-level shocks propagate through the AI hardware and memory supply chain, and determine which network positions and financial conditions amplify or absorb those shocks.

## Initial research questions

1. Do large firm-specific weekly returns predict abnormal returns for connected firms over the next one to four weeks?
2. Does propagation differ upstream versus downstream?
3. Are firms with high inventory intensity, leverage, or cost exposure more sensitive to upstream shocks?
4. Which nodes contribute most to simulated and empirically estimated system-wide impact?

These are working questions, not confirmed hypotheses. Each analysis issue should identify the precise estimand, sample, timing, and falsification check.

## Scope

In scope:

- public firms in the current HBM and AI hardware universe;
- weekly return-based shock and response measures;
- quarterly operating and balance-sheet moderators;
- directed supplier-customer relationships with documented sources;
- descriptive network analysis, event studies, panel models, and transparent simulation benchmarks.

Out of scope for the first baseline:

- intraday price discovery;
- proprietary transaction-level supply-chain flows;
- causal claims without an explicit identification strategy;
- unsourced or language-model-inferred edges;
- portfolio recommendations.

## Workstreams and ownership

Assign one directly responsible owner to each row in the first team meeting.

| Workstream | Primary responsibility | Reviewer |
| --- | --- | --- |
| Data provenance | Source registry, units, update cadence, redistribution constraints | Methods lead |
| Network construction | Edge direction, source quality, weights, temporal validity | Data lead |
| Return analysis | Shock definitions, benchmark adjustment, event windows | Methods lead |
| Financial moderators | Fiscal alignment, scaling, lag policy | Data lead |
| Modeling | Specifications, inference, robustness, simulations | Methods reviewer |
| Communication | Figures, tables, narrative, reproducibility checklist | Project lead |

## Milestones

### Phase 1: data contract

- Resolve financial unit ambiguity.
- Confirm the final weekly observation is complete.
- Freeze the initial firm universe and ticker crosswalk.
- Add a source registry for every future dataset.

### Phase 2: network baseline

- Define edge direction as supplier to customer.
- Add dated, sourced edges and a transparent weighting rule.
- Report network coverage and isolated firms.

### Phase 3: empirical baseline

- Define shocks before looking at outcomes.
- Produce market-adjusted descriptive event plots.
- Estimate prespecified lag models with appropriate standard errors.
- Run placebo timing and alternative-threshold checks.

### Phase 4: synthesis

- Compare empirical propagation with the simple cascade benchmark.
- Document what is robust, uncertain, and unsupported.
- Reproduce all final exhibits from a clean checkout.

## Decision rule

Changes to the sample, units, network construction, shock definition, or main specification require a dated entry in `DECISIONS.md` and two reviewers. Routine implementation choices need one reviewer.
