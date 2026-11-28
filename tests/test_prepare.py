import numpy as np
import pandas as pd

from supply_chain_contagion.prepare import add_financial_features, weekly_returns_to_long


def test_weekly_returns_are_long_and_market_adjusted() -> None:
    source = pd.DataFrame({"Week ending (Fri)": ["2026-01-02"], "FIRM": [10.0], "SPY.P": [2.0]})
    result = weekly_returns_to_long(source, "SPY.P")
    firm = result.loc[result["ticker"].eq("FIRM")].iloc[0]
    assert firm["market_adjusted_return_pct"] == 8.0
    assert np.isclose(firm["return_log"], np.log1p(0.10))


def test_financial_ratios_use_revenue_denominator() -> None:
    source = pd.DataFrame(
        {
            "Revenue ($mm)": [100.0],
            "Cost of revenue ($mm)": [60.0],
            "Inventory ($mm)": [20.0],
            "Total debt ($mm)": [10.0],
        }
    )
    result = add_financial_features(source)
    assert result.loc[0, "inventory_to_revenue"] == 0.2
    assert result.loc[0, "debt_to_revenue"] == 0.1
    assert result.loc[0, "cost_share_of_revenue"] == 0.6
