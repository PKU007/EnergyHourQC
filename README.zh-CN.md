# EnergyHourQC：逐时能源数据审计工具

EnergyHourQC 是面向能源系统建模、可再生能源及数据中心研究的轻量级 Python 数据质量前置检查工具。它按照显式数据契约检查完整年度小时序列，并生成机器可读的 JSON 审计报告。它只审计，不填补数据、不覆盖原数据、不替代能源系统仿真软件。

## v0.2.0：时间语义与年度边界校核

- 在数据契约中声明 `timestamp_semantics`（`interval_start` 或 `interval_end`）、`input_timezone`（原始无时区时间戳的解释时区）及 `interval_minutes`（当前仅支持整数 60）。
- 对小时终点先解析为明确的 UTC 时刻，再减去一小时，最后按统计时区构建的年度网格校验；禁止将含糊或不存在的本地时间强行补齐。
- 报告记录时间戳声明、是否显式声明、时区、转换偏移；旧契约默认沿用小时起点，报告中明确标记为隐含假设。
- 新增 CSV/XLSX 正反例复现脚本，输出原始文件 SHA-256、选择参数、双份审计报告、两端边界电量及差值守恒校核。

### EIA/ERCOT 2024 年案例

美国 EIA 逐时数据采用小时结束时刻标记。用户报告的 ERCOT 2024 年负荷案例中，正确选取的时间序列与错误提前截取且误声明为小时起点的序列均包含 8,784 小时，年度电量相差 3,590 MWh（该数值尚未从固定版本的源工作簿独立复算）。新版新增针对这一问题的语义转换及边界检测回归测试；合成测试使用独立构造的 350 MWh 差值，不冒充 ERCOT 实测结果。

详见 [案例与复现说明](docs/case-study-ercot.md)。审计通过不等于原始时间戳定义、统计范围或物理量纲已由第三方证实。

## 快速使用

在 Python 3.10+ 环境下，从项目根目录运行：

```sh
python -m pip install .
python examples/make_demo.py demo
energyhourqc demo/clean.csv --contract examples/contract.json --report demo/clean-report.json
energyhourqc demo/defective.csv --contract examples/contract.json --report demo/defective-report.json
```

示例数据均为人工生成的合成数据，并非任何工程的运行实测数据。正常数据和异常数据均为8760行；异常数据包含缺失小时、重复小时及超界值。退出状态0表示通过，1表示审计失败，2表示输入或输出错误。

主要功能：全年时轴完整性、闰年及夏令时处理、时间戳重复与乱序、跨年与非整点检查、缺失/非数字/非有限/超界数值、原始数据与契约的SHA-256指纹、通过审计后计算能量汇总。数据契约中的量纲和来源是用户声明，不代表已验证其真实性。平均功率按归一化后的一小时区间积分，能量列按小时能量累加；不支持累积式电表读数的直接汇总。

详细约定见 [Data contract](docs/contract.md)。核心审计支持完整年度、规则小时序列的 CSV；案例脚本可从显式选择的 CSV/XLSX 字段提取数据并进行正反例校核；不支持 ERA5 NetCDF、真实项目数据访问、自动插值或多源数据自动合并。后续按真实用户需求增加功能。

许可：MIT。请核对外部数据来源及其使用条件。
