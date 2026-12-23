# EVIDENCE · 声称即对账

## 声称即对账表

| 产品声称 | 证据类型 | 如何复现 | 预期结果 |
| --- | --- | --- | --- |
| PERT：期望 (o+4m+p)/6、方差 (p-o)²/36、95%/99% 置信区间、p50/p80/p90 区间、风险档 | 功能实测 | python miaosuan.py pert --optimistic 2 --most-likely 4 --pessimistic 12 | 输出与公式口径一致 |
| COCOMO II：名义人月 2.94 × KLOC^1.1，乘五个 AI 协作成本驱动因子 | 功能实测 | python miaosuan.py cocomo --kloc 15 --reasoning 1.2 --cycles 1.5 | 输出名义值×驱动乘积，口径如实 |
| 红蓝自攻 56/56 全绿（含确定性复现、MCP 往返、CLI 冒烟） | 自测脚本 | python test_miaosuan.py | 56 项全过，退出码 0 |
| 性能：40 任务 × 10000 次模拟 0.40s | 性能实测（README 口径） | 同规模任务重跑 mc | 数量级一致；绝对值随机器浮动 |

> 性能与规模数字以本机重跑为准；本表不承诺跨机一致的具体数值。

## 一键复现

```bash
pip install miaosuan
python test_miaosuan.py
```

## 回链

维护者站点与成果总册：[huodouai.com](https://huodouai.com)