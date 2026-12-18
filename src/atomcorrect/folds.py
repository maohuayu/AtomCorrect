"""Expanding UTC windows and whole-site/grid-group holdouts with optional exclusions."""

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree


def _coordinates(path, sites):
    f = pd.read_csv(path, dtype={"station_id": str}).set_index("station_id")
    if not f.index.is_unique or not {"lat", "lon"}.issubset(f):
        raise ValueError("Supply one station_id,lat,lon row per site")
    xy = f.reindex(sites)[["lat", "lon"]].to_numpy(float)
    if not np.isfinite(xy).all() or (abs(xy) > [90, 180]).any():
        raise ValueError("Missing or invalid station coordinates")
    return np.radians(xy)


def _site_groups(data: pd.DataFrame, sites: np.ndarray, group_col, n_splits: int, seed: int):
    """Partition sites into n_splits folds, keeping co-grouped sites together."""
    rng = np.random.default_rng(seed)
    if group_col is None:
        if len(sites) < n_splits:
            raise ValueError("Too few distinct stations")
        return [sites[idx] for idx in np.array_split(rng.permutation(len(sites)), n_splits)]

    cols = [group_col] if isinstance(group_col, str) else list(group_col)
    if not cols or not set(cols).issubset(data.columns):
        raise ValueError(f"Missing group_col columns: {cols}")
    mapping = data[["station_id", *cols]].drop_duplicates()
    if mapping[cols].isna().any().any():
        raise ValueError("Missing values in group_col")
    if mapping["station_id"].duplicated().any():
        raise ValueError("Each station_id must map to a single spatial group")
    keys = mapping[cols].astype(str).agg("::".join, axis=1)
    mapping = mapping.assign(_group_key=keys)
    unique_groups = np.array(sorted(mapping["_group_key"].unique()))
    if len(unique_groups) < n_splits:
        raise ValueError("Too few distinct spatial groups for requested folds")
    perm = unique_groups[rng.permutation(len(unique_groups))]
    group_splits = np.array_split(perm, n_splits)
    site_to_key = mapping.set_index("station_id")["_group_key"].reindex(sites)
    return [sites[site_to_key.isin(g).to_numpy()] for g in group_splits]


def folds(
    data,
    strategy,
    n_splits=3,
    *,
    gap_hours=0,
    buffer_km=0,
    stations=None,
    group_col=None,
    seed=42,
):
    """Yield train and test masks. All other rows are excluded."""
    if strategy not in ("time", "space", "joint"):
        raise ValueError("Expected time, space or joint")
    if type(n_splits) is not int or n_splits < 2:
        raise ValueError("At least two folds are required")
    if not np.isfinite([gap_hours, buffer_km]).all() or min(gap_hours, buffer_km) < 0:
        raise ValueError("Gap and buffer must be finite and nonnegative")
    if strategy == "time" and (buffer_km or stations is not None or group_col is not None):
        raise ValueError("Station exclusions require space or joint")
    if strategy == "space" and gap_hours:
        raise ValueError("Temporal gap requires time or joint")
    sites = np.array(sorted(data.station_id.unique()))
    times = pd.Index(data.time.unique()).sort_values()
    blocks = [None]
    groups = [None]
    if strategy != "space":
        if len(times) < n_splits + 1:
            raise ValueError("Too few distinct timestamps")
        blocks = np.array_split(np.arange(len(times)), n_splits + 1)[1:]
    if strategy != "time":
        groups = _site_groups(data, sites, group_col, n_splits, seed)
        if buffer_km:
            if stations is None:
                raise ValueError("A station CSV is required for a spatial buffer")
            xy = _coordinates(stations, sites)
            site_pos = {s: idx for idx, s in enumerate(sites)}
    for held_sites in groups:
        train_sites = test_sites = pd.Series(True, index=data.index)
        if held_sites is not None:
            test_sites = data.station_id.isin(held_sites)
            train_sites = ~test_sites
            if buffer_km:
                held_idx = [site_pos[s] for s in held_sites]
                dist = BallTree(xy[held_idx], metric="haversine").query(xy, k=1)[0][:, 0]
                train_sites = data.station_id.isin(sites[dist * 6371.0088 > buffer_km])
        for block in blocks:
            if block is None:
                yield train_sites, test_sites
            else:
                first = times[block[0]]
                cut = first - pd.Timedelta(hours=gap_hours)
                yield (
                    train_sites & (data.time < cut),
                    test_sites & data.time.between(first, times[block[-1]]),
                )
