"""Atmospheric model post-processing toolkit."""

from . import plotting as plot
from .assessment import analyze_episodes, detect_episodes, diagnose
from .calibration import SplitConformal
from .comparison import compare
from .demo import demo
from .inference import predict_csv
from .metrics import air_metrics, event_scores, metrics
from .pipeline import run
from .report import report, write_report

__version__ = "0.3.0"
__all__ = [
    "SplitConformal",
    "air_metrics",
    "analyze_episodes",
    "compare",
    "demo",
    "detect_episodes",
    "diagnose",
    "event_scores",
    "metrics",
    "plot",
    "predict_csv",
    "report",
    "run",
    "write_report",
]
