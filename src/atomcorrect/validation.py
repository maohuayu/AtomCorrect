"""Chronological disjoint time blocks, shared across all stations."""
import pandas as pd


def time_split(frame, train_fraction=0.6, calibration_fraction=0.2):
    if not (0 < train_fraction < 1 and 0 < calibration_fraction < 1 and train_fraction+calibration_fraction < 1):
        raise ValueError("Train and calibration fractions must be positive and sum to less than 1")
    times = pd.Index(frame.time.unique()).sort_values()
    n = len(times)
    a, b = int(n*train_fraction), int(n*(train_fraction+calibration_fraction))
    if not 0 < a < b < n:
        raise ValueError("Too few distinct timestamps for three partitions")
    labels = pd.Series("test", index=frame.index)
    labels.loc[frame.time < times[b]] = "calibration"
    labels.loc[frame.time < times[a]] = "train"
    return labels
