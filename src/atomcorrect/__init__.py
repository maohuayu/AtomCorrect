"""Atmospheric model post-processing toolkit."""

from . import plotting as plot
from ._version import __version__
from .assessment import analyze_episodes, detect_episodes, diagnose
from .calibration import (
    ConformalizedQuantile,
    NormalizedConformal,
    SplitConformal,
    build_calibrator,
)
from .comparison import ComparisonResult, compare, compare_frame
from .demo import demo
from .inference import predict_csv, predict_frame
from .io import align, cmaq_grid, station_csv
from .metrics import air_metrics, event_scores, metrics, paired_bootstrap, winkler_score
from .pipeline import ExperimentResult, fit_experiment, run
from .report import report, write_report

__all__ = [
    "ComparisonResult",
    "ConformalizedQuantile",
    "ExperimentResult",
    "NormalizedConformal",
    "SplitConformal",
    "__version__",
    "air_metrics",
    "align",
    "analyze_episodes",
    "build_calibrator",
    "cmaq_grid",
    "compare",
    "compare_frame",
    "demo",
    "detect_episodes",
    "diagnose",
    "event_scores",
    "fit_experiment",
    "metrics",
    "paired_bootstrap",
    "plot",
    "predict_csv",
    "predict_frame",
    "report",
    "run",
    "station_csv",
    "winkler_score",
    "write_report",
]
