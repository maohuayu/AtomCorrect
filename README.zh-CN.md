[![AtomCorrect — Atmospheric Model Correction Toolkit](docs/assets/breeze.gif)](docs/assets/logo.png)

[![PyPI](https://img.shields.io/pypi/v/atomcorrect?style=flat-square&labelColor=336584&color=137d79)](https://pypi.org/project/atomcorrect/)
[![Python](https://img.shields.io/badge/python-3.10%2B-137d79?style=flat-square&labelColor=336584&color=137d79)](pyproject.toml)
[![Tests](https://img.shields.io/github/actions/workflow/status/maohuayu/AtomCorrect/ci.yml?style=flat-square&labelColor=336584&color=137d79)](https://github.com/maohuayu/AtomCorrect/actions/workflows/ci.yml)
[![Coverage](https://img.shields.io/badge/coverage%20%400dec4bf-93%25-168575?style=flat-square&labelColor=336584&color=137d79)](https://github.com/maohuayu/AtomCorrect/actions/runs/50039509944/job/154257706685)
[![Downloads](https://img.shields.io/pypi/dm/atomcorrect?style=flat-square&labelColor=336584&color=137d79)](https://pypistats.org/packages/atomcorrect)
[![MIT](https://img.shields.io/github/license/maohuayu/AtomCorrect?style=flat-square&labelColor=336584&color=137d79)](LICENSE)

[English](README.md) · [Quickstart](docs/quickstart.md) · [Notebook](examples/tutorial.ipynb) · [API](docs/api.md) · [Gallery](docs/tutorials.md) · [科研绘图](docs/plotting.md)

# AtomCorrect · v0.3.0 开发版

AtomCorrect 将大气数值模式输出与站点观测对齐，学习残差，并用独立时段或站点检验订正效果。一个 YAML 文件记录实验设置。

![合成 PM₂.₅ 逐小时订正过程](docs/assets/daylight.gif)

合成示例 · 001 站，1 月 25–27 日。橙线为线性订正结果。查看[四种方法对比](docs/assets/overview.png)

<picture>
  <img width="100%" alt="数据对齐、独立验证、残差订正、区间校准、科研绘图与诊断报告" src="docs/assets/features-zh-light.svg">
</picture>

时区错位可能表现为模式偏差。分别删除缺测记录也可能让两组指标失去可比性。AtomCorrect 记录未匹配的键，保留站点编号前导零，并用相同样本比较订正前后的误差。

## 按研究问题选择命令

| 研究问题 | 命令 | 优先查看 |
|---|---|---|
| 我的数据能否正确配对？ | `run` | `alignment_audit.json` 中的未匹配记录和有效样本数 |
| 同一批样本上哪种方法误差更小？ | `compare` | `leaderboard.csv` 与 `comparison.png` |
| 换一个月或换一批站点，订正还有效吗？ | `cv` | `fold_metrics.csv` 与 `fold_audit.csv` |
| 哪些污染过程的峰值时间偏差最大？ | `report` | [EPA 诊断报告](docs/assets/EQUATES_spatial_report.pdf) |
| 新模拟值没有同期观测，如何订正？ | `predict` | 使用已训练的模型生成预测 CSV |

**如何读排行榜**　`compare` 默认比较原始模拟、均值偏差订正、线性回归和随机森林。每种模型使用相同的训练和测试记录。原始模拟始终保留，便于判断订正是否有收益。`rmse_gain` 等于原始 RMSE 减去订正后 RMSE，正值表示误差下降。选模型时还要检查 MAE 和平均偏差（MB），并另留独立样本做最终评价。

## 运行示例

在仓库根目录用 Python 3.10+ 安装开发版。已发布的 [v0.2.0](https://github.com/maohuayu/AtomCorrect/releases/tag/v0.2.0) 不含以下新命令。

```bash
python -m pip install -e .
atomcorrect demo --output demo
atomcorrect compare demo/config.yaml --models linear mean_bias --output ranking
atomcorrect cv demo/config.yaml --strategy joint --folds 3 --gap-hours 24 --output joint
```

打开 `demo/results/report.html` 查看示例，或查看 `demo/comparison/leaderboard.csv` 和 `comparison.png`。排行榜按合并测试样本的 RMSE 排序。交叉验证支持滚动时间、分站留出和时空联合验证。每次使用新目录。[切分规则与缓冲区](docs/quickstart.md#cross-validation)

### 训练与独立推理

```bash
python examples/generate_demo.py
atomcorrect run examples/config.yaml
```

打开 `examples/results/report.html`。再次运行需更换输出目录。生成器会覆盖两个示例 CSV 文件。对新模拟数据推理时，保持训练时的单位和特征，仅加载自己信任的模型。

```bash
atomcorrect predict examples/results/model.joblib examples/simulation.csv predictions.csv --timezone UTC
```

## 使用自己的站点数据

假设模拟文件使用 UTC，监测文件使用北京时间。下面两行数据表示同一站点的同一小时。示例数值取自合成数据并已四舍五入。实际训练需提供覆盖训练、校准和测试时段的完整序列。

**`simulation.csv`**

```csv
station_id,time,sim,temperature
001,2023-01-01 00:00:00,33.22,15.0
```

**`observations.csv`**

```csv
station_id,time,obs
001,2023-01-01 08:00:00,44.85
```

这条记录的残差为 **44.85 − 33.22 = +11.63 µg/m³**，即模拟偏低。训练时模型学习残差，预测时将估计的残差加回模拟值，最低取零。评价表中的 MB 按预测减观测计算，符号方向相反。

把以下内容保存为同目录下的 `station.yaml`。若没有气温列，删除 `features` 行。也可以把配置放入上面生成的 `demo/` 目录，用完整示例数据试跑。

```yaml
simulation: {path: simulation.csv, timezone: UTC}
observation: {path: observations.csv, timezone: Asia/Shanghai}
features: [temperature]
model: linear
split: {train_fraction: 0.6, calibration_fraction: 0.2}
unit: ug/m3
output: station_results
```

```bash
atomcorrect run station.yaml
```

从配置所在目录运行。先检查 `station_results/alignment_audit.json`，再打开 `station_results/report.html`。若配对数偏低，先核对时区、站点编号前导零和重复记录。

## 一键科研报告

对已有实验运行以下命令，无需重新训练。报告包含站点偏差、污染过程、峰值时间偏移及区间覆盖率，支持 PDF、HTML、Excel、CSV、SVG 和 PNG。

[诊断方法](docs/diagnostics.md) · [查看 EPA 实测案例报告](docs/assets/EQUATES_spatial_report.pdf)

```bash
atomcorrect report examples/results --output review
```

## 真实数据基准测试 · EPA EQUATES

2019 年第一季度，美国加州 76 个站点共 146,032 个有效站点小时。线性订正在空间留出测试中将 RMSE 从 7.67 降至 7.40 µg/m³，但在跨月测试中从 4.88 升至 5.32 µg/m³。三个场景使用不同的测试样本。

[实验设计与结果](docs/equates.md) · [数据来源与复现](examples/equates/README.md)

![California CMAQ and AQS benchmark](docs/assets/equates.png)

```bash
python examples/equates/benchmark.py --output examples/results_equates
```

## 订正效果能跨站点、跨时段保持吗？

下面沿用同一批加州数据，改用多折验证。时间验证按先后顺序逐步扩大训练集，在测试前留出 24 小时间隔。空间验证将站点分为三组，并剔除距测试站 10 km 以内的训练站。联合验证把三组站点与三个时间窗口交叉，每折训练都排除测试站的全部历史。

| 验证方式 | 折数 | 有效测试样本 | RMSE 原始 → 线性 | MAE 原始 → 线性 |
|---|---:|---:|---:|---:|
| 滚动时间 | 3 | 110,277 | 5.95 → 5.75 | 3.52 → 3.78 |
| 空间留站 | 3 | 146,032 | 6.58 → 6.26 | 3.80 → 3.73 |
| 时空联合 | 9 | 110,277 | 5.95 → 5.78 | 3.52 → 3.80 |

单位为 µg/m³。表中指标由各折测试样本合并计算。空间验证包含更早的日期，宜在同一行内比较订正前后结果。

![加州九折联合验证中线性订正引起的 RMSE 和 MAE 变化](docs/assets/joint-errors.png)

每格表示**线性订正误差减去原始误差**，青绿色表示改善，橙色表示误差增大。第一时段三组站点的 RMSE 均下降，第二时段却全部上升。虽然合并后的 RMSE 降低，9 折中有 8 折的 MAE 上升。若关心典型小时的误差，单看 RMSE 排名会漏掉这个变化。

在仓库根目录运行以下命令可复现表中结果。热力图对应 `epa_cv/joint/fold_metrics.csv`。

```bash
python examples/equates/cross_validation.py --output epa_cv
```

## 合成 PM₂.₅ 案例

4 个虚拟站点，连续 30 天，随机种子 42。按时间以 60/20/20 划分训练、校准和测试集，测试集有 563 个有效站点小时对。合成公式加入线性偏差和噪声，对线性回归有利。结果不能代表真实 CMAQ 订正能力。

| 方法 | RMSE (µg/m³) | MAE (µg/m³) | MB (µg/m³) |
|---|---:|---:|---:|
| 原始模拟 | 20.96 | 18.23 | −17.83 |
| 均值偏差 | 11.02 | 8.99 | 0.24 |
| 线性回归 | 7.33 | 5.74 | 0.11 |
| 随机森林 | 7.58 | 5.91 | 0.07 |

线性模型的 90% 预测区间覆盖 497/563 个观测值（88.28%），平均宽度为 22.43 µg/m³。时空相关和分布变化可能降低覆盖率。

执行 `python examples/benchmark.py` 重绘静态概览和全部 8 张科研图。查看[数据生成代码](examples/generate_demo.py)、[配置](examples/config.yaml)、[指标](docs/assets/benchmark.csv)和[污染过程分析](docs/tutorials.md)。

## 大气环境科研绘图

[12 种绘图方法与完整示例](docs/plotting.md)涵盖泰勒图、目标图、污染日历、逐小时偏差、残差自相关及风向风速极坐标图。点击图片查看原图。空间分布图采用独立生成的合成场。

| 合成数据 · 诊断图 | 合成数据 · 对比图 |
|:---:|:---:|
| [![逐小时浓度](docs/assets/series.png)](docs/assets/series.png)<br>逐小时浓度 | [![观测与预测](docs/assets/density.png)](docs/assets/density.png)<br>观测与预测 |
| [![区间校准](docs/assets/calibration.png)](docs/assets/calibration.png)<br>区间校准 | [![模型表现](docs/assets/skill.png)](docs/assets/skill.png)<br>模型表现 |
| [![时间变化](docs/assets/cycles.png)](docs/assets/cycles.png)<br>时间变化 | [![空间分布](docs/assets/field.png)](docs/assets/field.png)<br>空间分布 |


## 从分散脚本到可复现实验

| 手动处理环节 | AtomCorrect 提供的记录 |
|---|---|
| 核对时区与站点 | UTC 对齐、重复键检查、未匹配数量 |
| 为每个算法重写筛选条件 | 时间、空间或时空联合切分及排除记录 |
| 重算指标和绘图 | 站点、季节、浓度和污染过程的配对评价 |
| 追溯历史实验 | 输入哈希、依赖版本、YAML、模型与校准器 |

<picture>
  <img width="100%" alt="配对数据、划分样本、拟合残差、评估订正" src="docs/assets/workflow-zh-light.svg">
</picture>

- **输入**　站点 CSV 需提供 station_id、time 及 sim 或 obs。安装 netcdf 扩展可读取 [CMAQ IOAPI](examples/config_ioapi.yaml) 并提取最近网格。
- **模型**　均值偏差、线性回归、随机森林、可选 XGBoost 和可克隆的 scikit-learn 回归器。学习观测减模拟的残差，加回模拟值后以零为下限。
- **评价**　RMSE、MAE、MB（预测减观测）、NMB、Pearson r、R²、区间覆盖率、宽度和覆盖率偏差。详见[流程和假设](docs/guide.md)。
- **边界**　污染过程按观测日均值回顾性识别。需自行核实预报时可用特征、单位和网格。单次留出评价不能证明因果机制或保证各子组覆盖率。

## 参与和引用

后续优先补充跨季节验证、重复空间验证和相关误差校准。引用时请注明 AtomCorrect contributors、实际版本或提交号及仓库地址。

[Roadmap](ROADMAP.md) · [Contributing](CONTRIBUTING.md) · [Citation](docs/citation.md) · [CITATION.cff](CITATION.cff) · [Changes](CHANGELOG.md) · [Security](SECURITY.md)
