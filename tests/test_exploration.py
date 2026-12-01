"""Timing and leakage checks for exploratory modeling."""

import numpy as np
import pandas as pd
import pytest
import statsmodels.api as sm

from supply_chain_contagion.events import event_study
from supply_chain_contagion.exploration import (
    GROUPS,
    fit_relationship,
    forecast_comparison,
    group_returns,
    model_frame,
    return_panel,
    rolling_correlations,
)


def synthetic_panel():
    rng = np.random.default_rng(17)
    dates = pd.date_range("2020-01-03", periods=118, freq="W-FRI")
    tickers = [ticker for members in GROUPS.values() for ticker in members] + ["SPY.P"]
    return pd.DataFrame(rng.normal(size=(len(dates), len(tickers))), index=dates, columns=tickers)


def test_lags_use_past_and_placebo_uses_future():
    dates = pd.date_range("2020-01-03", periods=10, freq="W-FRI")
    values = pd.Series(np.arange(10.0), index=dates)
    frame = model_frame(values, values * 10, values, (1, 4, -1))
    assert frame.loc[dates[4], "upstream_lag1"] == 30
    assert frame.loc[dates[4], "upstream_lag4"] == 0
    assert frame.loc[dates[4], "upstream_lag-1"] == 50


def test_missing_calendar_week_is_rejected():
    panel = synthetic_panel().drop(index=synthetic_panel().index[20])
    long = (
        panel.rename_axis("week_ending")
        .reset_index()
        .melt("week_ending", var_name="ticker", value_name="return_pct")
    )
    with pytest.raises(ValueError, match="consecutive"):
        return_panel(long, "SPY.P")


def test_same_week_model_keeps_first_observation_and_recovers_known_coefficient():
    panel = synthetic_panel()
    upstream, market = panel["MU.O"], panel["SPY.P"]
    outcome = 1.2 + 0.7 * upstream + 2 * market
    frame = model_frame(outcome, upstream, market, (0,), include_own_lag=False)
    fit = fit_relationship(frame, ["upstream_lag0", "market"], "upstream_lag0")
    assert fit["n"] == len(panel)
    assert fit["coefficient"] == pytest.approx(0.7)


def test_hac_uses_calendar_distances_after_weeks_are_removed():
    panel = synthetic_panel()
    rng = np.random.default_rng(42)
    noise = rng.normal(size=len(panel))
    for index in range(1, len(noise)):
        noise[index] += 0.8 * noise[index - 1]
    outcome = 0.7 * panel["MU.O"] + 0.4 * panel["SPY.P"] + noise
    frame = model_frame(outcome, panel["MU.O"], panel["SPY.P"], (0,), include_own_lag=False).drop(
        index=panel.index[::3]
    )
    predictors = ["upstream_lag0", "market"]
    design = np.column_stack([np.ones(len(frame)), frame[predictors]])
    coefficients = np.linalg.lstsq(design, frame.outcome, rcond=None)[0]
    scores = design * (frame.outcome.to_numpy() - design @ coefficients)[:, None]
    meat = scores.T @ scores
    for row, first in enumerate(frame.index):
        for column in range(row):
            weeks = (first - frame.index[column]).days // 7
            if 1 <= weeks <= 4:
                cross = np.outer(scores[row], scores[column])
                meat += (1 - weeks / 5) * (cross + cross.T)
    bread = np.linalg.inv(design.T @ design)
    expected_se = np.sqrt((bread @ meat @ bread)[1, 1])
    actual = fit_relationship(frame, predictors, "upstream_lag0")
    assert actual["se_hac"] == pytest.approx(expected_se, rel=1e-10)


def test_calendar_hac_matches_standard_hac_for_complete_weeks():
    panel = synthetic_panel()
    frame = model_frame(panel["NVDA.O"], panel["MU.O"], panel["SPY.P"], (1, 2))
    predictors = ["market", "own_lag1", "upstream_lag1", "upstream_lag2"]
    fit = sm.OLS(frame.outcome, sm.add_constant(frame[predictors])).fit(
        cov_type="HAC", cov_kwds={"maxlags": 4}, use_t=True
    )
    actual = fit_relationship(frame, predictors, "upstream_lag1")
    assert actual["se_hac"] == pytest.approx(fit.bse["upstream_lag1"], rel=1e-10)
    assert actual["p_value"] == pytest.approx(fit.pvalues["upstream_lag1"], rel=1e-10)
    assert actual["ci_low"] == pytest.approx(fit.conf_int().loc["upstream_lag1", 0])
    restriction = np.zeros((2, len(predictors) + 1))
    restriction[0, 3] = 1
    restriction[1, 4] = 1
    assert actual["joint_p"] == pytest.approx(fit.wald_test(restriction, scalar=True).pvalue)


def test_rolling_partial_correlation_matches_within_window_residuals():
    panel = synthetic_panel()
    rolling = rolling_correlations(panel, "SPY.P")
    selected = rolling.loc[
        rolling.source.eq("HBM")
        & rolling.target.eq("Servers")
        & rolling.method.eq("market_partial")
        & rolling.window.eq(26)
    ]
    assert selected.correlation.iloc[:25].isna().all()
    baskets = group_returns(panel)
    window = slice(0, 26)
    design = np.column_stack([np.ones(26), panel["SPY.P"].iloc[window]])
    residuals = []
    for name in ("HBM", "Servers"):
        values = baskets[name].iloc[window].to_numpy()
        residuals.append(values - design @ np.linalg.lstsq(design, values, rcond=None)[0])
    assert selected.correlation.iloc[25] == pytest.approx(np.corrcoef(residuals)[0, 1])
    changed = panel.copy()
    changed.iloc[26:] += 80
    rerun = rolling_correlations(changed, "SPY.P")
    changed_selected = rerun.loc[
        rerun.source.eq("HBM")
        & rerun.target.eq("Servers")
        & rerun.method.eq("market_partial")
        & rerun.window.eq(26)
    ]
    assert selected.correlation.iloc[25] == pytest.approx(changed_selected.correlation.iloc[25])


def test_forecast_is_unchanged_by_current_or_future_returns():
    panel = synthetic_panel()
    original = forecast_comparison(panel, "SPY.P")
    first_week = original.week_ending.min()
    changed = panel.copy()
    changed.loc[first_week:] += 70
    altered = forecast_comparison(changed, "SPY.P")
    keys = ["source", "target", "strategy"]
    left = original.loc[original.week_ending.eq(first_week)].sort_values(keys)
    right = altered.loc[altered.week_ending.eq(first_week)].sort_values(keys)
    np.testing.assert_allclose(left.prediction, right.prediction, atol=1e-12)
    assert (original.train_end < original.week_ending).all()


def event_inputs(panel):
    events = pd.DataFrame(
        {
            "event_id": ["synthetic"],
            "event_week": [panel.index[80]],
            "source_url": ["https://example.org/test-fixture"],
            "supply_direction": ["tightening"],
            "timing_note": ["Synthetic pre-open fixture"],
        }
    )
    exposures = pd.DataFrame(
        {
            "event_id": ["synthetic"],
            "ticker": ["NVDA.O"],
            "cohort": ["exposed"],
            "source_reference": ["synthetic fixture, no real relationship asserted"],
        }
    )
    return events, exposures


def test_event_model_uses_only_estimation_period_and_has_correct_car():
    panel = synthetic_panel()
    panel["NVDA.O"] = 2 + 3 * panel["SPY.P"]
    panel.loc[panel.index[80], "NVDA.O"] += 5
    events, exposures = event_inputs(panel)
    result = event_study(panel, events, exposures, "SPY.P")
    assert len(result) == 9
    assert result.estimation_n.eq(52).all()
    np.testing.assert_allclose(result.abnormal_return_pp, [0, 0, 0, 0, 5, 0, 0, 0, 0], atol=1e-10)
    assert result.iloc[-1].car_from_event_pp == pytest.approx(5)
    with pytest.raises(ValueError, match="blank"):
        event_study(panel, events.assign(source_url=""), exposures, "SPY.P")


def test_event_window_must_be_complete():
    panel = synthetic_panel()
    events, exposures = event_inputs(panel)
    with pytest.raises(ValueError, match="complete estimation"):
        event_study(panel, events.assign(event_week=panel.index[-2]), exposures, "SPY.P")


def test_event_overlap_and_estimation_contamination_are_flagged():
    panel = synthetic_panel()
    events, exposures = event_inputs(panel)
    second = events.assign(event_id="second", event_week=panel.index[82])
    earlier = events.assign(event_id="earlier", event_week=panel.index[60])
    all_events = pd.concat([events, second, earlier], ignore_index=True)
    all_exposures = pd.concat(
        [exposures, exposures.assign(event_id="second"), exposures.assign(event_id="earlier")],
        ignore_index=True,
    )
    result = event_study(panel, all_events, all_exposures, "SPY.P")
    assert result.loc[result.event_id.eq("synthetic"), "overlapping_event_window"].all()
    assert result.loc[result.event_id.eq("synthetic"), "other_event_in_estimation"].all()
    assert not result.loc[result.event_id.eq("earlier"), "overlapping_event_window"].any()
