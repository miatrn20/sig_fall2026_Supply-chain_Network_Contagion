"""Transparent transformations from source sheets to analysis-ready tables."""

from __future__ import annotations

import numpy as np
import pandas as pd

from supply_chain_contagion.validation import WEEK_COLUMN


def weekly_returns_to_long(frame: pd.DataFrame, market_ticker: str) -> pd.DataFrame:
    """Convert wide percentage returns to one firm-week row and add benchmark adjustments."""
    long = frame.melt(id_vars=[WEEK_COLUMN], var_name="ticker", value_name="return_pct")
    long = long.rename(columns={WEEK_COLUMN: "week_ending"})
    long["week_ending"] = pd.to_datetime(long["week_ending"])
    long["return_pct"] = pd.to_numeric(long["return_pct"], errors="coerce")
    long["return_log"] = np.log1p(long["return_pct"] / 100)

    market = (
        long.loc[long["ticker"].eq(market_ticker), ["week_ending", "return_pct"]]
        .rename(columns={"return_pct": "market_return_pct"})
        .drop_duplicates("week_ending")
    )
    long = long.merge(market, on="week_ending", how="left", validate="many_to_one")
    long["market_adjusted_return_pct"] = long["return_pct"] - long["market_return_pct"]
    return long.sort_values(["ticker", "week_ending"], ignore_index=True)


def add_financial_features(frame: pd.DataFrame) -> pd.DataFrame:
    """Add scale-free ratios while preserving every source column and value."""
    result = frame.copy()
    revenue = pd.to_numeric(result["Revenue ($mm)"], errors="coerce")
    cost = pd.to_numeric(result["Cost of revenue ($mm)"], errors="coerce")
    denominator = revenue.where(revenue.ne(0))
    result["inventory_to_revenue"] = (
        pd.to_numeric(result["Inventory ($mm)"], errors="coerce") / denominator
    )
    result["debt_to_revenue"] = (
        pd.to_numeric(result["Total debt ($mm)"], errors="coerce") / denominator
    )
    result["cost_share_of_revenue"] = cost / denominator
    return result
