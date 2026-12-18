"""Portable diagnostic reports from experiments or held-out prediction tables."""

import base64
import json
from html import escape
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
import yaml
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.ticker import PercentFormatter

from .assessment import DEFAULT, _paired, diagnose
from .pipeline import run
from .plotting import episode
from .plotting._common import INK, TEAL, colour


def _sheetbook(tables, path):
    with pd.ExcelWriter(
        path,
        engine="xlsxwriter",
        engine_kwargs={
            "options": {"strings_to_formulas": False, "strings_to_urls": False}
        },
    ) as writer:
        book = writer.book
        header = book.add_format(
            {
                "bold": True,
                "font_color": "white",
                "bg_color": "#10334A",
                "valign": "vcenter",
            }
        )
        numbers = book.add_format({"num_format": "0.000"})
        for name, df in tables.items():
            df.to_excel(writer, sheet_name=name, index=False)
            sheet = writer.sheets[name]
            sheet.freeze_panes(1, 1)
            sheet.set_row(0, 23)
            if len(df):
                sheet.autofilter(0, 0, len(df), len(df.columns) - 1)
            for i, col in enumerate(df):
                sheet.write_string(0, i, col, header)
                width = max(len(col) + 3, 15 if df[col].dtype.kind in "if" else 28)
                sheet.set_column(
                    i, i, width, numbers if df[col].dtype.kind == "f" else None
                )


def _page(number, title, subtitle):
    fig = Figure(figsize=(11.7, 8.3), facecolor="white")
    fig.text(
        0.06,
        0.935,
        "ATOMCORRECT     /     ATMOSPHERIC DIAGNOSTICS",
        weight="bold",
        color=TEAL,
        fontsize=10,
    )
    fig.text(0.94, 0.935, f"PAGE    {number:02d}", ha="right", color=INK)
    fig.text(0.06, 0.866, title, fontsize=23, weight="bold", color=INK)
    fig.text(0.06, 0.822, subtitle, fontsize=11, color=INK)
    return fig


def _panel(fig, box, title):
    ax = fig.add_axes(box)
    ax.set_title(title, loc="left", color=INK, fontsize=12, pad=13, weight="bold")
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#e0eaf0")
    ax.spines[["right", "top"]].set_visible(False)
    ax.spines[["bottom", "left"]].set_color("#cad9e1")
    ax.tick_params(labelsize=9, colors=INK)
    return ax


def _table(fig, df, box):
    ax = fig.add_axes(box)
    ax.axis("off")

    def cell(v):
        if pd.isna(v):
            return "—"
        if isinstance(v, float):
            return str(int(v)) if v.is_integer() else f"{v:.3f}"
        return str(v)[:22]

    body = [[cell(v) for v in row] for row in df.itertuples(index=False, name=None)]
    tab = ax.table(
        cellText=body, colLabels=df.columns, cellLoc="center", bbox=[0, 0, 1, 1]
    )
    tab.auto_set_font_size(False)
    tab.set_fontsize(9)
    for (i, _), c in tab.get_celld().items():
        c.set_edgecolor("white")
        c.set_facecolor(INK if i == 0 else "#eaf5f4" if i % 2 else "#f3f6fa")
        c.get_text().set_color("white" if i == 0 else INK)


def _pages(f, tables, models, unit, timezone, threshold, min_hours, coverage):
    stats = tables["metrics"]
    q = tables["quality"].iloc[0]
    all_rows = stats[stats.group == "overall"]
    subtitle = f"{q.common_pairs:,} common pairs   /   {q.sites} sites   /   {f.time.min():%d %b %Y} – {f.time.max():%d %b %Y} UTC   /   {unit}"
    fig = _page(1, "Performance on common observations", subtitle)
    _table(
        fig,
        all_rows[["model", "n", "rmse", "mae", "mb", "r", "ioa", "fac2"]].head(6),
        [0.06, 0.57, 0.88, 0.19],
    )
    ax = _panel(fig, [0.09, 0.17, 0.39, 0.30], "Mean error by local hour")
    bx = _panel(fig, [0.57, 0.17, 0.37, 0.30], "Residual correlation at exact lags")
    ax.axhline(0, color=INK, lw=0.7)
    lag = tables["lags"]
    for i, m in enumerate(models):
        g = stats[(stats.group == "hour") & (stats.model == m)]
        ax.plot(
            range(24),
            g.set_index(g.label.astype(int)).mb.reindex(range(24)),
            ".-",
            color=colour(i),
            label=m,
        )
        bx.plot(lag.lag, lag[m], ".-", color=colour(i), ms=3)
    ax.set(xlabel=f"Hour ({timezone})", ylabel=f"MB ({unit})", xticks=range(0, 24, 4))
    ax.legend(frameon=False, fontsize=8, ncol=2)
    bx.set(xlabel="Elapsed hours", ylabel="Pearson r", ylim=(-1.05, 1.05))
    fig.text(
        0.06,
        0.055,
        f"{q.excluded:,} rows excluded. MB = prediction minus observation. Undefined correlations are left blank.",
        color=INK,
    )
    yield "overview", fig

    fig = _page(
        2,
        "Bias and interval coverage",
        f"Hourly observation bins   /   {unit}   /   paired rows, pooled across sites",
    )
    ax = _panel(fig, [0.09, 0.49, 0.39, 0.25], "Mean bias by concentration")
    bx = _panel(fig, [0.57, 0.49, 0.37, 0.25], "Empirical interval coverage")
    bins = stats[stats.group == "concentration"]
    labels = bins.label.unique()
    for i, m in enumerate(models):
        g = bins[bins.model == m].set_index("label").reindex(labels)
        ax.plot(labels, g.mb, "o-", color=colour(i), label=m)
        if "picp" in g and g.picp.notna().any():
            bx.plot(labels, g.picp, "o-", color=colour(i))
    ax.axhline(0, lw=0.8, color=INK)
    ax.set_ylabel(unit)
    ax.legend(frameon=False, fontsize=8, ncol=2)
    for a in [ax, bx]:
        a.tick_params(axis="x", labelrotation=23, labelsize=8)
    bx.axhline(coverage, color=INK, ls="--", lw=1)
    bx.set_ylim(-0.03, 1.03)
    bx.yaxis.set_major_formatter(PercentFormatter(1))
    if "picp" in all_rows:
        cols = ["model", "interval_n", "picp", "mpiw", "coverage_gap"]
        if "winkler" in all_rows.columns:
            cols.append("winkler")
        _table(
            fig,
            all_rows[cols].head(6),
            [0.06, 0.14, 0.88, 0.19],
        )
    else:
        fig.text(0.06, 0.23, "No prediction interval columns supplied.", color=INK)
    fig.text(
        0.06,
        0.055,
        f"Dashed line = {coverage:.1%} nominal coverage. Outcome-defined bins are retrospective. Dependence may affect coverage.",
        color=INK,
    )
    yield "coverage", fig

    events = tables["episodes"]
    fig = _page(
        3,
        "Pollution episodes",
        f"Daily mean ≥ {threshold:g} {unit}   /   ≥ {min_hours} valid hours   /   {q.eligible_days:,} eligible site-days   /   {q.events} episodes",
    )
    _table(
        fig,
        tables["contingency"][
            ["model", "hits", "misses", "false_alarms", "pod", "far", "csi"]
        ].head(6),
        [0.06, 0.59, 0.88, 0.16],
    )
    if len(events):
        top = events.loc[events.obs_peak.idxmax()]
        ax = fig.add_axes([0.09, 0.19, 0.85, 0.28])
        start = pd.Timestamp(top.start)
        end = pd.Timestamp(top.end) + pd.Timedelta(days=1)
        episode(
            f,
            station=top.station_id,
            start=start,
            end=end,
            models=models,
            timezone=timezone,
            unit=unit,
            ax=ax,
        )
        ax.set_title(
            f"Highest observed hourly peak   /   {top.station_id}   /   {top.start} to {top.end}",
            loc="left",
        )
        note = "Daily scores count site-days. The figure shows the observed event with the largest hourly mean."
    else:
        fig.text(0.06, 0.36, "No qualifying observed episodes.", color=INK, fontsize=16)
        note = "Daily scores use eligible site-days only. Undefined ratios are shown as dashes."
    fig.text(0.06, 0.055, note, color=INK)
    yield "episodes", fig

    fig = _page(
        4,
        "Station and period differences",
        f"Site RMSE ordered by {models[0]}   /   common pairs   /   {unit}",
    )
    ax = _panel(fig, [0.09, 0.49, 0.39, 0.25], "Station errors")
    sites = (
        stats[stats.group == "station"]
        .pivot(index="label", columns="model", values="rmse")
        .sort_values(models[0])
    )
    for i, m in enumerate(models):
        ax.scatter(np.arange(len(sites)) + 1, sites[m], s=19, color=colour(i), label=m)
    ax.set(xlabel="Site rank", ylabel=f"RMSE ({unit})")
    ax.legend(frameon=False, ncol=2, fontsize=8)
    bx = _panel(fig, [0.57, 0.49, 0.37, 0.25], "Mean bias by local period")
    periods = stats[stats.group == "period"].pivot(
        index="label", columns="model", values="mb"
    )
    for i, m in enumerate(models):
        x = np.arange(len(periods)) + (i - (len(models) - 1) / 2) * 0.75 / len(models)
        bx.bar(x, periods[m], width=0.65 / len(models), color=colour(i))
    bx.set_xticks(range(len(periods)), periods.index)
    bx.axhline(0, color=INK, lw=0.8)
    bx.set_ylabel(unit)
    _table(
        fig,
        all_rows[
            [
                "model",
                "crmse",
                "systematic_rmse",
                "unsystematic_rmse",
                "nme_pct",
                "mfb_pct",
                "mfe_pct",
            ]
        ],
        [0.06, 0.14, 0.88, 0.21],
    )
    fig.text(
        0.06,
        0.055,
        "Day = 06:00–17:59 local time. Error components use a descriptive regression fitted only for evaluation.",
        color=INK,
    )
    yield "stations", fig
    if events.empty:
        return
    fig = _page(
        5,
        "Peak timing and event phases",
        f"Equal weight per available site episode   /   {unit}   /   positive lag means late",
    )
    peaks = (
        events.groupby("model", sort=False)
        .agg(
            events=("days", "size"),
            peak_MB=("peak_bias", "mean"),
            median_lag_h=("lag_h", "median"),
            mean_abs_lag_h=("lag_h", lambda x: x.abs().mean()),
        )
        .reset_index()
    )
    _table(fig, peaks, [0.06, 0.57, 0.88, 0.18])
    phases = tables["phases"]
    order = ["background", "pre_peak", "peak", "post_peak", "recovery"]
    ax = _panel(
        fig, [0.10, 0.18, 0.83, 0.28], "Mean signed error within observed phase windows"
    )
    for i, m in enumerate(models):
        values = phases[phases.model == m].groupby("phase").mb.mean().reindex(order)
        ax.bar(
            np.arange(5) + (i - (len(models) - 1) / 2) * 0.78 / len(models),
            values,
            width=0.69 / len(models),
            color=colour(i),
            label=m,
        )
    counts = (
        phases[phases.model == models[0]]
        .groupby("phase")
        .size()
        .reindex(order, fill_value=0)
    )
    ax.set_xticks(
        range(5), [f"{k.replace('_', ' ').title()}\n(n={v})" for k, v in counts.items()]
    )
    ax.axhline(0, color=INK, lw=0.8)
    ax.legend(frameon=False, ncol=3, fontsize=8, loc="best")
    ax.set_ylabel(f"MB ({unit})")
    fig.text(
        0.06,
        0.055,
        "Peak phase uses the observed peak hour. Peak MB compares the two maxima, which can occur at different times.",
        color=INK,
    )
    yield "phases", fig


def write_report(
    data: pd.DataFrame,
    output,
    *,
    models=DEFAULT,
    unit="µg m⁻³",
    title="Atmospheric model evaluation",
    audit=None,
    **options,
) -> Path:
    """Write self-contained HTML, vector PDF, PNGs, XLSX and full CSV tables."""
    if not 1 <= len(models) <= 6:
        raise ValueError("Supply one to six models for the report")
    folder = Path(output)
    if folder.exists() and (not folder.is_dir() or any(folder.iterdir())):
        raise FileExistsError(f"Choose an empty report directory: {folder}")
    settings = {
        "threshold": 75.0,
        "timezone": "UTC",
        "min_hours": 20,
        "coverage": 0.9,
        **options,
    }
    tables = diagnose(data, models=models, **settings)
    f = _paired(data, models)
    for m in models:
        if len(m) > 24:
            raise ValueError("Report model names must be at most 24 characters")
    if audit:
        if not set(audit) <= {"alignment", "split"}:
            raise ValueError("Unsupported audit table")
        tables.update(audit)
    tables["settings"] = pd.DataFrame(
        {
            "field": ["title", "models", "unit", *settings],
            "value": [title, str(models), unit, *map(str, settings.values())],
        }
    )
    folder.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=folder.parent) as tmp:
        stage = Path(tmp)
        _render(stage, tables, f, models, unit, title, settings)
        for item in stage.iterdir():
            item.replace(folder / item.name)
    return folder


def _render(folder, tables, f, models, unit, title, settings):
    for name, df in tables.items():
        df.to_csv(folder / f"{name}.csv", index=False)
    _sheetbook(tables, folder / "statistics.xlsx")
    html = [
        """<!doctype html><html lang="en"><meta charset="utf-8">
    <style>body{font:16px system-ui;color:#10334a;background:#edf3f6;max-width:1080px;margin:auto;padding:3%}
    img,details{width:100%;background:white;border-radius:12px;margin:8px 0}
    details{overflow:auto}summary{padding:14px;color:#006b65;font-weight:bold;cursor:pointer}
    table{border-collapse:collapse;font-size:13px}td,th{padding:7px;text-align:right;border-bottom:1px solid #dfe8ee}</style>""",
        f"<title>{escape(title)}</title><h1>{escape(title)}</h1>",
    ]
    args = {k: settings[k] for k in ("timezone", "threshold", "min_hours", "coverage")}
    with PdfPages(folder / "report.pdf", metadata={"Title": title}) as pdf:
        for name, fig in _pages(f, tables, models, unit, **args):
            fig.text(0.06, 0.012, title[:110], fontsize=8, color=TEAL)
            path = folder / f"{name}.png"
            fig.savefig(path, dpi=200)
            pdf.savefig(fig)
            fig.savefig(folder / f"{name}.svg")
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
            html.append(f'<img alt="{name}" src="data:image/png;base64,{encoded}">')
    for name, df in tables.items():
        html.append(
            f"<details><summary>{name} · {len(df)} rows (first 100)</summary>"
            + df.head(100).to_html(index=False, escape=True, border=0)
            + "</details>"
        )
    (folder / "report.html").write_text("".join(html) + "</html>", encoding="utf-8")


def report(source, *, output=None) -> Path:
    """Run experiment YAML or read a completed run directory or prediction YAML."""
    path = Path(source).resolve()
    cfg = {} if path.is_dir() else yaml.safe_load(path.read_text(encoding="utf-8"))
    if "predictions" in cfg:
        data = pd.read_csv(path.parent / cfg["predictions"], dtype={"station_id": str})
        return write_report(
            data, output or path.parent / cfg["output"], **cfg.get("report", {})
        )
    root = path if path.is_dir() else run(path)
    meta = json.loads((root / "run_metadata.json").read_text(encoding="utf-8"))
    config = yaml.safe_load((root / "config.yaml").read_text(encoding="utf-8"))
    audit = {
        "alignment": pd.DataFrame(
            [json.loads((root / "alignment_audit.json").read_text())]
        ),
        "split": pd.read_csv(root / "split_audit.csv"),
    }
    data = pd.read_csv(root / "test_predictions.csv", dtype={"station_id": str})
    options = {
        "unit": meta["unit"],
        "timezone": meta["evaluation_timezone"],
        "threshold": meta["daily_threshold"],
        "min_hours": meta["min_daily_hours"],
        "coverage": meta["coverage_target"],
        "title": f"AtomCorrect · {meta['model']} · {meta['strategy']}",
        **config.get("report", {}),
    }
    return write_report(data, output or root / "analysis", audit=audit, **options)
