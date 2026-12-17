"""Chronological disjoint time blocks, shared across all stations."""

import pandas as pd


def time_split(
    frame: pd.DataFrame, train_fraction: float = 0.6, calibration_fraction: float = 0.2
) -> pd.Series:
    if not (
        0 < train_fraction < 1
        and 0 < calibration_fraction < 1
        and train_fraction + calibration_fraction < 1
    ):
        raise ValueError(
            "Train and calibration fractions must be positive and sum to less than 1"
        )
    times = pd.Index(frame.time.unique()).sort_values()
    n = len(times)
    a, b = int(n * train_fraction), int(n * (train_fraction + calibration_fraction))
    if not 0 < a < b < n:
        raise ValueError("Too few distinct timestamps for three partitions")
    labels = pd.Series("test", index=frame.index)
    labels.loc[frame.time < times[b]] = "calibration"
    labels.loc[frame.time < times[a]] = "train"
    return labels


def partition(
    frame: pd.DataFrame,
    strategy: str = "time",
    train_fraction: float = 0.6,
    calibration_fraction: float = 0.2,
    calibration_stations=None,
    test_stations=None,
) -> pd.Series:
    """Hold out whole UTC timestamps, stations, or their diagonal intersections."""
    if strategy not in {"time", "space", "joint"}:
        raise ValueError("strategy must be time, space or joint")
    if strategy == "time":
        if calibration_stations is not None or test_stations is not None:
            raise ValueError("Station lists require space or joint")
        return time_split(frame, train_fraction, calibration_fraction)
    sites = set(frame.station_id)

    def station_set(values):
        if (
            not isinstance(values, list)
            or not values
            or not all(isinstance(x, str) for x in values)
        ):
            raise ValueError("Supply nonempty lists of quoted station IDs")
        if set(values) - sites:
            raise ValueError(f"Unknown stations: {set(values) - sites}")
        return set(values)

    cal, test = station_set(calibration_stations), station_set(test_stations)
    if cal & test or not sites - (cal | test):
        raise ValueError("Three disjoint station groups required")
    group = pd.Series("train", index=frame.index)
    group.loc[frame.station_id.isin(cal)] = "calibration"
    group.loc[frame.station_id.isin(test)] = "test"
    if strategy == "joint":
        block = time_split(frame, train_fraction, calibration_fraction)
        return group.where(group == block, "excluded")
    return group
