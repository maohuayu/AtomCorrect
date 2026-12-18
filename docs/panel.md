# Comparing corrections at multiple stations

Use one row per station and hour on the same held-out sample. Pass actual UTC
timestamps so that a sampled hour includes all available sites together.

```python
from atomcorrect import paired_bootstrap

result = paired_bootstrap(
    df["obs"], df["sim"], df["corrected"],
    timestamps=df["time"], block_size=24, n_boot=1000, seed=42,
)
print(result["rmse_gain"], result["rmse_gain_low"], result["rmse_gain_high"])
```

Gains are raw error minus corrected error. The percentile interval describes
sampling variation for fixed predictions. It does not include model refitting
or guarantee performance at unseen stations. Observations are weighted by row.
Try 48 and 72 hours to assess sensitivity to persistent pollution episodes.

## Migration

- Supply timezone-aware hourly timestamps or naive UTC. Localize local clock
  values before calling. Missing triples are excluded. Interior gaps retain
  their duration. Blocks wrap around the end of the evaluation window.
- Without timestamps the unit is a finite row. Use this only for a single
  ordered, equally spaced series. The span must exceed the block length.
- Solar features use longitude in degrees east and local mean solar dates.
  Use Asia/Shanghai for Chinese civil weekends. Refit existing models that
  combine solar hours with weekend indicators before comparing predictions.

## 多站点数据

输入同一测试集的观测、原始模拟和订正浓度。北京时间需先标明时区，
例如使用 pd.to_datetime(df["time"]).dt.tz_localize("Asia/Shanghai") 处理无时区的北京时间。
传入 timestamps 后，24 表示连续 24 小时，同一小时的站点同步抽取。
不传时按有效行数分块，仅适用于等间隔、无缺测的单站序列。
正值表示误差下降。区间仅反映固定预测结果的抽样变异。
