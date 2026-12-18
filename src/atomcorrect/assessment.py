"""Retrospective diagnostics on common held-out station records."""

import numpy as np
import pandas as pd

from .metrics import air_metrics, event_scores
from .plotting.temporal import lag_table

DEFAULT = ("sim", "corrected")
KEY = ["station_id", "time"]


def _paired(data, models, obs_only=False):
    if (
        isinstance(models, str)
        or (not models and not obs_only)
        or len(set(models)) != len(models)
        or set(models)
        & set(
            KEY + ["obs", "local_day", "episode", "count", "high_pollution", "lag", "n"]
        )
    ):
        raise ValueError("Use distinct prediction column names")
    cols = ["obs", *models]
    missing = set(KEY + cols) - set(data)
    if missing or not data.columns.is_unique:
        raise ValueError(f"Missing or duplicate columns: {missing}")
    f = data.copy()
    if "split" in f and not f.split.eq("test").fillna(False).all():
        raise ValueError("Supply test rows only")
    f["time"] = pd.to_datetime(f.time, format="mixed")
    if f.time.dt.tz is None:
        raise ValueError("Timestamps must be timezone-aware")
    f["time"] = f.time.dt.tz_convert("UTC")
    if f[KEY].isna().any().any() or f.duplicated(KEY).any():
        raise ValueError("Missing or duplicate station/time")
    f[cols] = f[cols].astype(float)
    f = f[np.isfinite(f[cols]).all(axis=1) & (f[cols] >= 0).all(axis=1)]
    if f.empty:
        raise ValueError("No common nonnegative pairs")
    return f.sort_values(KEY).reset_index(drop=True)


def _days(f, models, timezone, threshold, min_hours):
    if (
        not np.isfinite(threshold)
        or threshold < 0
        or not isinstance(min_hours, int)
        or not 1 <= min_hours <= 25
    ):
        raise ValueError("Invalid threshold or min_hours")
    t = f.time.dt.tz_convert(timezone)
    # Subtract minutes in elapsed time so repeated local hours remain distinct.
    h = f.time - (t.dt.tz_localize(None) - t.dt.tz_localize(None).dt.floor("h"))
    hourly = (
        f.groupby([f.station_id, h.rename("time")])[["obs", *models]]
        .mean()
        .reset_index()
    )
    hourly["local_day"] = hourly.time.dt.tz_convert(timezone).dt.strftime("%Y-%m-%d")
    groups = hourly.groupby(["station_id", "local_day"])
    d = groups[["obs", *models]].mean()
    d["count"] = groups.size()
    d = d.reset_index()
    d["high_pollution"] = (d["count"] >= min_hours) & (d.obs >= threshold)
    high = d[d.high_pollution]
    starts = high.station_id.ne(high.station_id.shift()) | pd.to_datetime(
        high.local_day
    ).diff().ne(pd.Timedelta(days=1))
    d["episode"] = high.local_day.where(starts).ffill()
    return hourly, d


def detect_episodes(
    data: pd.DataFrame, *, threshold=75.0, timezone="UTC", min_hours=20, models=()
) -> pd.DataFrame:
    """Return local daily means and start-date episode IDs. Default uses observations only."""
    return _days(
        _paired(data, models, obs_only=True), models, timezone, threshold, min_hours
    )[1]


def _events(hourly, daily, models, min_hours):
    episodes = []
    stages = []
    keys = ["station_id", "local_day"]
    core = hourly.merge(daily[keys + ["episode"]], on=keys, validate="many_to_one")
    by_day = {k: g for k, g in core.groupby(keys)}
    for (sid, start), block in core.groupby(["station_id", "episode"]):
        end = block.local_day.max()
        peak = block.obs.idxmax()
        when = block.loc[peak, "time"]
        obs = block.loc[peak, "obs"]
        parts = {
            "pre_peak": block[block.time < when],
            "peak": block.loc[[peak]],
            "post_peak": block[block.time > when],
        }
        for name, date, delta in [("background", start, -1), ("recovery", end, 1)]:
            key = (
                sid,
                (pd.Timestamp(date) + pd.Timedelta(days=delta)).strftime("%Y-%m-%d"),
            )
            adj = by_day.get(key)
            if adj is not None and len(adj) >= min_hours and adj.episode.isna().all():
                parts[name] = adj
        for model in models:
            idx = block[model].idxmax()
            value = block.loc[idx, model]
            stamp = block.loc[idx, "time"]
            row = {"station_id": sid, "start": start, "end": end, "model": model}
            episodes.append(
                {
                    **row,
                    "days": block.local_day.nunique(),
                    "hours": len(block),
                    "obs_peak": obs,
                    "model_peak": value,
                    "peak_bias": value - obs,
                    "obs_peak_utc": when.isoformat(),
                    "model_peak_utc": stamp.isoformat(),
                    "lag_h": (stamp - when).total_seconds() / 3600,
                    **air_metrics(block.obs, block[model]),
                }
            )
            for phase, g in parts.items():
                if len(g):
                    stages.append(
                        {**row, "phase": phase, **air_metrics(g.obs, g[model])}
                    )
    base = ["station_id", "start", "end", "model"]
    return (
        pd.DataFrame(episodes)
        if episodes
        else pd.DataFrame(
            columns=base
            + ["days", "hours", "obs_peak", "model_peak", "peak_bias", "lag_h"]
        ),
        pd.DataFrame(stages)
        if stages
        else pd.DataFrame(columns=base + ["phase", "n", "mb", "rmse"]),
    )


def analyze_episodes(
    data: pd.DataFrame, *, models=DEFAULT, threshold=75.0, timezone="UTC", min_hours=20
) -> dict:
    """Daily contingency scores and phase diagnostics for observation-defined events."""
    f = _paired(data, models)
    hourly, daily = _days(f, models, timezone, threshold, min_hours)
    valid = daily[daily["count"] >= min_hours]
    events, phases = _events(hourly, daily, models, min_hours)
    scores = [
        {"model": m, **event_scores(valid.obs, valid[m], threshold)} for m in models
    ]
    return {
        "daily": daily,
        "contingency": pd.DataFrame(scores),
        "episodes": events,
        "phases": phases,
    }


def diagnose(
    data: pd.DataFrame,
    *,
    models=DEFAULT,
    threshold=75.0,
    timezone="UTC",
    min_hours=20,
    cuts=(15, 35, 75, 115, 150),
    meteorology=None,
    intervals=None,
    coverage=0.9,
    max_lag=48,
) -> dict:
    """Group common pairs and evaluate daily episodes, intervals and lag correlations."""
    if (
        intervals is None
        and "corrected" in models
        and ("lower" in data) != ("upper" in data)
    ):
        raise ValueError("Supply both interval bounds")
    if not 0 < coverage < 1:
        raise ValueError("Invalid coverage")
    f = _paired(data, models)
    intervals = (
        intervals
        if intervals is not None
        else (
            {"corrected": ["lower", "upper"]}
            if "corrected" in models and {"lower", "upper"} <= set(f)
            else {}
        )
    )
    for m, bounds in intervals.items():
        if m not in models or len(bounds) != 2 or not set(bounds) <= set(f):
            raise ValueError("Invalid interval columns")
    results = []

    def add(kind, label, g):
        for m in models:
            limits = [g[c] for c in intervals.get(m, [])]
            values = air_metrics(
                g.obs, g[m], *limits, coverage=coverage if limits else None
            )
            if limits:
                values["coverage_gap"] = values["picp"] - coverage
            results.append({"group": kind, "label": str(label), "model": m, **values})

    add("overall", "all", f)
    t = f.time.dt.tz_convert(timezone)
    groupers = {
        "station": f.station_id,
        "year": t.dt.year,
        "month": t.dt.strftime("%Y-%m"),
        "season": ((t.dt.month % 12) // 3).map(
            dict(enumerate(["DJF", "MAM", "JJA", "SON"]))
        ),
        "hour": t.dt.hour,
        "period": np.where(t.dt.hour.between(6, 17), "day", "night"),
    }

    def bins(values, edges):
        edges = np.asarray(edges, float)
        if not np.isfinite(edges).all() or (np.diff(edges) <= 0).any():
            raise ValueError("Bin edges must increase")
        return pd.cut(values, [-np.inf, *edges, np.inf], right=False)

    groupers["concentration"] = bins(f.obs, cuts)
    for col, edges in (meteorology or {}).items():
        if col not in f:
            raise ValueError(f"Missing meteorological field {col}")
        groupers["met_" + col] = bins(
            f[col].astype(float).replace([np.inf, -np.inf], np.nan), edges
        )
    for kind, by in groupers.items():
        for label, g in f.groupby(by, observed=True):
            add(kind, label, g)
    tables = analyze_episodes(
        f, models=models, threshold=threshold, timezone=timezone, min_hours=min_hours
    )
    eligible = tables["daily"].loc[tables["daily"]["count"] >= min_hours]
    matched = f.assign(local_day=t.dt.strftime("%Y-%m-%d")).merge(
        eligible[["station_id", "local_day", "high_pollution"]],
        on=["station_id", "local_day"],
        validate="many_to_one",
    )
    for high, g in matched.groupby("high_pollution"):
        add("daily_pollution", "high" if high else "non_high", g)
    tables["metrics"] = pd.DataFrame(results)
    tables["lags"] = lag_table(f, models, max_lag=max_lag).reset_index()
    tables["quality"] = pd.DataFrame(
        [
            {
                "input_rows": len(data),
                "common_pairs": len(f),
                "excluded": len(data) - len(f),
                "sites": f.station_id.nunique(),
                "eligible_days": int((tables["daily"]["count"] >= min_hours).sum()),
                "events": len(tables["episodes"]) // len(models),
            }
        ]
    )
    return tables
