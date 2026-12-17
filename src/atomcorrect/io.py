"""Station-hour input and CMAQ IOAPI nearest-grid extraction."""

from datetime import datetime

import numpy as np
import pandas as pd

KEY = ["station_id", "time"]


def timestamps(values, timezone):
    """Interpret naive timestamps in an explicit timezone, normalize to UTC."""
    if not timezone:
        raise ValueError("A source timezone is required (e.g. UTC or Asia/Shanghai).")
    result = []
    for value in values:
        t = pd.Timestamp(value)
        if pd.isna(t):
            raise ValueError("Missing timestamp")
        if t.tzinfo is None:
            t = t.tz_localize(timezone, ambiguous="raise", nonexistent="raise")
        result.append(t.tz_convert("UTC"))
    return pd.DatetimeIndex(result)


def station_csv(path, value, timezone, scale=1.0, columns=None, features=()):
    if not np.isfinite(scale) or scale <= 0:
        raise ValueError("Unit scale must be positive and finite")
    # Mapping is source column -> standard column; retain leading zero station IDs.
    columns = columns or {}
    station_col = next(
        (k for k, v in columns.items() if v == "station_id"), "station_id"
    )
    df = pd.read_csv(path, dtype={station_col: "string"}).rename(columns=columns)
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


def cmaq_grid(
    path,
    grid_path,
    station_path,
    variable,
    timezone,
    layer=0,
    scale=1.0,
    max_distance_km=None,
):
    """Extract a surface variable from IOAPI TSTEP/LAY/ROW/COL files.

    GRIDCRO2D must contain matching LAT/LON on ROW/COL. TFLAG is YYYYDDD, HHMMSS.
    The user must verify the grid identity and concentration units.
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
    with (
        xr.open_dataset(grid_path, decode_times=False) as g,
        xr.open_dataset(path, decode_times=False) as d,
    ):

        def surface(a):
            for dim in list(a.dims):
                if dim not in ("ROW", "COL"):
                    a = a.isel({dim: 0}, drop=True)
            return a.transpose("ROW", "COL").values

        lat, lon = surface(g["LAT"]), surface(g["LON"])
        for attr in (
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
        ):
            if (
                attr in g.attrs
                and attr in d.attrs
                and not np.isclose(float(g.attrs[attr]), float(d.attrs[attr]))
            ):
                raise ValueError(f"Grid metadata mismatch: {attr}")
        a = d[variable]
        if "LAY" in a.dims:
            a = a.isel(LAY=layer, drop=True)
        elif layer != 0:
            raise ValueError("Variable has no LAY dimension")
        a = a.transpose("TSTEP", "ROW", "COL")
        if (
            (abs(lat) > 90).any()
            or (abs(lon) > 180).any()
            or lat.shape != lon.shape
            or lat.shape != a.shape[1:]
            or not np.isfinite(lat).all()
            or not np.isfinite(lon).all()
        ):
            raise ValueError("Grid coordinates do not match CMAQ field")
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
        times = timestamps(dates, timezone)
        result = []
        for sid, la, lo in zip(sites.station_id, slat, slon):
            p, q = np.deg2rad(la), np.deg2rad(lat)
            h = (
                np.sin((q - p) / 2) ** 2
                + np.cos(p) * np.cos(q) * np.sin(np.deg2rad(lon - lo) / 2) ** 2
            )
            r, c = np.unravel_index(np.argmin(h), h.shape)
            distance = 6371.0088 * 2 * np.arcsin(np.sqrt(np.clip(h[r, c], 0, 1)))
            if max_distance_km is not None and distance > max_distance_km:
                raise ValueError(
                    f"Station {sid} exceeds maximum grid distance: {distance:.2f} km"
                )
            v = a.isel(ROW=r, COL=c).values.astype(float) * scale
            v[~np.isfinite(v) | (v < 0)] = np.nan
            result.append(
                pd.DataFrame(
                    {
                        "station_id": sid,
                        "time": times,
                        "sim": v,
                        "grid_row": r,
                        "grid_col": c,
                        "grid_distance_km": distance,
                    }
                )
            )
    return unique(pd.concat(result, ignore_index=True))
