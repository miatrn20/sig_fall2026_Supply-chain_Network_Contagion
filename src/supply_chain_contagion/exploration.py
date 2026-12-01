"""Exploratory return relationships, with provisional groups and explicit timing.

Group membership is an analyst proposal, not a sourced supplier-customer network.
Coefficients describe return associations, not identified HBM supply shocks.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import f as f_distribution
from scipy.stats import t as t_distribution
from statsmodels.stats.multitest import multipletests
from statsmodels.stats.sandwich_covariance import S_hac_simple

GROUPS = {
    "HBM": ["MU.O", "000660.KS", "005930.KS"],
    "Accelerators": ["NVDA.O", "AMD.O"],
    "Servers": ["SMCI.O", "DELL.N", "HPE.N"],
    "Cloud": ["MSFT.O", "GOOGL.O", "AMZN.O", "META.O"],
    "Context": ["TSM.N", "AAPL.O", "HPQ.N", "0992.HK"],
}
PATHS = [
    ("HBM", "Accelerators"),
    ("Accelerators", "Servers"),
    ("Servers", "Cloud"),
    ("HBM", "Servers"),
    ("HBM", "Cloud"),
]


def return_panel(long: pd.DataFrame, market_ticker: str) -> pd.DataFrame:
    """Reject gaps and duplicate observations rather than shifting across missing weeks."""
    panel = long.pivot(index="week_ending", columns="ticker", values="return_pct").sort_index()
    panel.index = pd.DatetimeIndex(pd.to_datetime(panel.index))
    expected = {ticker for members in GROUPS.values() for ticker in members} | {market_ticker}
    if not expected.issubset(panel.columns):
        raise ValueError(f"Missing required tickers: {sorted(expected - set(panel.columns))}")
    values = panel.to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values <= -100).any():
        raise ValueError("Returns must be finite and greater than -100 percent.")
    if (
        len(panel) < 110
        or not panel.index.to_series().diff().dropna().eq(pd.Timedelta(weeks=1)).all()
    ):
        raise ValueError("At least 110 consecutive weekly observations are required.")
    return panel


def group_returns(panel: pd.DataFrame) -> pd.DataFrame:
    """Equal-weight local-currency simple returns, in percentage points."""
    return pd.DataFrame({name: panel[members].mean(axis=1) for name, members in GROUPS.items()})


def market_residuals(panel: pd.DataFrame, market: pd.Series) -> pd.DataFrame:
    """Full-sample fitted residuals for descriptive plots only, never forecasting."""
    design = sm.add_constant(market.rename("market"))
    return pd.DataFrame(
        {name: sm.OLS(panel[name], design).fit().resid for name in panel}, index=panel.index
    )


def model_frame(
    outcome: pd.Series,
    upstream: pd.Series,
    market: pd.Series,
    lags: tuple[int, ...],
    *,
    include_own_lag: bool = True,
) -> pd.DataFrame:
    """At row t, lag k uses upstream[t-k]; negative k is a future-return placebo."""
    frame = pd.DataFrame({"outcome": outcome, "market": market})
    if include_own_lag:
        frame["own_lag1"] = outcome.shift(1)
    for lag in lags:
        frame[f"upstream_lag{lag}"] = upstream.shift(lag)
    return frame.dropna()


def fit_relationship(
    frame: pd.DataFrame, predictors: list[str], focal: str, hac_lags: int = 4
) -> dict[str, Any]:
    """OLS with Newey-West HAC errors and an incremental adjusted R-squared comparison."""
    design = sm.add_constant(frame[predictors], has_constant="add")
    if len(frame) <= len(design.columns) + hac_lags:
        raise ValueError("Insufficient observations for the requested model.")
    if np.linalg.matrix_rank(design.to_numpy()) != design.shape[1]:
        raise ValueError("Regression design is rank deficient.")
    fit = sm.OLS(frame.outcome, design).fit()
    # Zero scores for omitted dates preserve calendar distances in the HAC kernel.
    # Parameter estimates and residual degrees of freedom still use observed rows only.
    dates = pd.DatetimeIndex(frame.index)
    calendar = pd.date_range(dates.min(), dates.max(), freq="7D")
    if not dates.is_unique or not dates.is_monotonic_increasing or not dates.isin(calendar).all():
        raise ValueError("Model rows must have unique, sorted, weekly calendar dates.")
    scores = design.mul(fit.resid, axis=0).reindex(calendar, fill_value=0).to_numpy()
    bread = fit.normalized_cov_params.to_numpy()
    covariance = bread @ S_hac_simple(scores, nlags=hac_lags) @ bread
    focal_index = design.columns.get_loc(focal)
    standard_error = float(np.sqrt(covariance[focal_index, focal_index]))
    coefficient = float(fit.params[focal])
    critical = float(t_distribution.ppf(0.975, fit.df_resid))
    p_value = float(2 * t_distribution.sf(abs(coefficient / standard_error), fit.df_resid))
    controls = [column for column in predictors if not column.startswith("upstream_")]
    baseline = sm.OLS(frame.outcome, sm.add_constant(frame[controls], has_constant="add")).fit()
    upstream_columns = [column for column in predictors if column.startswith("upstream_")]
    restriction = np.zeros((len(upstream_columns), len(design.columns)))
    for row, column in enumerate(upstream_columns):
        restriction[row, design.columns.get_loc(column)] = 1
    restricted_parameters = restriction @ fit.params.to_numpy()
    restricted_covariance = restriction @ covariance @ restriction.T
    joint_statistic = float(
        restricted_parameters @ np.linalg.pinv(restricted_covariance) @ restricted_parameters
    ) / len(upstream_columns)
    joint_p = float(f_distribution.sf(joint_statistic, len(upstream_columns), fit.df_resid))
    return {
        "coefficient": coefficient,
        "se_hac": standard_error,
        "ci_low": coefficient - critical * standard_error,
        "ci_high": coefficient + critical * standard_error,
        "p_value": p_value,
        "joint_p": joint_p,
        "n": int(fit.nobs),
        "adjusted_r2": float(fit.rsquared_adj),
        "incremental_adjusted_r2": float(fit.rsquared_adj - baseline.rsquared_adj),
        "sample_start": str(frame.index.min().date()),
        "sample_end": str(frame.index.max().date()),
    }


def adjust_tests(
    table: pd.DataFrame, families: list[str], p_column: str = "p_value"
) -> pd.DataFrame:
    """Benjamini-Hochberg adjustment within explicitly named exploratory test families."""
    result = table.copy()
    result["q_value"] = np.nan
    for indexes in result.groupby(families, dropna=False).groups.values():
        result.loc[indexes, "q_value"] = multipletests(
            result.loc[indexes, p_column].to_numpy(), method="fdr_bh"
        )[1]
    return result


def contemporaneous(
    panel: pd.DataFrame, market_ticker: str, exclude_dates: pd.DatetimeIndex | None = None
) -> pd.DataFrame:
    """Compare raw, unit-beta subtraction, and fitted market control on identical rows."""
    baskets = group_returns(panel)
    market = panel[market_ticker]
    outcomes = [(name, baskets[name], "group") for name in ("Accelerators", "Servers", "Cloud")]
    outcomes += [
        (ticker, panel[ticker], "company")
        for ticker in panel.columns
        if ticker not in {*GROUPS["HBM"], market_ticker}
    ]
    rows = []
    for name, outcome, level in outcomes:
        for strategy in ("raw", "subtract_spy", "market_control"):
            upstream = baskets.HBM
            response = outcome
            if strategy == "subtract_spy":
                upstream, response = upstream - market, response - market
            frame = model_frame(response, upstream, market, (0,), include_own_lag=False)
            if exclude_dates is not None:
                frame = frame.loc[~frame.index.isin(exclude_dates)]
            predictors = ["upstream_lag0"]
            if strategy == "market_control":
                predictors.append("market")
            rows.append(
                {
                    "outcome": name,
                    "level": level,
                    "strategy": strategy,
                    **fit_relationship(frame, predictors, "upstream_lag0"),
                }
            )
    return adjust_tests(pd.DataFrame(rows), ["level", "strategy"])


def lag_models(
    panel: pd.DataFrame, market_ticker: str, exclude_dates: pd.DatetimeIndex | None = None
) -> pd.DataFrame:
    """Single lags, joint four-lag models, reverse directions, and future-return placebos."""
    baskets = group_returns(panel)
    pairs = [(a, b, "forward") for a, b in PATHS]
    pairs += [(b, a, "reverse") for a, b in PATHS]
    rows = []
    for source, target, direction in pairs:
        # A common lag-4 eligible sample makes single and joint lag models comparable.
        frame = model_frame(baskets[target], baskets[source], panel[market_ticker], (1, 2, 3, 4))
        if exclude_dates is not None:
            frame = frame.loc[~frame.index.isin(exclude_dates)]
        for lag in (1, 2, 3, 4):
            focal = f"upstream_lag{lag}"
            rows.append(
                {
                    "source": source,
                    "target": target,
                    "direction": direction,
                    "strategy": "single_lag",
                    "lag": lag,
                    **fit_relationship(frame, ["market", "own_lag1", focal], focal),
                }
            )
        predictors = ["market", "own_lag1", *[f"upstream_lag{k}" for k in (1, 2, 3, 4)]]
        for lag in (1, 2, 3, 4):
            rows.append(
                {
                    "source": source,
                    "target": target,
                    "direction": direction,
                    "strategy": "joint_lags",
                    "lag": lag,
                    **fit_relationship(frame, predictors, f"upstream_lag{lag}"),
                }
            )
        placebo = model_frame(baskets[target], baskets[source], panel[market_ticker], (-1,))
        if exclude_dates is not None:
            placebo = placebo.loc[~placebo.index.isin(exclude_dates)]
        rows.append(
            {
                "source": source,
                "target": target,
                "direction": direction,
                "strategy": "future_placebo",
                "lag": -1,
                **fit_relationship(
                    placebo, ["market", "own_lag1", "upstream_lag-1"], "upstream_lag-1"
                ),
            }
        )
    result = adjust_tests(pd.DataFrame(rows), ["strategy"])
    joint = result.loc[result.strategy.eq("joint_lags")].drop_duplicates(["source", "target"])
    joint = adjust_tests(joint, ["strategy"], "joint_p")
    lookup = joint.set_index(["source", "target"]).q_value.to_dict()
    result["joint_q"] = [
        lookup.get((row.source, row.target), np.nan) if row.strategy == "joint_lags" else np.nan
        for row in result.itertuples()
    ]
    return result


def rolling_correlations(panel: pd.DataFrame, market_ticker: str) -> pd.DataFrame:
    baskets = group_returns(panel).drop(columns="Context")
    rows = []
    market = panel[market_ticker]
    for source, target in PATHS:
        for window in (13, 26, 52):
            raw = baskets[source].rolling(window).corr(baskets[target])
            source_market = baskets[source].rolling(window).corr(market)
            target_market = baskets[target].rolling(window).corr(market)
            partial: pd.Series = (raw - source_market * target_market) / np.sqrt(
                (1 - source_market**2) * (1 - target_market**2)
            )
            for method, correlation in {"raw": raw, "market_partial": partial}.items():
                rows.append(
                    pd.DataFrame(
                        {
                            "week_ending": panel.index,
                            "source": source,
                            "target": target,
                            "method": method,
                            "window": window,
                            "correlation": correlation.to_numpy(),
                        }
                    )
                )
    return pd.concat(rows, ignore_index=True)


def forecast_comparison(panel: pd.DataFrame, market_ticker: str) -> pd.DataFrame:
    """Expanding one-week forecasts. Every predictor and training label predates the target.

    The baseline uses own lag and lagged SPY. All strategies use identical forecast weeks.
    Market returns for the target week are deliberately unavailable to every model.
    """
    baskets = group_returns(panel)
    rows = []
    pairs = [(a, b, "forward") for a, b in PATHS] + [(b, a, "reverse") for a, b in PATHS]
    for source, target, direction in pairs:
        frame = model_frame(baskets[target], baskets[source], panel[market_ticker], (1, 2, 3, 4))
        frame["market_lag1"] = panel[market_ticker].shift(1).reindex(frame.index)
        for stop in range(104, len(frame)):
            train, test = frame.iloc[:stop], frame.iloc[[stop]]
            base = ["own_lag1", "market_lag1"]
            for strategy, columns in {
                "historical_mean": [],
                "baseline": base,
                "upstream_lag1": [*base, "upstream_lag1"],
                "upstream_lags1to4": [*base, *[f"upstream_lag{k}" for k in (1, 2, 3, 4)]],
            }.items():
                fit = sm.OLS(
                    train.outcome, sm.add_constant(train[columns], has_constant="add")
                ).fit()
                prediction = float(
                    fit.predict(sm.add_constant(test[columns], has_constant="add")).iloc[0]
                )
                rows.append(
                    {
                        "week_ending": test.index[0],
                        "train_end": train.index[-1],
                        "source": source,
                        "target": target,
                        "direction": direction,
                        "strategy": strategy,
                        "actual": float(test.outcome.iloc[0]),
                        "prediction": prediction,
                    }
                )
    return pd.DataFrame(rows)


def forecast_scores(predictions: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (source, target, direction), group in predictions.groupby(
        ["source", "target", "direction"]
    ):
        wide = group.pivot(index="week_ending", columns="strategy", values="prediction")
        actual = (
            group.drop_duplicates("week_ending").set_index("week_ending").actual.reindex(wide.index)
        )
        base_mse = float(((wide.baseline - actual) ** 2).mean())
        for strategy in wide:
            errors = wide[strategy] - actual
            rows.append(
                {
                    "source": source,
                    "target": target,
                    "direction": direction,
                    "strategy": strategy,
                    "n_test": len(wide),
                    "rmse_pp": float(np.sqrt((errors**2).mean())),
                    "mae_pp": float(errors.abs().mean()),
                    "oos_r2_vs_baseline": 1 - float((errors**2).mean()) / base_mse,
                }
            )
    return pd.DataFrame(rows)
