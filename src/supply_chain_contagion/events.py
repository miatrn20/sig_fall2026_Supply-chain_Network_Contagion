"""Pre-event market-model event studies for researcher-supplied supply news."""

from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm


def event_study(
    panel: pd.DataFrame, events: pd.DataFrame, exposures: pd.DataFrame, market_ticker: str
) -> pd.DataFrame:
    """Return per-event, per-company weekly abnormal returns and cumulative sums.

    events requires event_id, event_week (Friday), source_url, supply_direction
    (tightening or expansion), and timing_note describing announcement/session timing.
    exposures requires event_id, ticker, cohort (exposed/control), source_reference.
    Mapping announcement time to event_week is the researcher's explicit responsibility.
    Market betas use the 52 weeks at offsets -60 through -9. Event windows are -4 to +4.
    CAR is summed abnormal simple returns in percentage points, not compounded wealth.
    Overlaps are flagged. No independence-based pooled inference is reported.
    """
    event_fields = {"event_id", "event_week", "source_url", "supply_direction", "timing_note"}
    exposure_fields = {"event_id", "ticker", "cohort", "source_reference"}
    if events.empty or exposures.empty:
        raise ValueError("Supply-news events and sourced exposure assignments are required.")
    if not event_fields.issubset(events) or not exposure_fields.issubset(exposures):
        raise ValueError("Missing event evidence or exposure fields. See event_study docstring.")
    if events[list(event_fields)].isna().any().any():
        raise ValueError("Event evidence must be complete.")
    if exposures[list(exposure_fields)].isna().any().any():
        raise ValueError("Exposure evidence must be complete.")
    for frame, columns in ((events, event_fields), (exposures, exposure_fields)):
        if frame[list(columns)].astype(str).apply(lambda s: s.str.strip().eq("")).any().any():
            raise ValueError("Evidence fields cannot be blank.")
    events = events.copy()
    exposures = exposures.copy()
    events["event_id"] = events.event_id.astype(str)
    exposures["event_id"] = exposures.event_id.astype(str)
    if events.event_id.duplicated().any() or exposures.duplicated(["event_id", "ticker"]).any():
        raise ValueError("Events and event-company exposure keys must be unique.")
    if set(exposures.event_id) != set(events.event_id):
        raise ValueError("Every event needs exposures and every exposure needs a known event.")
    if not exposures.cohort.isin(["exposed", "control"]).all():
        raise ValueError("Cohort must be exposed or control.")
    if not events.supply_direction.isin(["tightening", "expansion"]).all():
        raise ValueError("Supply direction must be tightening or expansion.")
    unknown = set(exposures.ticker) - set(panel.columns)
    if unknown or market_ticker in set(exposures.ticker):
        raise ValueError(f"Invalid exposure tickers: {sorted(unknown)}")
    if not panel.index.is_unique or not panel.index.is_monotonic_increasing:
        raise ValueError("Panel dates must be sorted and unique.")
    if not panel.index.to_series().diff().dropna().eq(pd.Timedelta(weeks=1)).all():
        raise ValueError("Event windows require consecutive weekly observations.")
    if not np.isfinite(panel.to_numpy(dtype=float)).all():
        raise ValueError("Event inputs must be finite.")
    dates = pd.to_datetime(events.event_week)
    if not dates.dt.day_of_week.eq(4).all() or not dates.isin(panel.index).all():
        raise ValueError("Event weeks must be Friday dates present in the return panel.")
    positions = panel.index.get_indexer(pd.DatetimeIndex(dates)).tolist()
    if any(position < 60 or position + 4 >= len(panel) for position in positions):
        raise ValueError("Each event needs a complete estimation period and event window.")
    rows = []
    for event, position in zip(events.itertuples(), positions, strict=True):
        overlaps = sum(abs(position - other) <= 8 for other in positions) > 1
        contamination = any(position - 60 <= other <= position - 9 for other in positions)
        estimation = panel.iloc[position - 60 : position - 8]
        window = panel.iloc[position - 4 : position + 5]
        for exposure in exposures.loc[exposures.event_id.eq(str(event.event_id))].itertuples():
            fit = sm.OLS(
                estimation[exposure.ticker], sm.add_constant(estimation[[market_ticker]])
            ).fit()
            abnormal = window[exposure.ticker] - fit.predict(
                sm.add_constant(window[[market_ticker]], has_constant="add")
            )
            for offset, (week, value) in enumerate(abnormal.items(), start=-4):
                rows.append(
                    {
                        "event_id": event.event_id,
                        "event_week": event.event_week,
                        "ticker": exposure.ticker,
                        "cohort": exposure.cohort,
                        "supply_direction": event.supply_direction,
                        "week_ending": week,
                        "relative_week": offset,
                        "abnormal_return_pp": value,
                        "car_from_minus4_pp": float(abnormal.iloc[: offset + 5].sum()),
                        "car_from_event_pp": float(abnormal.iloc[4 : offset + 5].sum())
                        if offset >= 0
                        else np.nan,
                        "overlapping_event_window": overlaps,
                        "other_event_in_estimation": contamination,
                        "estimation_n": len(estimation),
                        "source_url": event.source_url,
                        "exposure_source": exposure.source_reference,
                    }
                )
    return pd.DataFrame(rows)
