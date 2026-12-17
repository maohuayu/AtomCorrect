"""Test-period diagnostics and publication-friendly figures."""

import pandas as pd

from .metrics import metrics


def summarize(test, threshold, timezone, min_hours):
    rows = []

    def append(group, name, f):
        f = f.loc[f.obs.notna()]
        if f.empty:
            return
        for method, col in [("raw", "sim"), ("corrected", "corrected")]:
            extra = (f.lower, f.upper) if method == "corrected" else (None, None)
            rows.append(
                {
                    "group": group,
                    "label": str(name),
                    "method": method,
                    **metrics(f.obs, f[col], *extra),
                }
            )

    append("overall", "all", test)
    for sid, f in test.groupby("station_id", sort=True):
        append("station", sid, f)
    # Station-local daily means from unique valid hourly observations. Not a regulatory compliance calculation.
    t = test.copy()
    local = t.time.dt.tz_convert(timezone)
    for i, season in enumerate(("DJF", "MAM", "JJA", "SON")):
        append("season", season, t.loc[(local.dt.month % 12) // 3 == i])
    append("hourly_concentration", f"<{threshold:g}", t.loc[t.obs < threshold])
    append("hourly_concentration", f">={threshold:g}", t.loc[t.obs >= threshold])
    t["local_day"] = t.time.dt.tz_convert(timezone).dt.strftime("%Y-%m-%d")
    t["local_hour"] = (
        local.dt.tz_localize(None).dt.floor("h").astype(str)
        + " "
        + local.dt.strftime("%z")
    )
    valid = t.loc[t.obs.notna()].copy()
    # Aggregate hourly first; sub-hourly inputs must not inflate valid hour counts.
    hourly = valid.groupby(
        ["station_id", "local_day", "local_hour"], as_index=False
    ).obs.mean()
    daily = (
        hourly.groupby(["station_id", "local_day"])
        .obs.agg(["mean", "count"])
        .reset_index()
    )
    daily["high_pollution"] = (daily["count"] >= min_hours) & (
        daily["mean"] >= threshold
    )
    # Missing or insufficient days break a run. Tag it by its first local date.
    high = daily.loc[daily.high_pollution].copy()
    dates = pd.to_datetime(high.local_day)
    starts = high.station_id.ne(high.station_id.shift()) | dates.diff().ne(
        pd.Timedelta(days=1)
    )
    daily["episode"] = high.local_day.where(starts).ffill()
    t = t.merge(daily, on=["station_id", "local_day"], how="left")
    for label, mask in [
        ("high", t.high_pollution.eq(True)),
        ("non_high", t.high_pollution.eq(False) & (t["count"] >= min_hours)),
    ]:
        append("daily_pollution", label, t.loc[mask])
    for (site, start), frame in t.groupby(["station_id", "episode"]):
        append("episode", f"{site}/{start}", frame)
    return pd.DataFrame(rows), daily


def plots(test, output, unit):
    import matplotlib.pyplot as plt

    f = test.loc[test.obs.notna()]
    fig, ax = plt.subplots(figsize=(6, 5))
    ax.scatter(f.obs, f.sim, s=6, alpha=0.28, label="Raw", color="#778da9")
    ax.scatter(f.obs, f.corrected, s=6, alpha=0.28, label="Corrected", color="#087f8c")
    hi = max(1, float(f[["obs", "sim", "corrected"]].max().max()))
    ax.plot([0, hi], [0, hi], "--", color=".4", lw=1)
    ax.set(
        xlabel=f"Observed ({unit})",
        ylabel=f"Model ({unit})",
        xlim=(0, hi),
        ylim=(0, hi),
    )
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(output / "scatter.png", dpi=200)
    plt.close(fig)
    sid = f.groupby("station_id").size().idxmax()
    s = test.loc[test.station_id == sid].sort_values("time")
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.fill_between(
        s.time,
        s.lower,
        s.upper,
        alpha=0.15,
        color="#087f8c",
        label="Prediction interval",
    )
    for c, label, color in [
        ("obs", "Observed", "#222222"),
        ("sim", "Raw", "#778da9"),
        ("corrected", "Corrected", "#087f8c"),
    ]:
        ax.plot(s.time, s[c], label=label, color=color, lw=0.9)
    ax.set(title=f"Test period — station {sid}", ylabel=unit, xlabel="UTC")
    ax.legend(frameon=False, ncol=2)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(output / "timeseries.png", dpi=200)
    plt.close(fig)
