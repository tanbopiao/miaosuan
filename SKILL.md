---
name: miaosuan
description: 纯标准库单文件项目估时透镜：PERT 三点估算、COCOMO II 规模估算、Sprint 速率预测、关键路径 CPM、种子化蒙特卡洛排期模拟，CLI 与 MCP stdio 双形态。需要开工前量化估时时使用。
---

# miaosuan

庙算 miaosuan——夫未战而庙算胜者，得算多也。灵感上游 KyaniteLabs/Epoch（Apache-2.0），复刻其估时层五工具支柱，代码从零实现无血缘。

## 何时使用

- 需要 PERT 三点估算与置信区间、风险档
- 需要 COCOMO II 人月估算（含 AI 协作成本驱动因子）
- 需要关键路径 CPM 与种子化蒙特卡洛排期模拟

## 最小用法

```bash
pip install miaosuan
python miaosuan.py pert --optimistic 2 --most-likely 4 --pessimistic 12
python miaosuan.py cocomo --kloc 15 --reasoning 1.2 --cycles 1.5
python miaosuan.py sprint --backlog 100 --velocity 20 25 22 23 --hours-per-sprint 80
python miaosuan.py cpm --tasks '[{"name":"A","duration":5,"predecessors":[]}]'
python miaosuan.py mc --tasks '[{"name":"A","optimistic":2,"most_likely":4,"pessimistic":8}]' --iterations 10000 --seed 42 --target 9
python miaosuan.py --mcp    # MCP stdio 服务
```

## 自检

```bash
python test_miaosuan.py
```
