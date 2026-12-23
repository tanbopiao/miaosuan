<!-- mcp-name: io.github.tanbopiao/miaosuan -->
# 庙算 miaosuan

纯标准库单文件的项目估时透镜：PERT 三点估算、COCOMO II 规模估算、Sprint 速率预测、关键路径 CPM、种子化蒙特卡洛排期模拟——开工之前先庙算，战不胜不出兵。

名字取自《孙子兵法》「夫未战而庙算胜者，得算多也」：项目动手前的量化估时，正是庙算。

## 做什么

- `pert`：三点估算。期望 `(o+4m+p)/6`、方差 `(p-o)²/36`、95%/99% 置信区间、p50/p80/p90 正态近似区间、按 (p-o)/m 比率分低/中/高风险档。
- `cocomo`：COCOMO II 名义人月 `2.94 × KLOC^1.1`，乘五个 AI 协作成本驱动因子（推理复杂度/上下文完整度/改造冲击/迭代轮次/人工监督）得调整值。
- `sprint`：速率预测。平均速率、样本标准差、所需轮数、悲观轮数（均值−1σ）、每点工时、完工天。
- `cpm`：关键路径。Kahn 拓扑（环与未知前驱拒绝）、正推/逆推、逐任务时差、汇合偏置（E[max]−max(E)，种子化 MC 估计，前驱方差默认 ±10% 相对标准差）。
- `mc`：蒙特卡洛排期。PERT Beta 分布采样（`random.betavariate`）、种子化 PRNG 结果确定可复现、p10/p50/p80/p95 分位、超 1.5×期望的风险事件、`--target` 给 deadline 命中概率、`--distribution` 输出直方分箱。

防护边界：任务数上限 2000、迭代上限 100 万、非法输入（三点乱序/零/负值、环依赖、重复任务名、坏 JSON）一律 `error` 不崩。

## 用法

CLI 五个子命令：

```bash
python miaosuan.py pert --optimistic 2 --most-likely 4 --pessimistic 12
python miaosuan.py cocomo --kloc 15 --reasoning 1.2 --cycles 1.5
python miaosuan.py sprint --backlog 100 --velocity 20 25 22 23 --hours-per-sprint 80
python miaosuan.py cpm --tasks '[{"name":"A","duration":5,"predecessors":[]},{"name":"B","duration":3,"predecessors":["A"]}]'
python miaosuan.py mc --tasks '[{"name":"A","optimistic":2,"most_likely":4,"pessimistic":8}]' --iterations 10000 --seed 42 --target 9
```

MCP stdio 服务（五工具，`miaosuan_` 前缀）：

```json
{
  "mcpServers": {
    "miaosuan": {
      "command": "python",
      "args": ["/path/to/miaosuan.py", "--mcp"]
    }
  }
}
```

工具：`miaosuan_pert` / `miaosuan_cocomo` / `miaosuan_sprint` / `miaosuan_critical_path` / `miaosuan_monte_carlo`。

## Agent 一键接入

```bash
pip install miaosuan
```

- 自装手册：[docs/agent-setup.md](docs/agent-setup.md)
- 技能卡：[SKILL.md](SKILL.md)

## 自测与性能

- 红蓝自攻 56/56 全绿（正例、退化三点、非法输入拒绝、环依赖、重复任务、确定性复现、目标命中概率、直方分箱、MCP 往返含 unknown method 与 parse error、CLI 冒烟）。
- 性能：40 任务 × 10000 次模拟 0.40s。
- 真实演算实测：对复刻任务链（深扫→实现→自测→推送/文档并行）跑 pert 与 cpm，关键路径与汇合点识别正确。

## 如实边界

- 置信区间为正态近似，PERT Beta 精确分位以 `mc` 为准。
- 汇合偏置的前驱方差未知时按 ±10% 相对标准差假设估计，是近似值不是精确值。
- COCOMO II 驱动因子由调用方自评；上游的 ai_native 校准依赖其未公开数据，本仓不复刻其数值口径，`personMonthsAdjusted` 是名义值×驱动乘积。
- 仅依赖 Python 标准库，无第三方依赖。

## 上游对照与致谢

灵感上游：[KyaniteLabs/Epoch](https://github.com/KyaniteLabs/Epoch)（Apache-2.0）。本仓库复刻其估时层（Layer 3）五工具支柱，思路致敬、代码无血缘（从零实现）。

上游其余层不做并说明取舍：核心时间与日历层与本生态授时 shoushi 重叠；分析与成本层、自我改进引擎依赖其台账与校准数据管线，脱离其生态不成立。上游 README 自述基准数字本仓不引用、不背书。

## License

MIT © 2026 tanbopiao
