"""Optional source rebuild. The benchmark itself runs offline."""

import argparse
import gzip
import hashlib
import io
import json
import shutil
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
URL = "https://cmas-equates.s3.amazonaws.com/equates-site-compare/2019/{month}/AQS_Hourly_CMAQv532_12US1_2019.csv"
KEY = ["station_id", "time"]


def checksum(path):
    h = hashlib.sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(2**20), b""):
            h.update(block)
    return h.hexdigest()


def extract(path, month):
    """Filter the state by the two-digit AQS prefix before parsing the CSV."""
    with path.open("rb") as src:
        for _ in range(5):
            next(src)
        header = next(src)
        content = header + b"".join(row for row in src if row.startswith(b"06"))
    fields = {
        "SiteId": "station_id",
        "Time On": "time",
        "PM25_TOT_mod": "sim",
        "PM25_TOT_ob": "obs",
        "Row": "row",
        "Column": "col",
        "Latitude": "lat",
        "Longitude": "lon",
    }
    f = pd.read_csv(
        io.BytesIO(content), usecols=list(fields), dtype={"SiteId": str}
    ).rename(columns=fields)
    if not f.station_id.str.fullmatch("06[0-9]{7}").all():
        raise ValueError("Unexpected station ID")
    f["time"] = (
        pd.to_datetime(f.time, format="%m/%d/%Y %H:%M")
        .dt.tz_localize("Etc/GMT+8")
        .dt.tz_convert("UTC")
    )
    if f.empty or not (f.time.dt.strftime("%Y-%m") == "2019-" + month).all():
        raise ValueError("Unexpected month in UTC")
    good = np.isfinite(f[["obs", "sim"]]).all(axis=1) & (f.obs >= 0) & (f.sim >= 0)
    valid = f[good]
    groups = valid.groupby(KEY, sort=True)
    if (groups[["sim", "row", "col", "lat", "lon"]].nunique() != 1).any().any():
        raise ValueError("Conflicting model values or coordinates")
    out = groups.agg(
        obs=("obs", "mean"),
        sim=("sim", "first"),
        row=("row", "first"),
        col=("col", "first"),
        lat=("lat", "first"),
        lon=("lon", "first"),
        monitors=("obs", "size"),
    ).reset_index()
    audit = {
        "source_rows_ca": len(f),
        "missing_obs": int((f.obs == -999).sum()),
        "other_negative_obs": int(((f.obs < 0) & (f.obs != -999)).sum()),
        "valid_monitor_pairs": len(valid),
        "pairs": len(out),
        "sites": out.station_id.nunique(),
    }
    return out, audit


def rebuild(cache, folder):
    cache.mkdir(exist_ok=True, parents=True)
    folder.mkdir(exist_ok=True, parents=True)
    manifest = {}
    reference = HERE / "data/manifest.json"
    expected = json.loads(reference.read_text()) if reference.exists() else {}
    for month in ("01", "02", "03"):
        url = URL.format(month=month)
        path = cache / f"{month}.csv"
        if not path.exists():
            tmp = path.with_suffix(".part")
            with urlopen(url, timeout=120) as src, tmp.open("wb") as dest:
                shutil.copyfileobj(src, dest)
            tmp.replace(path)
        digest = checksum(path)
        if expected and digest != expected[month]["source_sha256"]:
            raise ValueError(f"Upstream file mismatch: {month}")
        data, meta = extract(path, month)
        csv = data.to_csv(
            index=False, float_format="%.8g", lineterminator="\n"
        ).encode()
        out = folder / f"{month}.csv.gz"
        with (
            out.open("wb") as raw,
            gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as dst,
        ):
            dst.write(csv)
        manifest[month] = {
            **meta,
            "url": url,
            "source_sha256": digest,
            "csv_sha256": hashlib.sha256(csv).hexdigest(),
        }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--cache", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    rebuild(args.cache, args.output)
