# AtomCorrect 大气模式订正工具包

AtomCorrect 是面向 CMAQ 等大气数值模式的 Python 后处理工具。首版聚焦站点尺度 PM₂.₅，串联数据匹配、残差订正、区间校准、独立评价与图表输出。

## 快速使用

安装 Python 3.10 或以上，在项目根目录运行：

```bash
python -m pip install -e .
python examples/generate_demo.py
atomcorrect run examples/config.yaml
```

打开 `examples/results/report.html`。示例为合成数据，不是实测研究成果。重复运行需更改 YAML 中的 output，或自行移动旧结果。

模拟 CSV 必须含 `station_id,time,sim`，观测 CSV 必须含 `station_id,time,obs`。每个数据源单独声明时区，可显式设置列名映射及单位倍数。输入的时间必须采用一致的平均时段定义。重复站点-时间记录报错，负值或非有限浓度标为缺失，缺失观测不插值。可在模拟侧提供预测时可获得的数值气象或化学特征。

原生 CMAQ IOAPI 读取为初步实现：安装 `python -m pip install -e ".[netcdf,xgboost]"` 后参考 `examples/config_ioapi.yaml`，需要提供与 CMAQ 网格匹配的 GRIDCRO2D（LAT/LON）、站点坐标、目标浓度变量名及源时区。按球面距离匹配最近网格中心，建议设置最大匹配距离。不会自动计算 PM₂.₅ 组分总量、推断单位或处理多文件拼接。仅通过合成 NetCDF 测试，真实 CMAQ 文件需另行验证。

订正模型包括均值偏差、线性回归、随机森林和可选 XGBoost。按全部站点共享的连续时间块分成训练、校准和测试集（默认 60/20/20）；训练学习观测−模拟的残差，订正值为模拟加预测残差并限制非负。校准集估计预测区间半宽，测试集报告实际覆盖率和区间宽度。普通 split conformal 的交换性条件在时空相关数据中未必满足，不应将 90% 名义覆盖率解释为对真实大气数据的严格保证。

输出包含匹配审计、数据划分审计、测试集逐小时预测、RMSE/MAE/MB/NMB/R/R²/PICP/MPIW、站点与高污染日评价、PNG 图表、HTML 报告、拟合模型和可复现参数。高污染日仅为回顾性科研分组，默认阈值 75 µg/m³，可配置，并非达标判定。

首版未实现严格留站/时空联合泛化、分块共形、深度学习及独立推理命令。未公开任何未发表模型或真实站点观测数据。详细输入说明和算法限制见英文 README。

MIT 许可证。
