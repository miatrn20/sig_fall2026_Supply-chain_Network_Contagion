"""Reproducible exploratory outputs, saved to an explicitly selected directory."""

from __future__ import annotations

import base64
import hashlib
import html
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from string import Template
from typing import Any
from zoneinfo import ZoneInfo

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from supply_chain_contagion.data import load_source_data
from supply_chain_contagion.events import event_study
from supply_chain_contagion.exploration import (
    GROUPS,
    PATHS,
    contemporaneous,
    forecast_comparison,
    forecast_scores,
    group_returns,
    lag_models,
    market_residuals,
    return_panel,
    rolling_correlations,
)
from supply_chain_contagion.prepare import weekly_returns_to_long
from supply_chain_contagion.settings import load_settings
from supply_chain_contagion.validation import has_errors, validate_source_data


def _save_plot(figure: Any, output: Path, name: str) -> None:
    figure.savefig(output / "figures" / f"{name}.png", dpi=170, bbox_inches="tight")
    plt.close(figure)


def make_figures(
    panel: pd.DataFrame, market: str, tables: dict[str, pd.DataFrame], output: Path
) -> None:
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10})
    groups = group_returns(panel).drop(columns="Context")
    figure, axes = plt.subplots(2, 1, figsize=(11, 7), sharex=True)
    groups.plot(ax=axes[0], linewidth=0.8, alpha=0.8)
    axes[0].set(title="Weekly returns of provisional groups", ylabel="Return (%)")
    wealth = (1 + groups / 100).cumprod()
    wealth.plot(ax=axes[1], linewidth=1.5, logy=True, legend=False)
    axes[1].set(ylabel="Rebalanced local-return index (log scale)", xlabel="Week ending")
    figure.suptitle("Descriptive context | equal-weight groups, memberships unverified")
    figure.tight_layout()
    _save_plot(figure, output, "01_returns")

    figure, axes = plt.subplots(1, 2, figsize=(12, 5))
    for ax, method in zip(axes, ("pearson", "spearman"), strict=True):
        sns.heatmap(
            tables[f"group_residual_{method}"],
            vmin=-1,
            vmax=1,
            center=0,
            annot=True,
            fmt=".2f",
            cmap="vlag",
            ax=ax,
            square=True,
        )
        ax.set_title(f"Market-residual {method.title()} correlation")
    figure.suptitle("Full-sample descriptive residuals | Context is a comparison group")
    figure.tight_layout()
    _save_plot(figure, output, "02_correlations")

    rolling = tables["rolling_correlations"]
    figure, axes = plt.subplots(3, 1, figsize=(11, 9), sharex=True, sharey=True)
    for ax, (source, target) in zip(axes, PATHS[:3], strict=True):
        subset = rolling.loc[rolling.source.eq(source) & rolling.target.eq(target)]
        for method, style in (("raw", "--"), ("market_partial", "-")):
            curve = subset.loc[subset.window.eq(26) & subset.method.eq(method)]
            ax.plot(
                curve.week_ending,
                curve.correlation,
                style,
                label="Raw" if method == "raw" else "Controlling for SPY",
            )
        ax.axhline(0, color="gray", linewidth=0.7)
        ax.set(title=f"{source} / {target}", ylabel="Correlation", ylim=(-1, 1))
        ax.legend(loc="lower left", ncol=2)
    axes[-1].set_xlabel("Window ending week")
    figure.suptitle(
        "Rolling relationships | 26-week trailing windows\n"
        "Candidate Chart 2, subject to team confirmation"
    )
    figure.tight_layout()
    _save_plot(figure, output, "03_rolling_candidate_chart2")

    figure, axes = plt.subplots(1, 3, figsize=(13, 4), sharey=True)
    for ax, target in zip(axes, ("Accelerators", "Servers", "Cloud"), strict=True):
        for window in (13, 26, 52):
            subset = rolling.loc[
                rolling.source.eq("HBM")
                & rolling.target.eq(target)
                & rolling.method.eq("market_partial")
                & rolling.window.eq(window)
            ]
            ax.plot(subset.week_ending, subset.correlation, label=f"{window} weeks")
        ax.set(title=f"HBM / {target}", ylim=(-1, 1))
        ax.axhline(0, color="gray", linewidth=0.7)
        ax.tick_params(axis="x", rotation=40)
    axes[0].set_ylabel("Partial correlation controlling for SPY")
    axes[-1].legend(loc="lower left")
    figure.tight_layout()
    _save_plot(figure, output, "04_window_comparison")

    coefficients = tables["contemporaneous"]
    coefficients = coefficients.loc[
        coefficients.scenario.eq("primary") & coefficients.level.eq("group")
    ]
    figure, ax = plt.subplots(figsize=(9, 5))
    strategies = ["raw", "subtract_spy", "market_control"]
    for offset, strategy in enumerate(strategies):
        subset = coefficients.loc[coefficients.strategy.eq(strategy)].set_index("outcome")
        subset = subset.reindex(["Accelerators", "Servers", "Cloud"])
        x = np.arange(3) + (offset - 1) * 0.2
        ax.errorbar(
            x,
            subset.coefficient,
            yerr=[subset.coefficient - subset.ci_low, subset.ci_high - subset.coefficient],
            fmt="o",
            capsize=3,
            label=strategy,
        )
    ax.set_xticks(range(3), ["Accelerators", "Servers", "Cloud"])
    ax.set(ylabel="Return pp per 1 pp HBM basket return", title="Same-week regression comparison")
    ax.axhline(0, color="gray", linewidth=0.7)
    ax.legend()
    figure.text(0.05, 0.01, "95% HAC intervals. Provisional baskets. Association only.")
    figure.tight_layout(rect=(0, 0.04, 1, 1))
    _save_plot(figure, output, "05_regression_comparison")

    lags = tables["lag_models"]
    subset = lags.loc[lags.scenario.eq("primary") & lags.strategy.eq("single_lag")]
    grid = subset.pivot(index=["source", "target"], columns="lag", values="coefficient")
    annotations = grid.map(lambda value: f"{value:.2f}")
    for row in subset.to_dict("records"):
        if row["q_value"] < 0.05:
            key = ((row["source"], row["target"]), row["lag"])
            annotations.at[key] = str(annotations.at[key]) + " *"
    figure, ax = plt.subplots(figsize=(9, 7))
    sns.heatmap(grid, annot=annotations, fmt="", center=0, cmap="vlag", ax=ax)
    ax.set(
        title="Lag coefficients in both directions\n"
        "* exploratory BH q < 0.05 across 40 single-lag tests",
        xlabel="Weeks of delay",
    )
    figure.tight_layout()
    _save_plot(figure, output, "06_lag_comparison")

    scores = tables["forecast_scores"]
    scores = scores.loc[scores.strategy.ne("baseline")].copy()
    scores["path"] = scores.source + " → " + scores.target
    figure, ax = plt.subplots(figsize=(11, 6))
    sns.barplot(data=scores, x="oos_r2_vs_baseline", y="path", hue="strategy", ax=ax)
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set(
        title="Do upstream returns improve later-week forecasts?",
        xlabel="Out-of-sample R² versus own-return + lagged-SPY baseline",
        ylabel="",
    )
    figure.tight_layout()
    _save_plot(figure, output, "07_forecast_comparison")


def write_report(output: Path, tables: dict[str, pd.DataFrame], manifest: dict[str, Any]) -> None:
    """A self-contained, shareable report. Every empirical statement links to its table."""
    primary = tables["contemporaneous"]
    primary = primary.loc[primary.scenario.eq("primary") & primary.level.eq("group")]
    primary = primary[
        ["outcome", "strategy", "coefficient", "ci_low", "ci_high", "q_value", "adjusted_r2", "n"]
    ]
    lags = tables["lag_models"]
    single = lags.loc[lags.scenario.eq("primary") & lags.strategy.eq("single_lag")]
    joint = lags.loc[lags.scenario.eq("primary") & lags.strategy.eq("joint_lags")]
    joint = joint.drop_duplicates(["source", "target"])
    forecasts = tables["forecast_scores"]
    enhanced = forecasts.loc[forecasts.strategy.str.startswith("upstream_")]
    scenarios = []
    for scenario, frame in lags.loc[lags.strategy.eq("single_lag")].groupby("scenario"):
        scenarios.append(
            {
                "scenario": scenario,
                "tested": len(frame),
                "raw_p_below_0.05": int(frame.p_value.lt(0.05).sum()),
                "BH_q_below_0.05": int(frame.q_value.lt(0.05).sum()),
            }
        )

    def table(frame: pd.DataFrame) -> str:
        return frame.to_html(
            index=False,
            float_format=lambda x: f"{x:.2e}" if 0 < abs(x) < 0.0001 else f"{x:.4f}",
            border=0,
        )

    def plot(name: str, caption: str) -> str:
        data = base64.b64encode((output / "figures" / f"{name}.png").read_bytes()).decode()
        return (
            f'<figure><img src="data:image/png;base64,{data}">'
            f"<figcaption>{caption}</figcaption></figure>"
        )

    groups = pd.DataFrame(
        [
            {"group": name, "members": ", ".join(members), "status": "Provisional"}
            for name, members in GROUPS.items()
        ]
    )
    tradeoffs = pd.DataFrame(
        [
            [
                "Individual companies",
                "Shows heterogeneity",
                "Noisy, many comparisons, mixed businesses",
            ],
            [
                "Equal-weight baskets",
                "Readable summary, reduces firm-specific noise",
                "Provisional membership, hides differences",
            ],
            ["Raw returns", "Simple initial picture", "Common market moves inflate association"],
            ["Subtract SPY", "Transparent baseline", "Assumes every company has market beta one"],
            [
                "Fitted SPY control",
                "Allows different market sensitivities",
                "Cannot remove all common AI/semiconductor news",
            ],
            ["13-week window", "Reacts quickly", "Noisy with only 13 points"],
            [
                "26-week window",
                "Practical descriptive middle ground",
                "Still sensitive to endpoints",
            ],
            ["52-week window", "Smoother estimates", "Changes appear slowly"],
            ["Single lag", "Easy interpretation", "Correlated lagged inputs can mislead"],
            [
                "Joint four lags",
                "Tests additional lags together",
                "More parameters and wider uncertainty",
            ],
            [
                "Expanding forecasts",
                "Tests performance on later unseen weeks",
                "Short holdout and changing relationships",
            ],
        ],
        columns=["Strategy", "Advantage", "Tradeoff"],
    )
    template = Path(__file__).with_name("report_template.html")
    text = Template(template.read_text(encoding="utf-8")).substitute(
        {
            "created_local": html.escape(manifest["created_local"]),
            "single_significant": int(single.q_value.lt(0.05).sum()),
            "single_count": len(single),
            "joint_significant": int(joint.joint_q.lt(0.05).sum()),
            "joint_count": len(joint),
            "forecast_improvements": int(enhanced.oos_r2_vs_baseline.gt(0).sum()),
            "forecast_count": len(enhanced),
            "primary_end": manifest["primary_end"],
            "quality_table": table(tables["data_quality"]),
            "groups_table": table(groups),
            "returns_plot": plot(
                "01_returns",
                (
                    "Source table: group_returns.csv. Primary sample. Equal "
                    "weighting implies weekly rebalancing. The index is "
                    "descriptive."
                ),
            ),
            "correlations_plot": plot(
                "02_correlations",
                (
                    "Sources: group_residual_pearson.csv and "
                    "group_residual_spearman.csv. Residual betas use the full "
                    "primary sample for descriptive comparison only."
                ),
            ),
            "rolling_plot": plot(
                "03_rolling_candidate_chart2",
                (
                    "Source: rolling_correlations.csv. This is a candidate for "
                    "Chart 2. Its exact assigned specification is still "
                    "unverified."
                ),
            ),
            "window_plot": plot(
                "04_window_comparison",
                (
                    "Source: rolling_correlations.csv. All three window lengths "
                    "are shown rather than selected by apparent signal strength."
                ),
            ),
            "regression_table": table(primary),
            "regression_plot": plot(
                "05_regression_comparison",
                (
                    "Source: contemporaneous.csv, primary sample. Same-week "
                    "association does not establish temporal propagation."
                ),
            ),
            "lags_plot": plot(
                "06_lag_comparison",
                (
                    "Source: lag_models.csv. Columns are past upstream weeks. "
                    "Raw and adjusted p-values are both exported."
                ),
            ),
            "joint_table": table(
                joint[
                    [
                        "source",
                        "target",
                        "direction",
                        "joint_p",
                        "joint_q",
                        "n",
                        "incremental_adjusted_r2",
                    ]
                ]
            ),
            "forecast_plot": plot(
                "07_forecast_comparison",
                (
                    "Sources: forecast_scores.csv and forecast_predictions.csv. "
                    "Scores are descriptive, without forecast-superiority "
                    "significance claims."
                ),
            ),
            "forecast_table": table(enhanced),
            "sensitivity_table": table(pd.DataFrame(scenarios)),
            "tradeoffs_table": table(tradeoffs),
            "event_status": html.escape(manifest["event_status"]),
            "forward_joint_count": int(
                (joint.direction.eq("forward") & joint.joint_q.lt(0.05)).sum()
            ),
            "reverse_joint_count": int(
                (joint.direction.eq("reverse") & joint.joint_q.lt(0.05)).sum()
            ),
            "forward_forecast_count": int(
                (enhanced.direction.eq("forward") & enhanced.oos_r2_vs_baseline.gt(0)).sum()
            ),
            "company_regression_table": table(
                tables["contemporaneous"].loc[
                    tables["contemporaneous"].scenario.eq("primary")
                    & tables["contemporaneous"].level.eq("company")
                    & tables["contemporaneous"].strategy.eq("market_control"),
                    ["outcome", "coefficient", "ci_low", "ci_high", "q_value", "n"],
                ]
            ),
            "producer_sensitivity_table": table(
                tables["leave_one_producer_out"][
                    ["omitted_producer", "target", "coefficient", "ci_low", "ci_high"]
                ]
            ),
            "influence_table": table(
                tables["influential_week_sensitivity"][
                    ["target", "removed_week", "coefficient", "ci_low", "ci_high"]
                ]
            ),
            "mean_comparison_table": table(
                forecasts.loc[
                    forecasts.strategy.eq("historical_mean"),
                    ["source", "target", "rmse_pp", "oos_r2_vs_baseline"],
                ]
            ),
            "forecast_start": str(tables["forecast_predictions"].week_ending.min().date()),
            "forecast_end": str(tables["forecast_predictions"].week_ending.max().date()),
        }
    )
    (output / "SIG_HBM_Analysis.html").write_text(text, encoding="utf-8")


def run_exploration(
    config: Path, output: Path, events_path: Path | None = None, exposures_path: Path | None = None
) -> Path:
    settings = load_settings(config)
    if (events_path is None) != (exposures_path is None):
        raise ValueError("Provide both --events and --exposures, or neither.")
    source = load_source_data(settings)
    issues = validate_source_data(source, settings)
    if has_errors(issues):
        raise ValueError(f"Source validation failed: {issues}")
    long = weekly_returns_to_long(source.weekly_returns, settings.analysis.market_ticker)
    full = return_panel(long, settings.analysis.market_ticker)
    primary = full.iloc[:-1].copy()
    market = settings.analysis.market_ticker
    output = output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    (output / "tables").mkdir()
    (output / "figures").mkdir()
    baskets = group_returns(primary)
    residuals = market_residuals(baskets, primary[market])
    company_residuals = market_residuals(primary.drop(columns=market), primary[market])
    tables = {
        "weekly_returns_long": long,
        "group_returns": baskets.reset_index(),
        "group_raw_pearson": baskets.corr(),
        "group_residual_pearson": residuals.corr(),
        "group_residual_spearman": residuals.corr(method="spearman"),
        "company_raw_pearson": primary.drop(columns=market).corr(),
        "company_residual_pearson": company_residuals.corr(),
        "company_residual_spearman": company_residuals.corr(method="spearman"),
        "rolling_correlations": rolling_correlations(primary, market),
    }
    summary = primary.drop(columns=market).agg(["mean", "std", "min", "max"]).T
    summary["annualized_volatility_pct"] = summary["std"] * np.sqrt(52)
    tables["company_summary"] = summary.reset_index()
    tables["extreme_returns"] = long.assign(absolute_return=long.return_pct.abs()).nlargest(
        25, "absolute_return"
    )
    tables["data_quality"] = pd.DataFrame(
        [
            {"check": "Weekly dates", "value": len(full)},
            {"check": "Companies excluding SPY", "value": full.shape[1] - 1},
            {"check": "Missing returns", "value": int(full.isna().sum().sum())},
            {
                "check": "Duplicate company-week rows",
                "value": int(long.duplicated(["ticker", "week_ending"]).sum()),
            },
            {"check": "Financial rows", "value": len(source.financials)},
            {"check": "Financial companies", "value": source.financials.Ticker.nunique()},
            {
                "check": "Missing financial cells",
                "value": int(source.financials.isna().sum().sum()),
            },
            {
                "check": "Unresolved financial unit warning",
                "value": any(i.code == "financials.unit_ambiguity" for i in issues),
            },
        ]
    )
    stress = pd.DatetimeIndex(
        primary.index[primary[market].abs().gt(primary[market].abs().quantile(0.95))]
    )
    scenarios: dict[str, tuple[pd.DataFrame, pd.DatetimeIndex | None]] = {
        "primary": (primary, None),
        "include_last_week": (full, None),
        "exclude_market_stress": (primary, stress),
        "2023_2024": (primary.loc[pd.DatetimeIndex(primary.index).year <= 2024], None),
        "2025_2026": (primary.loc[pd.DatetimeIndex(primary.index).year >= 2025], None),
        "log_returns": (
            pd.DataFrame(
                100 * np.log1p(primary.to_numpy() / 100),
                index=primary.index,
                columns=primary.columns,
            ),
            None,
        ),
    }
    contemporaneous_tables, lag_tables = [], []
    for name, (panel, excluded) in scenarios.items():
        contemporaneous_tables.append(
            contemporaneous(panel, market, excluded).assign(scenario=name)
        )
        lag_tables.append(lag_models(panel, market, excluded).assign(scenario=name))
    tables["contemporaneous"] = pd.concat(contemporaneous_tables, ignore_index=True)
    tables["lag_models"] = pd.concat(lag_tables, ignore_index=True)
    predictions = forecast_comparison(primary, market)
    tables["forecast_predictions"] = predictions
    tables["forecast_scores"] = forecast_scores(predictions)
    # Producer-specific comparisons avoid claiming that a return-derived basket is a shock.
    producer_results = []
    from supply_chain_contagion.exploration import fit_relationship, model_frame

    for omitted in GROUPS["HBM"]:
        members = [name for name in GROUPS["HBM"] if name != omitted]
        upstream = primary[members].mean(axis=1)
        for target in ("Accelerators", "Servers", "Cloud"):
            frame = model_frame(
                baskets[target], upstream, primary[market], (0,), include_own_lag=False
            )
            producer_results.append(
                {
                    "omitted_producer": omitted,
                    "target": target,
                    **fit_relationship(frame, ["upstream_lag0", "market"], "upstream_lag0"),
                }
            )
    tables["leave_one_producer_out"] = pd.DataFrame(producer_results)
    influential = []
    import statsmodels.api as sm

    for target in ("Accelerators", "Servers", "Cloud"):
        frame = model_frame(
            baskets[target], baskets.HBM, primary[market], (0,), include_own_lag=False
        )
        design = sm.add_constant(frame[["upstream_lag0", "market"]])
        fit = sm.OLS(frame.outcome, design).fit()
        cooks = fit.get_influence().cooks_distance[0]
        date = frame.index[int(np.argmax(cooks))]
        influential.append(
            {
                "target": target,
                "removed_week": date,
                "cooks_distance": max(cooks),
                **fit_relationship(
                    frame.drop(index=date), ["upstream_lag0", "market"], "upstream_lag0"
                ),
            }
        )
    tables["influential_week_sensitivity"] = pd.DataFrame(influential)
    if events_path is not None and exposures_path is not None:
        tables["event_study"] = event_study(
            primary, pd.read_csv(events_path), pd.read_csv(exposures_path), market
        )
    matrix_names = [name for name in tables if name.endswith(("pearson", "spearman"))]
    for name, frame in tables.items():
        frame.to_csv(output / "tables" / f"{name}.csv", index=name in matrix_names)
    import importlib.metadata

    manifest = {
        "created_utc": datetime.now(UTC).isoformat(),
        "created_local": datetime.now(ZoneInfo("America/Los_Angeles")).strftime(
            "%B %d, %Y at %I:%M %p %Z"
        ),
        "source_workbook": str(settings.data.workbook),
        "analysis_source_sha256": {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(Path(__file__).parent.glob("*"))
            if path.suffix in {".py", ".html"}
        },
        "source_sha256": hashlib.sha256(settings.data.workbook.read_bytes()).hexdigest(),
        "base_commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=settings.root, text=True
        ).strip(),
        "working_tree_has_changes": bool(
            subprocess.check_output(
                ["git", "status", "--porcelain"], cwd=settings.root, text=True
            ).strip()
        ),
        "primary_end": str(primary.index.max().date()),
        "sensitivity_end": str(full.index.max().date()),
        "primary_weeks": len(primary),
        "groups_status": "provisional analyst classifications",
        "groups": GROUPS,
        "paths_status": "comparisons only, no verified edges",
        "hac_lags": 4,
        "rolling_windows": [13, 26, 52],
        "forecast_min_training_rows": 104,
        "event_status": "supplied events analyzed"
        if events_path
        else "pending sourced events and exposures",
        "versions": {
            name: importlib.metadata.version(name)
            for name in ["numpy", "pandas", "scipy", "statsmodels", "matplotlib"]
        },
        "source_warnings": [issue.to_dict() for issue in issues],
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    make_figures(primary, market, tables, output)
    write_report(output, tables, manifest)
    return output / "SIG_HBM_Analysis.html"
