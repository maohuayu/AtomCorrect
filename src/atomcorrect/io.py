"""Station-hour input (CSV/Parquet) and CMAQ IOAPI nearest-grid extraction."""

from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

KEY = ["station_id", "time"]
EARTH_RADIUS_KM = 6371.0088
GRID_ATTRS = (
    "GDTYP",
    "P_ALP",
    "P_BET",
    "P_GAM",
    "XCENT",
    "YCENT",
    "XORIG",
    "YORIG",
    "XCELL",
    "YCELL",
)


def _timestamps_slow(values, timezone):
    result = []
    for value in values:
        t = pd.Timestamp(value)
        if pd.isna(t):
            raise ValueError("Missing timestamp")
        if t.tzinfo is None:
            t = t.tz_localize(timezone, ambiguous="raise", nonexistent="raise")
        result.append(t.tz_convert("UTC"))
    return pd.DatetimeIndex(result)


def timestamps(values, timezone):
    """Interpret naive timestamps in an explicit timezone, normalize to UTC."""
    if not timezone:
        raise ValueError("A source timezone is required (e.g. UTC or Asia/Shanghai).")
    s = pd.Series(values, copy=False)
    if s.empty:
        return pd.DatetimeIndex([], tz="UTC")
    if s.isna().any():
        raise ValueError("Missing timestamp")
    if pd.api.types.is_string_dtype(s.dtype) or s.dtype == object:
        str_mask = s.map(lambda v: isinstance(v, str) and v.strip() == "")
        if str_mask.any():
            raise ValueError("Missing timestamp")
    try:
        parsed = pd.to_datetime(s, format="mixed", errors="raise")
    except (ValueError, TypeError):
        return _timestamps_slow(values, timezone)
    if parsed.isna().any():
        raise ValueError("Missing timestamp")
    if isinstance(parsed.dtype, pd.DatetimeTZDtype):
        return pd.DatetimeIndex(parsed.dt.tz_convert("UTC"))
    if pd.api.types.is_datetime64_any_dtype(parsed.dtype):
        localized = parsed.dt.tz_localize(
            timezone, ambiguous="raise", nonexistent="raise"
        )
        return pd.DatetimeIndex(localized.dt.tz_convert("UTC"))
    return _timestamps_slow(values, timezone)


def station_csv(path, value, timezone, scale=1.0, columns=None, features=(), *, solar=False):
    """Read station-hour records from CSV (including compressed) or Parquet."""
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError("Unit scale must be positive and finite")
    # Mapping is source column -> standard column; retain leading zero station IDs.
    columns = columns or {}
    station_col = next(
        (k for k, v in columns.items() if v == "station_id"), "station_id"
    )
    suffix = Path(path).suffix.lower()
    if suffix in {".parquet", ".pq"}:
        df = pd.read_parquet(path)
        if station_col in df.columns:
            df[station_col] = df[station_col].astype("string")
    else:
        df = pd.read_csv(path, dtype={station_col: "string"})
    df = df.rename(columns=columns)
    if solar and "lon" not in features:
        features = [*features, "lon"]
    required = KEY + [value] + list(features)
    if len(set(required)) != len(required) or not df.columns.is_unique:
        raise ValueError("Duplicate columns or feature names")
    missing = set(required) - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns in {path}: {sorted(missing)}")
    df = df[required].copy()
    if df.station_id.isna().any() or (df.station_id.str.strip() == "").any():
        raise ValueError("Missing station ID")
    df["time"] = timestamps(df.time, timezone)
    df[value] = pd.to_numeric(df[value], errors="raise") * scale
    for f in features:
        df[f] = pd.to_numeric(df[f], errors="raise").replace([np.inf, -np.inf], np.nan)
    df[value] = df[value].where(np.isfinite(df[value]) & (df[value] >= 0))
    return unique(df)


def unique(df):
    if df.duplicated(KEY).any():
        raise ValueError(
            "Duplicate station/time records; aggregate or resolve them explicitly."
        )
    return df.sort_values(KEY).reset_index(drop=True)


def align(sim, obs):
    """Retain all finite simulation rows, including those without observations."""
    joined = sim.merge(obs, on=KEY, how="outer", validate="one_to_one", indicator=True)
    audit = {
        "simulation_rows": len(sim),
        "observation_rows": len(obs),
        "matched_keys": int((joined._merge == "both").sum()),
        "simulation_only_keys": int((joined._merge == "left_only").sum()),
        "observation_only_keys": int((joined._merge == "right_only").sum()),
        "invalid_simulation": int(sim.sim.isna().sum()),
        "invalid_observation": int(obs.obs.isna().sum()),
    }
    result = joined.loc[joined.sim.notna()].drop(columns="_merge").copy()
    result["residual"] = result.obs - result.sim
    audit["valid_pairs"] = int(result.obs.notna().sum())
    if not len(result):
        raise ValueError("No valid simulation rows")
    return result.sort_values(["time", "station_id"]).reset_index(drop=True), audit


def expand_ioapi_paths(spec, base_dir: Path | None = None) -> list[Path]:
    """Expand a file path, glob pattern, or sequence of paths into sorted Paths."""
    items = list(spec) if isinstance(spec, (list, tuple)) else [spec]
    if not items:
        raise ValueError("No IOAPI input paths supplied")
    resolved: list[Path] = []
    for item in items:
        raw = str(item)
        p = Path(raw)
        if base_dir is not None and not p.is_absolute():
            p = base_dir / p
        if any(ch in p.name for ch in "*?[") and not p.exists():
            matches = sorted(p.parent.glob(p.name))
            if not matches:
                raise FileNotFoundError(f"No IOAPI files matched pattern: {item}")
            resolved.extend(m.resolve() for m in matches)
        else:
            resolved.append(p.resolve())
    return resolved


def _check_grid_attrs(g_attrs, d_attrs):
    for attr in GRID_ATTRS:
        if (
            attr in g_attrs
            and attr in d_attrs
            and not np.isclose(float(g_attrs[attr]), float(d_attrs[attr]))
        ):
            raise ValueError(f"Grid metadata mismatch: {attr}")


def _parse_tflag(d, timezone):
    tf = d["TFLAG"].transpose("TSTEP", "VAR", "DATE-TIME").values
    if tf.shape[2] != 2 or not np.all(tf == tf[:, :1, :]):
        raise ValueError("TFLAG is invalid or differs between variables")
    if not tf.shape[1] or not np.isfinite(tf).all() or (tf != np.floor(tf)).any():
        raise ValueError("Invalid TFLAG values")
    dates = [
        datetime.strptime(f"{int(day):07d}{int(clock):06d}", "%Y%j%H%M%S")
        for day, clock in tf[:, 0, :]
    ]
    if any(
        int(t.strftime("%Y%j")) != day or int(t.strftime("%H%M%S")) != clock
        for t, (day, clock) in zip(dates, tf[:, 0, :])
    ):
        raise ValueError("Invalid TFLAG date or time")
    return timestamps(dates, timezone)


def _extract_ioapi_series(
    xr,
    paths,
    g_attrs,
    lat_shape,
    rows_idx,
    cols_idx,
    variables,
    timezone,
    layer,
    allow_surface_fallback=False,
):
    r_da = xr.DataArray(rows_idx, dims="site")
    c_da = xr.DataArray(cols_idx, dims="site")
    chunks = []
    for p in paths:
        with xr.open_dataset(p, decode_times=False) as d:
            _check_grid_attrs(g_attrs, d.attrs)
            times = _parse_tflag(d, timezone)
            extracted = {}
            for var in variables:
                if var not in d:
                    raise ValueError(f"Variable {var!r} not found in {p}")
                a = d[var]
                if "LAY" in a.dims:
                    if allow_surface_fallback and a.sizes["LAY"] == 1:
                        a = a.isel(LAY=0, drop=True)
                    else:
                        a = a.isel(LAY=layer, drop=True)
                elif layer != 0 and not allow_surface_fallback:
                    raise ValueError("Variable has no LAY dimension")
                a = a.transpose("TSTEP", "ROW", "COL")
                if a.shape[1:] != lat_shape:
                    raise ValueError("Grid coordinates do not match CMAQ field")
                extracted[var] = (
                    a.isel(ROW=r_da, COL=c_da)
                    .transpose("site", "TSTEP")
                    .values.astype(float)
                )
            chunks.append((times, extracted))
    return chunks


def cmaq_grid(
    path,
    grid_path,
    station_path,
    variable,
    timezone,
    layer=0,
    scale=1.0,
    max_distance_km=None,
    *,
    extra_variables=(),
    met_path=None,
):
    """Extract surface/layer variables from one or more IOAPI TSTEP/LAY/ROW/COL files.

    Supports multi-file/glob concentration inputs and optional MCIP METCRO2D
    meteorological covariates (`met_path`) aligned on the same GRIDCRO2D cells.
    """
    try:
        import xarray as xr
    except ImportError as exc:
        raise ImportError("Install atomcorrect[netcdf] for IOAPI input") from exc
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError("Unit scale must be positive and finite")
    if not isinstance(layer, int) or layer < 0:
        raise ValueError("layer must be a non-negative integer")
    if max_distance_km is not None and (
        not np.isfinite(max_distance_km) or max_distance_km <= 0
    ):
        raise ValueError("max_distance_km must be positive and finite")
    extras = list(extra_variables)
    if len(set(extras)) != len(extras) or variable in extras:
        raise ValueError("Extra IOAPI variables must be distinct from target variable")

    sites = pd.read_csv(station_path, dtype={"station_id": "string"})
    if (
        sites.empty
        or sites.station_id.isna().any()
        or (sites.station_id.str.strip() == "").any()
        or sites.station_id.duplicated().any()
    ):
        raise ValueError("Stations must have unique nonempty station_id values")
    slat, slon = sites.lat.to_numpy(float), sites.lon.to_numpy(float)
    if not (
        np.isfinite(slat).all()
        and np.isfinite(slon).all()
        and (abs(slat) <= 90).all()
        and (abs(slon) <= 180).all()
    ):
        raise ValueError("Invalid station coordinates")

    conc_paths = expand_ioapi_paths(path)
    met_paths = expand_ioapi_paths(met_path) if met_path is not None else []

    with xr.open_dataset(grid_path, decode_times=False) as g:
        def surface(a):
            for dim in list(a.dims):
                if dim not in ("ROW", "COL"):
                    a = a.isel({dim: 0}, drop=True)
            return a.transpose("ROW", "COL").values

        lat, lon = surface(g["LAT"]), surface(g["LON"])
        g_attrs = dict(g.attrs)

    if (
        (abs(lat) > 90).any()
        or (abs(lon) > 180).any()
        or lat.shape != lon.shape
        or not np.isfinite(lat).all()
        or not np.isfinite(lon).all()
    ):
        raise ValueError("Grid coordinates do not match CMAQ field")

    # Vectorized nearest-grid search across all stations using Haversine BallTree.
    grid_rad = np.deg2rad(np.column_stack([lat.ravel(), lon.ravel()]))
    site_rad = np.deg2rad(np.column_stack([slat, slon]))
    dist_rad, flat_idx = BallTree(grid_rad, metric="haversine").query(site_rad, k=1)
    distances = dist_rad[:, 0] * EARTH_RADIUS_KM
    if max_distance_km is not None:
        bad = np.flatnonzero(distances > max_distance_km)
        if bad.size:
            idx0 = int(bad[0])
            raise ValueError(
                f"Station {sites.station_id.iloc[idx0]} exceeds maximum grid distance: "
                f"{distances[idx0]:.2f} km"
            )
    rows_idx, cols_idx = np.unravel_index(flat_idx[:, 0], lat.shape)

    # Determine which extra variables reside in concentration files vs met_path files.
    conc_extras, met_extras = [], []
    if extras:
        with xr.open_dataset(conc_paths[0], decode_times=False) as d0:
            conc_vars = set(d0.data_vars)
        met_vars = set()
        if met_paths:
            with xr.open_dataset(met_paths[0], decode_times=False) as m0:
                met_vars = set(m0.data_vars)
        for var in extras:
            if var in conc_vars:
                conc_extras.append(var)
            elif var in met_vars:
                met_extras.append(var)
            else:
                raise ValueError(
                    f"Feature {var!r} not found in IOAPI concentration or met_path files"
                )

    conc_chunks = _extract_ioapi_series(
        xr,
        conc_paths,
        g_attrs,
        lat.shape,
        rows_idx,
        cols_idx,
        [variable, *conc_extras],
        timezone,
        layer,
        allow_surface_fallback=False,
    )

    n_sites = len(sites)
    frames = []
    for times, extracted in conc_chunks:
        n_times = len(times)
        v = extracted[variable].reshape(-1) * scale
        v[~np.isfinite(v) | (v < 0)] = np.nan
        block = {
            "station_id": np.repeat(sites.station_id.to_numpy(), n_times),
            "time": np.tile(times, n_sites),
            "sim": v,
            "lon": np.repeat(slon, n_times),
            "grid_row": np.repeat(rows_idx, n_times),
            "grid_col": np.repeat(cols_idx, n_times),
            "grid_distance_km": np.repeat(distances, n_times),
        }
        for extra in conc_extras:
            fv = extracted[extra].reshape(-1)
            fv[~np.isfinite(fv)] = np.nan
            block[extra] = fv
        frames.append(pd.DataFrame(block))
    df = unique(pd.concat(frames, ignore_index=True))
    df["station_id"] = df["station_id"].astype("string")

    if met_extras:
        met_chunks = _extract_ioapi_series(
            xr,
            met_paths,
            g_attrs,
            lat.shape,
            rows_idx,
            cols_idx,
            met_extras,
            timezone,
            layer,
            allow_surface_fallback=True,
        )
        m_frames = []
        for times, extracted in met_chunks:
            n_times = len(times)
            m_block = {
                "station_id": np.repeat(sites.station_id.to_numpy(), n_times),
                "time": np.tile(times, n_sites),
            }
            for extra in met_extras:
                fv = extracted[extra].reshape(-1)
                fv[~np.isfinite(fv)] = np.nan
                m_block[extra] = fv
            m_frames.append(pd.DataFrame(m_block))
        met_df = unique(pd.concat(m_frames, ignore_index=True))
        met_df["station_id"] = met_df["station_id"].astype("string")
        df = df.merge(met_df, on=KEY, how="left", validate="one_to_one")
    return unique(df)
