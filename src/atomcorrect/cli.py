"""Command-line interface."""

import argparse

from .inference import predict_csv
from .pipeline import run
from .report import report


def main():
    parser = argparse.ArgumentParser(
        prog="atomcorrect", description="Atmospheric model bias correction"
    )
    parser.add_argument("--version", action="version", version="AtomCorrect 0.1.0")
    sub = parser.add_subparsers(dest="command", required=True)
    cmd = sub.add_parser("run", help="Run an experiment from YAML")
    cmd.add_argument("config")
    pred = sub.add_parser("predict", help="Predict from a trusted local joblib bundle")
    pred.add_argument("artifact")
    pred.add_argument("simulation")
    pred.add_argument("output")
    pred.add_argument("--timezone", required=True)
    pred.add_argument("--scale", type=float, default=1.0)
    rpt = sub.add_parser(
        "report", help="Evaluate an experiment, run directory or prediction YAML"
    )
    rpt.add_argument("source")
    rpt.add_argument("--output")
    args = parser.parse_args()
    if args.command == "report":
        print(f"Report: {report(args.source, output=args.output)}")
    if args.command == "predict":
        predict_csv(
            args.artifact, args.simulation, args.timezone, scale=args.scale
        ).to_csv(args.output, index=False, mode="x")
    if args.command == "run":
        print(f"Results: {run(args.config)}")


if __name__ == "__main__":
    main()
