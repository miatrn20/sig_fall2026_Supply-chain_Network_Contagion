# Data dictionary

## Source workbook

`data/raw/SIG_HBM_data_clean.xlsx` is the immutable baseline source. It was pulled from Refinitiv in November 2026 and reshaped before entering this repository. The workbook notes say values were otherwise unchanged.

## Weekly returns

Grain: one week per row, one security per return column.

| Field | Meaning | Unit |
| --- | --- | --- |
| `Week ending (Fri)` | Week-ending alignment date | Excel date / calendar date |
| Firm ticker columns | One-week total return in local currency | Percentage points |
| `SPY.P` | Market benchmark return | Percentage points |

The raw table is wide. The preparation pipeline creates a long table with:

| Field | Meaning |
| --- | --- |
| `week_ending` | Parsed weekly date |
| `ticker` | Source ticker |
| `return_pct` | Source simple return in percentage points |
| `return_log` | `ln(1 + return_pct / 100)` |
| `market_return_pct` | Same-week SPY return |
| `market_adjusted_return_pct` | Firm return minus SPY return |

Known cautions:

- Holiday weeks may use an earlier trading day but are aligned to the same Friday-ending week.
- The week ending November 27, 2026 may be incomplete.
- Market adjustment is a descriptive baseline, not a fitted market model.

## Financials

Grain: one firm and aligned calendar quarter per row.

| Field | Meaning | Current treatment |
| --- | --- | --- |
| `Ticker` | Source ticker | Identifier |
| `Fiscal quarter ends` | Inferred fiscal period end | Preserve as source text |
| `Calendar quarter (aligned)` | Calendar quarter holding most of the fiscal quarter | Join key with ticker |
| `Revenue ($mm)` | Quarterly revenue | Preserve source magnitude |
| `Cost of revenue ($mm)` | Quarterly cost of revenue | Preserve source magnitude |
| `Gross margin` | `(revenue - cost) / revenue` | Proportion |
| `Inventory ($mm)` | Quarter-end inventory | Preserve source magnitude |
| `Total debt ($mm)` | Quarter-end total debt | Preserve source magnitude |

The `$mm` labels conflict with magnitudes that look like unscaled currency units. This must be checked against Refinitiv metadata before interpreting levels or producing currency-denominated charts. Ratio features are still scale invariant when numerator and denominator use the same unit.

## Network edge contract

The repository does not yet include an edge dataset. Any added edge file must have at least:

| Field | Meaning |
| --- | --- |
| `source` | Supplier ticker or canonical firm ID |
| `target` | Customer ticker or canonical firm ID |
| `weight` | Normalized exposure from 0 to 1 |

Recommended additional fields are `valid_from`, `valid_to`, `source_type`, `source_reference`, `evidence_date`, `weight_method`, and `notes`. Do not infer missing edges from price comovement and then use the same returns to test contagion without explicitly addressing circularity.
