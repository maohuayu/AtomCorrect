[![AtomCorrect — Atmospheric Model Correction Toolkit](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/atmosphere.svg)](#desktop)

[![PyPI](https://img.shields.io/pypi/v/atomcorrect?style=flat-square&labelColor=26283F&color=6747EC)](https://pypi.org/project/atomcorrect/)
[![Python](https://img.shields.io/badge/python-3.10%2B-6747EC?style=flat-square&labelColor=26283F&color=6747EC)](https://github.com/maohuayu/AtomCorrect/blob/main/pyproject.toml)
[![Tests](https://img.shields.io/github/actions/workflow/status/maohuayu/AtomCorrect/ci.yml?style=flat-square&label=tests&labelColor=26283F)](https://github.com/maohuayu/AtomCorrect/actions/workflows/ci.yml)
[![Documentation](https://img.shields.io/github/actions/workflow/status/maohuayu/AtomCorrect/docs.yml?style=flat-square&label=docs&labelColor=26283F)](https://github.com/maohuayu/AtomCorrect/actions/workflows/docs.yml)
[![Downloads](https://img.shields.io/pypi/dm/atomcorrect?style=flat-square&labelColor=26283F&color=6747EC)](https://pypistats.org/packages/atomcorrect)
[![MIT](https://img.shields.io/github/license/maohuayu/AtomCorrect?style=flat-square&labelColor=26283F&color=6747EC)](https://github.com/maohuayu/AtomCorrect/blob/main/LICENSE)

[English](https://github.com/maohuayu/AtomCorrect/blob/main/README.md) · [快速入门](https://github.com/maohuayu/AtomCorrect/blob/main/docs/quickstart.md) · [Notebook](https://github.com/maohuayu/AtomCorrect/blob/main/examples/tutorial.ipynb) · [API](https://github.com/maohuayu/AtomCorrect/blob/main/docs/api.md) · [示例图集](https://github.com/maohuayu/AtomCorrect/blob/main/docs/tutorials.md) · [科研绘图](https://github.com/maohuayu/AtomCorrect/blob/main/docs/plotting.md)

# AtomCorrect

**[下载新版图形界面](https://github.com/maohuayu/AtomCorrect/archive/refs/heads/main.zip)** · [正式版 v0.5.0](https://pypi.org/project/atomcorrect/0.5.0/) · [查看版本记录](https://github.com/maohuayu/AtomCorrect/blob/main/CHANGELOG.md)

[图形界面](#desktop) · [快速运行](#quick-demo) · [模型对比](#model-guide) · [站点数据](#station-data) · [CMAQ 网格](#grid-data) · [报告解读](#read-report) · [验证设计](#cv-guide) · [站点与日变化](#site-results) · [预测区间](#interval-guide) · [文件速查](#output-guide)

AtomCorrect 将大气数值模式输出与站点观测对齐，学习残差，并用独立时段或站点检验订正效果。一个 YAML 文件记录实验设置。

![合成 PM₂.₅ 逐小时订正过程](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/hourly-zh.svg)

合成示例 · 001 站，1 月 25–27 日。紫线为线性订正结果，青绿色为观测值，橙色为原始模拟值。1 月 27 日 10 时（UTC）缺少观测，曲线在该处断开。查看[四种方法对比](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/overview.png)

<picture>
  <img width="100%" alt="数据对齐、独立验证、残差订正、区间校准、科研绘图与诊断报告" src="https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/features-zh.svg">
</picture>

时区错位可能表现为模式偏差。分别删除缺测记录也可能让两组指标失去可比性。AtomCorrect 记录未匹配的键，保留站点编号前导零，并用相同样本比较订正前后的误差。

<a id="desktop"></a>

## AtomCorrect Desktop · 中文图形界面

[![站点订正界面实测，展示变量选择、模型参数与逐小时曲线](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/desktop-interactive.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/desktop-interactive.png)

*截图使用合成数据，随机森林设为 150 棵树，附加变量为气温、风速和气压。点击图片可放大。*

上方指标基于全部站点的测试样本。切换站点只改变时间序列，悬停可查看 UTC 时间、浓度和预测区间。曲线最多预览前 200 个站点，每站最近 720 条记录，下载文件保留全部测试数据。

**运行截图中的版本**　请在新的 Python 3.10+ 环境中安装主分支源码。PyPI v0.5.0 未包含新版调参面板和交互曲线。下载结果后按 Ctrl+C 停止服务。

```bash
python -m pip install "https://github.com/maohuayu/AtomCorrect/archive/refs/heads/main.zip"
atomcorrect-desktop
```

Windows 用户可[下载源码](https://github.com/maohuayu/AtomCorrect/archive/refs/heads/main.zip)，解压后双击 `Start-AtomCorrect.cmd`。首次启动需要 Python 3.10+ 和网络连接。点击**运行订正**即可体验合成示例，也可以导入模拟和观测两份 CSV，在本机完成订正。

### 选择输入变量和模型参数

选择**导入站点 CSV**，勾选模拟表中预测时可用的数值列。不勾选时，回归模型默认使用模拟值和小时周期。平均偏差订正只计算训练期平均残差。

| 模型类型 | 可选方法 | 可调参数示例 |
|---|---|---|
| 线性与稳健回归 | 线性回归、岭回归、弹性网络、Huber 回归、分位数回归 | 截距、正则化强度、分位数 |
| 决策树与集成 | 决策树、随机森林、极端随机树 | 树深、树数量、叶节点最少样本数 |
| 提升树 | 梯度提升树、直方图梯度提升、XGBoost | 学习率、迭代次数、树深 |
| 支持向量回归 | SVR | 惩罚系数、容许误差 |
| 神经网络 | 多层感知机 | 单隐层神经元数、初始学习率、迭代次数 |
| 统计基线 | 平均偏差 | 无需调参 |

切换模型或点击**恢复默认值**会重置参数。结果包的 `config.yaml` 记录本次变量和参数。请用单独的验证期调参，保留最终测试期做独立评价。

XGBoost 需要额外安装。使用 Windows 启动脚本时，首次运行后可在项目目录执行 `.desktop-env\Scripts\python.exe -m pip install xgboost`，再重启界面。

## 按研究问题选择命令

| 研究问题 | 命令 | 优先查看 |
|---|---|---|
| 我的数据能否正确配对？ | `run` | `alignment_audit.json` 中的未匹配记录和有效样本数 |
| 同一批样本上哪种方法误差更小？ | `compare` | `leaderboard.csv` 与 `comparison.png` |
| 换一个月或换一批站点，订正还有效吗？ | `cv` | `fold_metrics.csv` 与 `fold_audit.csv` |
| 哪些污染过程的峰值时间偏差最大？ | `report` | [EPA 诊断报告](https://github.com/maohuayu/AtomCorrect/blob/main/docs/assets/EQUATES_spatial_report.pdf) |
| 新模拟值没有同期观测，如何订正？ | `predict` | 使用已训练的模型生成预测 CSV |

**如何读排行榜**　`compare` 默认比较原始模拟、均值偏差订正、线性回归和随机森林。每种模型使用相同的训练和测试记录。原始模拟始终保留，便于判断订正是否有收益。`rmse_gain` 等于原始 RMSE 减去订正后 RMSE，正值表示误差下降。选模型时还要检查 MAE 和平均偏差（MB），并另留独立样本做最终评价。

<a id="quick-demo"></a>

## 运行示例

以下命令演示 PyPI 正式版。已安装主分支源码的用户可跳过第一行，避免切换版本。

```bash
python -m pip install atomcorrect==0.5.0
atomcorrect demo --output demo
atomcorrect compare demo/config.yaml --models linear mean_bias --output ranking
atomcorrect cv demo/config.yaml --strategy joint --folds 3 --gap-hours 24 --output joint
```

打开 `demo/results/report.html` 查看示例，或查看 `demo/comparison/` 与 `./ranking/` 下的 `leaderboard.csv`（含 `rmse_gain`、`mae_gain` 与受益站点占比 `sites_improved_pct`）和 `comparison.png`。排行榜按合并测试样本的 RMSE 排序。交叉验证支持滚动时间、分站/分网格留出和时空联合验证。每次使用新目录。[切分规则与缓冲区](https://github.com/maohuayu/AtomCorrect/blob/main/docs/quickstart.md#cross-validation)

<a id="model-guide"></a>

### 缺测的小时去哪了？

离线示例包含 4 个站点、连续 30 天，共有 2,880 条模拟记录，观测文件只有 2,815 条。AtomCorrect 在时间轴上保留了 65 条只有模拟值的记录。一个小时可以有订正结果，但缺少观测时不参与误差计算。

| UTC 时段 | 用途 | 模拟记录 | 有效配对 | 未配对 |
|---|---|---:|---:|---:|
| 1 月 1–18 日 | 拟合残差 | 1,728 | 1,697 | 31 |
| 1 月 19–24 日 | 校准区间 | 576 | 555 | 21 |
| 1 月 25–30 日 | 独立测试 | 576 | 563 | 13 |

可以对照 `demo/results/alignment_audit.json` 和 `split_audit.csv` 核查这些数字。测试预测文件有 576 行，下面四种方法的误差都只用有观测的 563 行计算。

### 在同一批小时上比较模型

![合成数据上四种方法的 RMSE 排名](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/comparison-zh.svg)

均值偏差订正给所有小时加上同一个偏移量。线性回归还能根据模拟浓度、气温和时刻调整订正幅度。示例数据本身包含线性关系，因此线性回归略优于随机森林的结果不能直接推广到其他排放情景或季节。

| 方法 | 想验证的问题 | 重点检查 |
|---|---|---|
| 原始模拟 | 不做订正时误差有多大？ | 偏差方向、峰值时刻 |
| 均值偏差 | 整体平移能否解决主要偏差？ | 高浓度段是否仍被低估 |
| 线性回归 | 订正幅度是否随输入近似线性变化？ | 输入超出训练范围时的表现 |
| 随机森林 | 非线性关系能否带来额外收益？ | 未见站点和少见污染过程 |
| XGBoost（可选） | 提升树是否优于现有基线？ | 相同调参条件下各折的收益 |

如需加入 XGBoost，在仓库根目录安装可选依赖，并列出全部待比较的模型。程序会自动保留原始模拟。

```bash
python -m pip install -e ".[xgboost]"
atomcorrect compare demo/config.yaml --models mean_bias linear random_forest xgboost --output extended
```

### 训练与独立推理

```bash
python examples/generate_demo.py
atomcorrect run examples/config.yaml
```

打开 `examples/results/report.html`。再次运行需更换输出目录。生成器会覆盖两个示例 CSV 文件。对新模拟数据推理时，保持训练时的单位和特征，仅加载自己信任的模型。

```bash
atomcorrect predict examples/results/model.joblib examples/simulation.csv predictions.csv --timezone UTC
```

<a id="station-data"></a>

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

<a id="grid-data"></a>

### 直接读取 CMAQ 网格输出

使用 [IOAPI 配置模板](https://github.com/maohuayu/AtomCorrect/blob/main/examples/config_ioapi.yaml) 时，以下三个文件共同生成站点模拟序列。实测浓度仍从观测 CSV 中读取。

| 输入 | 所需信息 | 运行前检查 |
|---|---|---|
| CMAQ 浓度文件 | 目标变量、垂直层和 TFLAG | 变量是否对应目标质量浓度，单位是否一致 |
| MCIP GRIDCRO2D | LAT 和 LON | 网格和模拟区域是否与浓度文件一致 |
| 站点 CSV | station_id、lat、lon | 编号保留前导零，经纬度使用十进制度 |

模板默认读取第 0 层，站点到最近网格中心的距离上限为 10 km。请按实际文件替换示例变量名和路径。若站点超出距离上限，程序会停止提取，建议先核对站点坐标和模拟区域。

```bash
python -m pip install -e ".[netcdf]"
atomcorrect run examples/config_ioapi.yaml
```

以上命令需要自备网格文件和观测数据。配置中的相对路径以 YAML 所在目录为起点。若要把气温、湿度等额外特征用于训练，先整理成站点 CSV。

## 一键科研报告

对已有实验运行以下命令，无需重新训练。报告包含站点偏差、污染过程、峰值时间偏移及区间覆盖率，支持 PDF、HTML、Excel、CSV、SVG 和 PNG。

[诊断方法](https://github.com/maohuayu/AtomCorrect/blob/main/docs/diagnostics.md) · [查看 EPA 实测案例报告](https://github.com/maohuayu/AtomCorrect/blob/main/docs/assets/EQUATES_spatial_report.pdf)

```bash
atomcorrect report examples/results --output review
```

要复现下方合成报告，运行 `atomcorrect report demo/results --output demo_review`。

<a id="read-report"></a>

### 诊断报告如何阅读

以下四页来自合成示例，点击图片可放大。上方链接中的 EPA 报告使用另一套真实数据。

| 整体表现 | 区间覆盖率 |
|:---:|:---:|
| [![配对评价与残差自相关](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/report-overview.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/report-overview.png) | [![不同观测浓度下的偏差和覆盖率](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/report-coverage.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/report-coverage.png) |
| **污染过程识别** | **峰值时刻与过程分段** |
| [![污染日识别及逐小时峰值](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/report-episodes.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/report-episodes.png) | [![峰值时间及峰前峰后误差](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/report-phases.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/report-phases.png) |

### 峰值浓度更接近了，峰值时间呢？

合成示例将每日有效配对不少于 20 小时、观测日均浓度达到 75 µg/m³ 的日期标为高污染日，同站连续高污染日组成一次过程。这是示例设置。报告图展示观测峰值最高的 004 站，下面另取 **001 站**，看订正后仍然存在的时间偏差。

| 1 月 26–27 日，按当地时间共 47 个有效小时 | 原始模拟 | 线性订正 |
|---|---:|---:|
| 预测峰值（µg/m³） | 110.84 | 146.52 |
| 相对观测峰值 150.53 µg/m³ 的偏差 | −39.69 | −4.00 |
| 峰值滞后时间 | +1 h | +1 h |
| 过程 RMSE（µg/m³） | 26.93 | 6.86 |

订正前后，预测峰值都比观测晚一小时。峰值偏差比较两条曲线各自的最大值，允许发生在不同时刻。如果要看观测达到峰值那一小时的误差，应查 `phases.csv` 的峰值阶段。001 站在该小时的原始误差为 −41.81 µg/m³。

## 真实数据基准测试 · EPA EQUATES

2019 年第一季度，美国加州 76 个站点共 146,032 个有效站点小时。线性订正在空间留出测试中将 RMSE 从 7.67 降至 7.40 µg/m³，但在跨月测试中从 4.88 升至 5.32 µg/m³。三个场景使用不同的测试样本。

[实验设计与结果](https://github.com/maohuayu/AtomCorrect/blob/main/docs/equates.md) · [数据来源与复现](https://github.com/maohuayu/AtomCorrect/blob/main/examples/equates/README.md)

![California CMAQ and AQS benchmark](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/equates.png)

```bash
python examples/equates/benchmark.py --output examples/results_equates
```

<a id="cv-guide"></a>

## 交叉验证如何切分数据

![时间、空间和联合验证的训练集与测试集示意](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/cv-design.png)

A–C 代表三组站点，T0–T3 代表先后四个时段。每幅图展示其中一折，暂未加入额外的时间间隔或空间缓冲区。绿色为训练集，橙色为测试集，灰色为该折排除的记录。

| 验证方式 | 对应的应用问题 | 训练时允许使用的数据 |
|---|---|---|
| 滚动时间 | 相同监测网络能否预测后续时段？ | 所有站点的历史记录 |
| 空间留站 | 能否将订正关系迁移到未见站点？ | 同期其他站点的记录 |
| 时空联合 | 能否在未来时段订正未见站点？ | 其他站点的历史记录 |

以右图为例，测试目标是 B 组站点的 T2 时段。模型只用 A、C 两组在 T0 和 T1 的记录训练。B 组的历史观测和 A、C 两组在 T2 的同期观测都不参与训练。这个限制决定了验证结果能回答哪一类应用问题。

### 用示例数据运行三种验证

```bash
atomcorrect cv demo/config.yaml --strategy time --folds 3 --gap-hours 24 --models linear --output rolling_demo
atomcorrect cv demo/config.yaml --strategy space --folds 4 --models linear --output station_demo
atomcorrect cv demo/config.yaml --strategy joint --folds 3 --models linear --output joint_demo
```

示例有 4 个站点，空间验证设置 4 折即每次留出 1 个站点。合并后可评价全部 2,815 条有效配对。时间和联合验证要保留第一个时段作为初始训练集，所以各有 2,108 条测试配对。联合验证中 `--folds 3` 表示 3 个站点组与 3 个测试时段交叉，共 9 折。

**如何设置间隔和缓冲区**　`--gap-hours 24` 排除测试开始前 24 小时内的训练记录。空间和联合验证可添加 `--stations sites.csv --buffer-km 10`，排除与任一测试站相距不超过 10 km 的训练站。文件需要 `station_id,lat,lon` 三列，示例生成器不提供真实坐标。距离阈值应结合站点密度和研究问题确定。

先查 `fold_audit.csv` 中每折的站点数、时间边界和有效配对数，再读 `fold_metrics.csv`。缓冲区越大，可用于训练的站点越少。若某一折没有有效训练或测试配对，程序会报错。

## 订正效果能跨站点、跨时段保持吗？

下面沿用同一批加州数据，改用多折验证。时间验证按先后顺序逐步扩大训练集，在测试前留出 24 小时间隔。空间验证将站点分为三组，并剔除距测试站 10 km 以内的训练站。联合验证把三组站点与三个时间窗口交叉，每折训练都排除测试站的全部历史。

| 验证方式 | 折数 | 有效测试样本 | RMSE 原始 → 线性 | MAE 原始 → 线性 |
|---|---:|---:|---:|---:|
| 滚动时间 | 3 | 110,277 | 5.95 → 5.75 | 3.52 → 3.78 |
| 空间留站 | 3 | 146,032 | 6.58 → 6.26 | 3.80 → 3.73 |
| 时空联合 | 9 | 110,277 | 5.95 → 5.78 | 3.52 → 3.80 |

单位为 µg/m³。表中指标由各折测试样本合并计算。空间验证包含更早的日期，宜在同一行内比较订正前后结果。

![加州九折联合验证中线性订正引起的 RMSE 和 MAE 变化](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/joint-errors.png)

每格表示**线性订正误差减去原始误差**，青绿色表示改善，橙色表示误差增大。第一时段三组站点的 RMSE 均下降，第二时段却全部上升。虽然合并后的 RMSE 降低，9 折中有 8 折的 MAE 上升。若关心典型小时的误差，单看 RMSE 排名会漏掉这个变化。

在仓库根目录运行以下命令可复现表中结果。热力图对应 `epa_cv/joint/fold_metrics.csv`。

```bash
python examples/equates/cross_validation.py --output epa_cv
```

<a id="site-results"></a>

### 总体 RMSE 降低，有多少站点实际受益？

![加州 76 个站点的联合验证 RMSE 变化](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/sites-ranked.png)

每根柱对应一个站点，按线性订正后的 RMSE 减去原始 RMSE 从小到大排列。**36 个站点改善，40 个站点误差增大**。改善最大的站点降低了 1.92 µg/m³，误差增幅最大的站点增加了 1.78 µg/m³。

单站有效记录数从 730 到 1,608 不等。总体 RMSE 汇总所有站点小时的平方误差，再开平方。上图则让每个站点各占一根柱。若目标是降低全网的总体误差，可以看前者。若目标是改善多数站点的表现，还要报告后者。

### 加州各时段的订正方向

![按加州当地时间绘制的平均日变化和逐时偏差](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/local-hours.png)

左图按加州当地时间汇总浓度均值。上午 10 点，观测均值为 6.37 µg/m³，原始模拟为 4.64，订正后为 6.32。凌晨 4 点，观测均值为 5.86，订正却将 4.52 提高到了 7.59，同样的向上调整在这个时段造成了高估。

右图显示逐小时误差中位数，阴影为第 25 到第 75 百分位数之间的范围。左图两条均值曲线之差与右图的中位数含义不同。下方代码读取上一节生成的预测文件，可直接复现这张图。

```python
import pandas as pd
import matplotlib.pyplot as plt
from atomcorrect import plot

df = pd.read_csv("epa_cv/joint/predictions.csv", dtype={"station_id": str})
fig, axes = plt.subplots(1, 2, figsize=(12, 4), layout="constrained")
plot.diurnal_cycle(df, models=["raw", "linear"],
                   timezone="America/Los_Angeles", ax=axes[0])
plot.hourly_bias(df, models=["raw", "linear"],
                 timezone="America/Los_Angeles", ax=axes[1])
fig.savefig("local-hours.png", dpi=140)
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

执行 `python examples/benchmark.py` 重绘静态概览和全部 8 张科研图。查看[数据生成代码](https://github.com/maohuayu/AtomCorrect/blob/main/examples/generate_demo.py)、[配置](https://github.com/maohuayu/AtomCorrect/blob/main/examples/config.yaml)、[指标](https://github.com/maohuayu/AtomCorrect/blob/main/docs/assets/benchmark.csv)和[污染过程分析](https://github.com/maohuayu/AtomCorrect/blob/main/docs/tutorials.md)。

<a id="interval-guide"></a>

### 90% 预测区间是怎样算出来的？

模型拟合后，在独立校准集上计算每条记录的绝对误差。将示例中的 555 个误差从小到大排序，取第 ⌈(555 + 1) × 0.90⌉ = 501 个值，得到区间半径 11.22 µg/m³。用订正值加减这个半径，并将下界限制在零以上或等于零。

| 测试集第一条记录 · 001 站，1 月 25 日 00:00 UTC | 浓度（µg/m³） |
|---|---:|
| 原始模拟 | 37.34 |
| 线性订正 | 50.86 |
| 90% 预测区间 | 39.64–62.07 |
| 实际观测 | 39.65 |

观测值刚好落在下界之上，计为一次覆盖。但这一小时原始模拟反而更接近观测。区间是否覆盖与点预测是否改善需要分开评价。实际应用中建议按站点、季节和浓度段同时报告覆盖率、平均宽度和有效样本量。

## 大气环境科研绘图

[12 种绘图方法与完整示例](https://github.com/maohuayu/AtomCorrect/blob/main/docs/plotting.md)涵盖泰勒图、目标图、污染日历、逐小时偏差、残差自相关及风向风速极坐标图。点击图片查看原图。空间分布图采用独立生成的合成场。

| 合成数据 · 诊断图 | 合成数据 · 对比图 |
|:---:|:---:|
| [![逐小时浓度](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/series.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/series.png)<br>逐小时浓度 | [![观测与预测](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/density.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/density.png)<br>观测与预测 |
| [![区间校准](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/calibration.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/calibration.png)<br>区间校准 | [![模型表现](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/skill.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/skill.png)<br>模型表现 |
| [![时间变化](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/cycles.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/cycles.png)<br>时间变化 | [![空间分布](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/field.png)](https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/field.png)<br>空间分布 |


## 从分散脚本到可复现实验

| 手动处理环节 | AtomCorrect 提供的记录 |
|---|---|
| 核对时区与站点 | UTC 对齐、重复键检查、未匹配数量 |
| 为每个算法重写筛选条件 | 时间、空间或时空联合切分及排除记录 |
| 重算指标和绘图 | 站点、季节、浓度和污染过程的配对评价 |
| 追溯历史实验 | 输入哈希、依赖版本、YAML、模型与校准器 |

<picture>
  <img width="100%" alt="配对数据、划分样本、拟合残差、评估订正" src="https://raw.githubusercontent.com/maohuayu/AtomCorrect/main/docs/assets/studio/workflow-zh.svg">
</picture>

- **输入**　站点 CSV 需提供 station_id、time 及 sim 或 obs。安装 netcdf 扩展可读取 [CMAQ IOAPI](https://github.com/maohuayu/AtomCorrect/blob/main/examples/config_ioapi.yaml) 并提取最近网格。
- **模型**　主分支提供 14 种方法（含平均偏差基线和可选的 XGBoost），也支持可克隆的 scikit-learn 回归器。学习观测减模拟的残差，加回模拟值后以零为下限。
- **评价**　RMSE、MAE、MB（预测减观测）、NMB、Pearson r、R²、区间覆盖率、宽度和覆盖率偏差。详见[流程和假设](https://github.com/maohuayu/AtomCorrect/blob/main/docs/guide.md)。
- **边界**　污染过程按观测日均值回顾性识别。需自行核实预报时可用特征、单位和网格。单次留出评价不能证明因果机制或保证各子组覆盖率。

<a id="output-guide"></a>

## 输出文件速查

| 要核查的内容 | 打开哪个文件 | 查看什么 |
|---|---|---|
| 数据匹配 | `alignment_audit.json` | 区分缺少观测、缺少模拟和无效值 |
| 训练与测试边界 | `split_audit.csv` | 每个分区的起止时间和有效样本数 |
| 单小时的订正幅度 | `test_predictions.csv` | 对照 sim、obs、corrected 和 predicted_residual |
| 交叉验证的异常样本 | `predictions.csv` | 按 fold、station_id 和 time 定位记录 |
| 污染过程 | `episodes.csv` 和 `phases.csv` | 对照峰值偏差、时间滞后及不同阶段的误差 |
| 论文图表 | `statistics.xlsx`、SVG 和 PNG | 复核统计值，按期刊要求选择矢量或位图 |
| 复现实验 | `config.yaml` 和 `run_metadata.json` | 记录输入哈希、依赖版本、特征顺序与校准半径 |

## 常见问题

**为什么合并数据后少了很多行？**

对照模拟和观测文件的时间含义。例如北京时间 08:00 与 UTC 00:00 表示同一时刻。若时间已经带偏移量，请勿再手动平移。检查站号是否从 `001` 被改写成 `1`。同站同一小时有多条记录时，先明确聚合规则。

**模型比较后为什么找不到 model.joblib？**

`compare` 和 `cv` 输出点预测和评价结果。确定模型后，在 YAML 中将 `model` 设为所选方法，用新的输出目录执行 `run`，即可得到可用于 `predict` 的模型与校准器。若已用测试集筛选模型，最终评价需另留独立数据。

**怎样把结果交给合作者？**

阅读报告可以直接共享 `report` 生成的自包含 HTML 或 PDF。复核计算时，附上统计表、配置文件、数据来源和提交号。普通 `run` 生成的 HTML 会引用同目录中的图片，打包时应保留这些图片。

## 参与和引用

后续优先补充跨季节验证、跨区域迁移和相关误差校准。引用时请注明 AtomCorrect contributors、实际版本或提交号及仓库地址。

[Roadmap](https://github.com/maohuayu/AtomCorrect/blob/main/ROADMAP.md) · [Contributing](https://github.com/maohuayu/AtomCorrect/blob/main/CONTRIBUTING.md) · [Citation](https://github.com/maohuayu/AtomCorrect/blob/main/docs/citation.md) · [CITATION.cff](https://github.com/maohuayu/AtomCorrect/blob/main/CITATION.cff) · [Changes](https://github.com/maohuayu/AtomCorrect/blob/main/CHANGELOG.md) · [Security](https://github.com/maohuayu/AtomCorrect/blob/main/SECURITY.md)
