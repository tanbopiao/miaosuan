# AGENTS.md — 给智能体的仓库说明

**miaosuan**：庙算 miaosuan——夫未战而庙算胜者，得算多也。灵感上游 KyaniteLabs/Epoch（Apache-2.0），复刻其估时层五工具支柱，代码从零实现无血缘。

## 仓库结构

- `miaosuan.py（单文件主体：五工具＋MCP＋CLI）`
- `test_miaosuan.py（红蓝自攻 56 项）`
- `pyproject.toml`
- `publish.yml`

## 常用命令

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

## 约定

- 修改代码后先跑自检再提交；自检命令见上。
- 只注入缺失项，已有内容只增不改不删。
- 公开仓不含凭据、内部标识与数据目录；push 前核对 `git status`。

## 归属与上游

灵感上游 KyaniteLabs/Epoch（Apache-2.0）；复刻其估时层（Layer 3）五工具支柱，代码从零实现无血缘。

## 给智能体的提示

- 本仓定位与用法以 README 为准；接入步骤见 `docs/agent-setup.md`；声称与对账见 `docs/EVIDENCE.md`。
