import joblib
import numpy as np
import pandas as pd
import pytest
import yaml

import atomcorrect as ac


@pytest.mark.parametrize("features", [[], ["lon"]])
def test_solar_csv_roundtrip(tmp_path, features):
    t = pd.date_range("2023-01-01", periods=120, freq="h", tz="UTC")
    sim = pd.DataFrame(
        {"station_id": "007", "time": t, "sim": 20.0, "longitude": 113.0}
    )
    sim.to_csv(tmp_path / "sim.csv", index=False)
    sim[["station_id", "time"]].assign(obs=22 + np.sin(t.hour / 4)).to_csv(
        tmp_path / "obs.csv", index=False
    )
    cfg = tmp_path / "cfg.yml"
    cfg.write_text(
        yaml.safe_dump(
            {
                "simulation": {
                    "path": "sim.csv",
                    "timezone": "UTC",
                    "columns": {"longitude": "lon"},
                },
                "observation": {"path": "obs.csv", "timezone": "UTC"},
                "features": features,
                "time_encoding": "solar",
                "model": "linear",
                "output": "out",
            }
        )
    )
    ac.run(cfg)
    model = tmp_path / "out/model.joblib"
    bundle = joblib.load(model)
    assert bundle["features"] == features
    expected = ac.predict_frame(bundle, sim.rename(columns={"longitude": "lon"}))
    actual = ac.predict_csv(model, tmp_path / "sim.csv")
    np.testing.assert_allclose(actual.corrected, expected.corrected)
    sim.drop(columns="longitude").to_csv(tmp_path / "missing.csv", index=False)
    with pytest.raises(ValueError, match="lon"):
        ac.predict_csv(model, tmp_path / "missing.csv")
