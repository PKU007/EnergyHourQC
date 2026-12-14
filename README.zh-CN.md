# EnergyHourQC：逐时能源数据审计工具

EnergyHourQC 是面向能源系统建模、可再生能源及数据中心研究的轻量级 Python 数据质量前置检查工具。它按照显式数据契约检查完整年度小时序列，并生成机器可读的 JSON 审计报告。它只审计，不填补数据、不覆盖原数据、不替代能源系统仿真软件。

## 快速使用

在 Python 3.10+ 环境下，从项目根目录运行：

```sh
python -m pip install .
python examples/make_demo.py demo
energyhourqc demo/clean.csv --contract examples/contract.json --report demo/clean-report.json
energyhourqc demo/defective.csv --contract examples/contract.json --report demo/defective-report.json
```

示例数据均为人工生成的合成数据，并非任何工程的运行实测数据。正常数据和异常数据均为8760行；异常数据包含缺失小时、重复小时及超界值。退出状态0表示通过，1表示审计失败，2表示输入或输出错误。

主要功能：全年时轴完整性、闰年及夏令时处理、时间戳重复与乱序、跨年与非整点检查、缺失/非数字/非有限/超界数值、原始数据与契约的SHA-256指纹、通过审计后计算能量汇总。数据契约中的量纲和来源是用户声明，不代表已验证其真实性。平均功率按一小时积分，能量列按小时能量累加；不支持累积式电表读数的直接汇总。

详细约定见 [Data contract](docs/contract.md)。目前仅提供完整年度、规则小时序列的 CSV 审计；不支持 ERA5 NetCDF、真实项目数据访问、自动插值或多源数据自动合并。后续按真实用户需求增加功能。

许可：MIT（正式公开发布前，维护者应核对许可和公开权利）。
