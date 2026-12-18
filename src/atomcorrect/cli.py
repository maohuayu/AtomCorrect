"""Command-line interface."""

import argparse

from ._version import __version__
from .inference import predict_csv
from .pipeline import run
from .report import report


def _parse_columns(pairs: list[str] | None) -> dict[str, str] | None:
    if not pairs:
        return None
    mapping: dict[str, str] = {}
    for item in pairs:
        if "=" not in item:
            raise ValueError(f"Expected SOURCE=TARGET in --column, got {item!r}")
        src, dst = item.split("=", 1)
        src, dst = src.strip(), dst.strip()
        if not src or not dst:
            raise ValueError(f"Empty column name in --column {item!r}")
        mapping[src] = dst
    return mapping


def main():
    parser = argparse.ArgumentParser(
        prog="atomcorrect", description="Atmospheric model bias correction"
    )
    parser.add_argument(
        "--version", action="version", version=f"AtomCorrect {__version__}"
    )
    sub = parser.add_subparsers(dest="command", required=True)
    cmd = sub.add_parser(
        "run", help="Run an experiment from YAML (YAML paths resolve relative to YAML)"
    )
    cmd.add_argument("config")

    pred = sub.add_parser(
        "predict",
        help="Predict from a trusted local joblib bundle (inherits training defaults when omitted)",
    )
    pred.add_argument("artifact")
    pred.add_argument("simulation")
    pred.add_argument("output")
    pred.add_argument(
        "--timezone",
        default=None,
        help="Source timezone (defaults to training simulation timezone if recorded)",
    )
    pred.add_argument(
        "--scale",
        type=float,
        default=None,
        help="Multiplicative unit scale (defaults to training simulation scale if recorded)",
    )
    pred.add_argument(
        "--column",
        dest="columns",
        action="append",
        metavar="SOURCE=TARGET",
        help="Rename simulation column before inference (repeatable)",
    )

    rpt = sub.add_parser(
        "report", help="Evaluate an experiment, run directory or prediction YAML"
    )
    rpt.add_argument("source")
    rpt.add_argument("--output", help="Output directory (relative to current directory)")

    sample = sub.add_parser("demo", help="Run an offline synthetic experiment")
    sample.add_argument("--output", help="Output directory (relative to current directory)")

    for name in ("compare", "cv"):
        c = sub.add_parser(
            name,
            help="Compare models on a holdout"
            if name == "compare"
            else "Evaluate rolling, spatial or joint folds",
        )
        c.add_argument("config")
        c.add_argument(
            "--output",
            required=True,
            help="Output directory (relative to current working directory)",
        )
        c.add_argument("--models", nargs="+")
        c.add_argument(
            "--n-jobs",
            type=int,
            default=None,
            help="Parallel workers for forest/boosting models",
        )
        if name == "cv":
            c.add_argument(
                "--strategy", choices=["time", "space", "joint"], required=True
            )
            c.add_argument("--folds", dest="n_splits", type=int, default=3)
            c.add_argument("--gap-hours", type=float, default=0)
            c.add_argument("--buffer-km", type=float, default=0)
            c.add_argument(
                "--stations",
                help="CSV with station_id,lat,lon (relative to current directory)",
            )
            c.add_argument(
                "--group-col",
                nargs="+",
                help="Spatial group column(s) kept together across folds (e.g. grid_row grid_col)",
            )

    args = parser.parse_args()
    if args.command == "demo":
        from .demo import demo

        root = demo(args.output)
        print(f"Synthetic report: {root / 'results/report.html'}")
        print(f"Comparison: {root / 'comparison/leaderboard.csv'}")
    elif args.command in ("compare", "cv"):
        from .comparison import compare

        opts = vars(args).copy()
        del opts["command"]
        print(f"Results: {compare(**opts)}")
    elif args.command == "report":
        print(f"Report: {report(args.source, output=args.output)}")
    elif args.command == "predict":
        cols = _parse_columns(args.columns)
        predict_csv(
            args.artifact,
            args.simulation,
            args.timezone,
            scale=args.scale,
            columns=cols,
        ).to_csv(args.output, index=False, mode="x")
    elif args.command == "run":
        print(f"Results: {run(args.config)}")


if __name__ == "__main__":
    main()
