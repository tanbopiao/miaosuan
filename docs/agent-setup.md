# Agent 自装手册 — miaosuan

## 1. 环境确认

```bash
python3 --version   # >=3.9
```



## 2. 安装

```bash
pip install miaosuan
```

源码路径（不装包时）：

```bash
git clone https://github.com/tanbopiao/miaosuan.git
cd miaosuan
python miaosuan.py
```

## 3. 验证

```bash
python test_miaosuan.py
```

自检全绿即安装成功。

## MCP 接入

客户端配置片段：

```json
{"mcpServers": {"miaosuan": {"command": "python", "args": ["/path/to/miaosuan.py", "--mcp"]}}}
```

一行接入（Claude Code）：

```bash
claude mcp add miaosuan -- python /path/to/miaosuan.py --mcp
```

可用工具：五工具（miaosuan_ 前缀）：pert / cocomo / sprint / critical_path / monte_carlo。

## 4. 首次调用自检

按「最小用法」跑一遍 README 的三步上手命令，输出与 README 预期一致即接入完成。

## 5. 常见问题

- **安装失败**：确认 Python 版本满足 >=3.9；纯标准库实现，无需额外系统依赖。
- **自检不过**：先确认在仓库根目录或包已正确安装；再对照 README 的「如实边界」节，部分能力有平台降级（如非 Linux 的资源检查占位）。
- **MCP 连不上**：核对配置片段中的路径为绝对路径；stdio 服务启动后无输出属正常，等待客户端握手。
