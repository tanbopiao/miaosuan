#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""庙算 miaosuan — 纯标准库单文件的项目估时透镜（CLI + MCP stdio）。

复刻灵感上游 KyaniteLabs/Epoch（Apache-2.0）的估时层支柱：
PERT 三点估算 / COCOMO II 规模估算 / Sprint 速率预测 / 关键路径 CPM / 种子化蒙特卡洛。
代码从零实现，无血缘；公式口径为本仓定义（见 README）。

不做上游其余层：时间与日历层与授时 shoushi 重叠；分析与成本层、
自我改进引擎依赖其台账与校准数据，均不在此仓范围。
"""

import argparse
import json
import math
import os
import random
import sys

VERSION = "0.1.0"
MAX_ITERATIONS = 1_000_000
MAX_TASKS = 2000

Z = {50: 0.0, 80: 1.2816, 90: 1.6449, 95: 1.9600, 99: 2.5758}


class UserError(ValueError):
    """用户输入错误，信息可直接展示。"""


# ---------------------------------------------------------------- PERT

def pert_core(optimistic, most_likely, pessimistic):
    """PERT 期望与方差。o<=m<=p 须成立。"""
    if not (0 <= optimistic <= most_likely <= pessimistic):
        raise UserError("须满足 0 <= 乐观 <= 最可能 <= 悲观")
    expected = (optimistic + 4 * most_likely + pessimistic) / 6.0
    variance = (pessimistic - optimistic) ** 2 / 36.0
    return expected, variance


def pert_estimate(args):
    o, m, p = args.optimistic, args.most_likely, args.pessimistic
    expected, variance = pert_core(o, m, p)
    std = math.sqrt(variance)
    out = {
        "optimistic": o, "most_likely": m, "pessimistic": p,
        "unit": args.unit,
        "expected": _r(expected), "variance": _r(variance),
        "stdDeviation": _r(std),
        "confidence95": [_r(max(0.0, expected - 1.96 * std)), _r(expected + 1.96 * std)],
        "confidence99": [_r(max(0.0, expected - 2.5758 * std)), _r(expected + 2.5758 * std)],
        "interval": {
            "p50": [_r(max(0.0, expected - 0.6745 * std)), _r(expected + 0.6745 * std)],
            "p80": [_r(max(0.0, expected - 1.2816 * std)), _r(expected + 1.2816 * std)],
            "p90": [_r(max(0.0, expected - 1.6449 * std)), _r(expected + 1.6449 * std)],
            "source": "pert_variance",
        },
    }
    spread = (p - o) / m if m > 0 else float("inf")
    if spread <= 1.0:
        out["riskLevel"], out["urgencyCategory"] = "low", "low"
    elif spread < 2.5:
        out["riskLevel"], out["urgencyCategory"] = "medium", "medium"
    else:
        out["riskLevel"], out["urgencyCategory"] = "high", "high"
    out["humanReadable"] = (
        "期望 %s %s（80%% 区间 %s–%s）；点估计 %s %s，风险 %s。"
        % (_r(expected), args.unit, out["interval"]["p80"][0], out["interval"]["p80"][1],
           _r(expected), args.unit, out["riskLevel"])
    )
    return out


# ---------------------------------------------------------------- COCOMO II

COCOMO_A = 2.94
COCOMO_B = 1.1


def cocomo_estimate(args):
    """COCOMO II 名义人月 × LLM 成本驱动因子乘积。

    口径声明：名义公式 PM = 2.94 × KLOC^1.1（COCOMO II 默认）；
    驱动因子由调用方按 AI 协作场景自评（推理复杂度/上下文完整度/
    改造冲击/迭代轮次/人工监督），总调整 = 各因子乘积。
    上游的 ai_native 校准依赖其未公开数据，本仓不复刻其数值。
    """
    if args.kloc <= 0:
        raise UserError("kloc 须为正数")
    drivers = {
        "reasoning_complexity": args.reasoning,
        "context_completeness": args.context,
        "transformation_impact": args.transformation,
        "iterative_cycles": args.cycles,
        "human_oversight": args.oversight,
    }
    for k, v in drivers.items():
        if v <= 0:
            raise UserError("驱动因子 %s 须为正数" % k)
    product = _prod(drivers.values())
    nominal = COCOMO_A * (args.kloc ** COCOMO_B)
    return {
        "kloc": args.kloc,
        "personMonthsNominal": _r(nominal),
        "effortMultipliers": {**{k: _r(v) for k, v in drivers.items()},
                              "product": _r(product, 4)},
        "personMonthsAdjusted": _r(nominal * product),
        "formula": "PM = %.2f x KLOC^%.2f x prod(drivers)" % (COCOMO_A, COCOMO_B),
    }


# ---------------------------------------------------------------- Sprint

def sprint_forecast(args):
    vel = args.velocity_history
    if not vel or any(v <= 0 for v in vel):
        raise UserError("velocity_history 须为非空正数列表")
    if args.backlog_points <= 0:
        raise UserError("backlog_points 须为正数")
    avg = sum(vel) / len(vel)
    if len(vel) >= 2:
        var = sum((v - avg) ** 2 for v in vel) / (len(vel) - 1)
        sd = math.sqrt(var)
    else:
        sd = 0.0
    required = args.backlog_points / avg
    pessimistic = args.backlog_points / max(1e-9, avg - sd)
    hours_per_point = (args.hours_per_sprint / avg) if args.hours_per_sprint > 0 else None
    out = {
        "backlogPoints": args.backlog_points,
        "velocityHistory": vel,
        "averageVelocity": _r(avg, 2),
        "velocityStdDev": _r(sd, 2),
        "requiredSprints": _r(required, 1),
        "pessimisticSprints": _r(pessimistic, 1),
        "sprintLengthDays": args.sprint_length_days,
    }
    if hours_per_point is not None:
        out["hoursPerPoint"] = _r(hours_per_point, 2)
        out["totalHours"] = _r(hours_per_point * args.backlog_points, 1)
        out["completionDays"] = int(required * args.sprint_length_days)
    return out


# ---------------------------------------------------------------- CPM

def _topo(tasks):
    """Kahn 拓扑排序；环与未知前驱抛 UserError。tasks: {name: (dur, preds)}"""
    indeg = {n: 0 for n in tasks}
    dependents = {n: [] for n in tasks}
    for n, (_, preds) in tasks.items():
        for p in preds:
            if p not in tasks:
                raise UserError("任务 %s 的前驱 %s 不存在" % (n, p))
            dependents[p].append(n)
            indeg[n] += 1
    queue = sorted(n for n, d in indeg.items() if d == 0)
    order = []
    while queue:
        n = queue.pop(0)
        order.append(n)
        for d in dependents[n]:
            indeg[d] -= 1
            if indeg[d] == 0:
                queue.append(d)
                queue.sort()
    if len(order) != len(tasks):
        raise UserError("任务依赖存在环")
    return order, dependents


def _merge_bias(tasks, order, dependents, samples=800, seed=42):
    """汇合偏置：E[max(preds)] - max(E[preds])，种子化 MC 估计（天）。"""
    rng = random.Random(seed)
    bias = 0.0
    merges = 0
    for n in order:
        preds = tasks[n][1]
        if len(preds) > 1:
            merges += 1
            means = [tasks[p][0] for p in preds]
            # 前驱工期方差未知，用 ±10% 作为默认相对标准差（README 声明）
            sds = [m * 0.10 for m in means]
            mx = 0.0
            for _ in range(samples):
                mx += max(rng.gauss(m, s) for m, s in zip(means, sds))
            e_max = mx / samples
            bias += max(0.0, e_max - max(means))
    return bias, merges


def critical_path(args):
    tasks = _parse_tasks(args.tasks, need_duration=True)
    if not tasks:
        raise UserError("tasks 不能为空")
    order, dependents = _topo(tasks)
    # forward pass
    es, ef = {}, {}
    for n in order:
        dur, preds = tasks[n]
        es[n] = max((ef[p] for p in preds), default=0.0)
        ef[n] = es[n] + dur
    total = max(ef.values())
    # backward pass
    successors = {n: [] for n in tasks}
    for n, (_, preds) in tasks.items():
        for p in preds:
            successors[p].append(n)
    lf, ls = {}, {}
    for n in reversed(order):
        succ = successors[n]
        lf[n] = min((ls[s] for s in succ), default=total)
        ls[n] = lf[n] - tasks[n][0]
    slack = {n: _r(ls[n] - es[n]) for n in order}
    cp = [n for n in order if abs(slack[n]) < 1e-9]
    bias, merges = _merge_bias(tasks, order, dependents)
    return {
        "critical_path": cp,
        "total_duration": _r(total),
        "merge_bias_adjustment": _r(bias, 2),
        "merge_points": merges,
        "slack_per_task": slack,
        "early_start": {n: _r(v) for n, v in es.items()},
    }


# ---------------------------------------------------------------- Monte Carlo

def monte_carlo(args):
    rows = _parse_mc_tasks(args.tasks)
    if not rows:
        raise UserError("tasks 不能为空")
    iters = args.iterations
    if not (1 <= iters <= MAX_ITERATIONS):
        raise UserError("iterations 须在 1–%d" % MAX_ITERATIONS)
    rng = random.Random(args.seed)
    pert_means = []
    totals = []
    for _ in range(iters):
        total = 0.0
        for name, o, m, p in rows:
            if o == p:
                total += o
                continue
            alpha = 1 + 4 * (m - o) / (p - o)
            beta = 1 + 4 * (p - m) / (p - o)
            total += rng.betavariate(alpha, beta) * (p - o) + o
        totals.append(total)
    pert_means = [pert_core(o, m, p)[0] for _, o, m, p in rows]
    totals.sort()

    def q(pct):
        idx = min(int(pct / 100.0 * iters), iters - 1)
        return _r(totals[idx], 2)

    risk_events = []
    for name, o, m, p in rows:
        mean, _ = pert_core(o, m, p)
        exceed = sum(1 for t in totals if t > 1.5 * mean) / iters
        if exceed >= 0.05:
            risk_events.append({
                "task": name,
                "description": "任务 %s 在 %.0f%% 的模拟中超过其 PERT 期望的 1.5 倍" % (name, exceed * 100),
                "probability": _r(exceed, 3),
            })
    risk_events.sort(key=lambda e: -e["probability"])
    out = {
        "iterations": iters, "seed": args.seed,
        "p10": q(10), "p50": q(50), "p80": q(80), "p95": q(95),
        "riskEvents": risk_events[:5],
    }
    if args.target is not None:
        out["criticalPathProbability"] = _r(
            sum(1 for t in totals if t <= args.target) / iters, 4)
        out["target"] = args.target
    if args.distribution:
        bins = args.bins or 20
        lo, hi = totals[0], totals[-1]
        width = (hi - lo) / bins if hi > lo else 1.0
        hist = [0] * bins
        for t in totals:
            b = min(int((t - lo) / width), bins - 1)
            hist[b] += 1
        out["distribution"] = [{"lower": _r(lo + i * width, 2), "count": c}
                               for i, c in enumerate(hist)]
    return out


# ---------------------------------------------------------------- 解析与工具

def _parse_tasks(raw, need_duration=False):
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError as e:
            raise UserError("tasks JSON 解析失败：%s" % e)
    if not isinstance(raw, list) or len(raw) > MAX_TASKS:
        raise UserError("tasks 须为不超过 %d 个对象的数组" % MAX_TASKS)
    out = {}
    for t in raw:
        if not isinstance(t, dict) or "name" not in t:
            raise UserError("每个任务须有 name")
        name = str(t["name"])
        if name in out:
            raise UserError("任务名重复：%s" % name)
        dur = float(t.get("duration", 0))
        if need_duration and dur <= 0:
            raise UserError("任务 %s 的 duration 须为正数" % name)
        preds = [str(p) for p in t.get("predecessors", [])]
        out[name] = (dur, preds)
    return out


def _parse_mc_tasks(raw):
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError as e:
            raise UserError("tasks JSON 解析失败：%s" % e)
    if not isinstance(raw, list) or len(raw) > MAX_TASKS:
        raise UserError("tasks 须为不超过 %d 个对象的数组" % MAX_TASKS)
    rows = []
    for t in raw:
        if not isinstance(t, dict) or "name" not in t:
            raise UserError("每个任务须有 name")
        o, m, p = float(t["optimistic"]), float(t["most_likely"]), float(t["pessimistic"])
        if not (0 <= o <= m <= p):
            raise UserError("任务 %s 须满足 0 <= 乐观 <= 最可能 <= 悲观" % t["name"])
        rows.append((str(t["name"]), o, m, p))
    return rows


def _r(x, nd=2):
    return round(float(x), nd) + 0.0


def _prod(it):
    out = 1.0
    for v in it:
        out *= v
    return out


# ---------------------------------------------------------------- MCP stdio

MCP_TOOLS = [
    {"name": "miaosuan_pert", "description": "PERT 三点估算：期望、方差、置信区间与风险档",
     "inputSchema": {"type": "object", "required": ["optimistic", "most_likely", "pessimistic"],
                     "properties": {"optimistic": {"type": "number"}, "most_likely": {"type": "number"},
                                    "pessimistic": {"type": "number"}, "unit": {"type": "string"}}}},
    {"name": "miaosuan_cocomo", "description": "COCOMO II 规模估算 × LLM 成本驱动因子",
     "inputSchema": {"type": "object", "required": ["kloc"],
                     "properties": {"kloc": {"type": "number"}, "reasoning_complexity": {"type": "number"},
                                    "context_completeness": {"type": "number"},
                                    "transformation_impact": {"type": "number"},
                                    "iterative_cycles": {"type": "number"},
                                    "human_oversight": {"type": "number"}}}},
    {"name": "miaosuan_sprint", "description": "Sprint 速率预测：所需轮数、悲观轮数、完工天",
     "inputSchema": {"type": "object", "required": ["backlog_points", "velocity_history"],
                     "properties": {"backlog_points": {"type": "number"},
                                    "velocity_history": {"type": "array", "items": {"type": "number"}},
                                    "sprint_length_days": {"type": "number"},
                                    "hours_per_sprint": {"type": "number"}}}},
    {"name": "miaosuan_critical_path", "description": "关键路径 CPM：最早/最晚、时差、汇合偏置",
     "inputSchema": {"type": "object", "required": ["tasks"],
                     "properties": {"tasks": {"type": "array", "items": {"type": "object"}}}}},
    {"name": "miaosuan_monte_carlo", "description": "种子化蒙特卡洛排期模拟：分位数、风险事件、命中概率",
     "inputSchema": {"type": "object", "required": ["tasks"],
                     "properties": {"tasks": {"type": "array", "items": {"type": "object"}},
                                    "iterations": {"type": "integer"}, "seed": {"type": "integer"},
                                    "target": {"type": "number"}, "distribution": {"type": "boolean"},
                                    "bins": {"type": "integer"}}}},
]


def mcp_serve():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        resp = None
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            _emit({"jsonrpc": "2.0", "id": None,
                   "error": {"code": -32700, "message": "Parse error"}})
            continue
        method = req.get("method", "")
        rid = req.get("id")
        if method == "initialize":
            resp = {"protocolVersion": req.get("params", {}).get("protocolVersion", "2024-11-05"),
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "miaosuan", "version": VERSION}}
        elif method == "notifications/initialized":
            continue
        elif method == "tools/list":
            resp = {"tools": MCP_TOOLS}
        elif method == "tools/call":
            params = req.get("params", {})
            resp = _mcp_call(params)
        elif method == "ping":
            resp = {}
        elif rid is not None:
            resp = {"error": {"code": -32601, "message": "Method not found: %s" % method}}
        if resp is not None:
            resp = {"jsonrpc": "2.0", "id": rid, "result": resp}
            _emit(resp)
    return 0


def _mcp_call(params):
    name = params.get("name", "")
    a = params.get("arguments", {}) or {}
    try:
        if name == "miaosuan_pert":
            args = argparse.Namespace(
                optimistic=float(a["optimistic"]), most_likely=float(a["most_likely"]),
                pessimistic=float(a["pessimistic"]), unit=a.get("unit", "hours"))
            data = pert_estimate(args)
        elif name == "miaosuan_cocomo":
            args = argparse.Namespace(
                kloc=float(a["kloc"]), reasoning=float(a.get("reasoning_complexity", 1.0)),
                context=float(a.get("context_completeness", 1.0)),
                transformation=float(a.get("transformation_impact", 1.0)),
                cycles=float(a.get("iterative_cycles", 1.0)),
                oversight=float(a.get("human_oversight", 1.0)))
            data = cocomo_estimate(args)
        elif name == "miaosuan_sprint":
            args = argparse.Namespace(
                backlog_points=float(a["backlog_points"]),
                velocity_history=[float(v) for v in a["velocity_history"]],
                sprint_length_days=float(a.get("sprint_length_days", 14)),
                hours_per_sprint=float(a.get("hours_per_sprint", 0)))
            data = sprint_forecast(args)
        elif name == "miaosuan_critical_path":
            args = argparse.Namespace(tasks=a["tasks"])
            data = critical_path(args)
        elif name == "miaosuan_monte_carlo":
            args = argparse.Namespace(
                tasks=a["tasks"], iterations=int(a.get("iterations", 10000)),
                seed=int(a.get("seed", 42)), target=a.get("target"),
                distribution=bool(a.get("distribution", False)),
                bins=int(a.get("bins", 20)))
            data = monte_carlo(args)
        else:
            return {"error": {"code": -32602, "message": "Unknown tool: %s" % name}}
        return {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}]}
    except UserError as e:
        return {"content": [{"type": "text", "text": "error: %s" % e}], "isError": True}
    except (KeyError, TypeError, ValueError) as e:
        return {"content": [{"type": "text", "text": "error: 参数缺失或非法（%s）" % e}], "isError": True}


def _emit(obj):
    sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    sys.stdout.flush()


# ---------------------------------------------------------------- CLI

def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv == ["--mcp"]:
        return mcp_serve()
    if argv and argv[0] in ("-V", "--version"):
        print("miaosuan %s" % VERSION)
        return 0
    ap = argparse.ArgumentParser(prog="miaosuan", description="庙算：项目估时透镜（PERT/COCOMO II/Sprint/CPM/蒙特卡洛）")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("pert", help="PERT 三点估算")
    s.add_argument("--optimistic", type=float, required=True)
    s.add_argument("--most-likely", dest="most_likely", type=float, required=True)
    s.add_argument("--pessimistic", type=float, required=True)
    s.add_argument("--unit", default="hours")

    s = sub.add_parser("cocomo", help="COCOMO II 规模估算")
    s.add_argument("--kloc", type=float, required=True)
    s.add_argument("--reasoning", type=float, default=1.0)
    s.add_argument("--context", type=float, default=1.0)
    s.add_argument("--transformation", type=float, default=1.0)
    s.add_argument("--cycles", type=float, default=1.0)
    s.add_argument("--oversight", type=float, default=1.0)

    s = sub.add_parser("sprint", help="Sprint 速率预测")
    s.add_argument("--backlog", dest="backlog_points", type=float, required=True)
    s.add_argument("--velocity", dest="velocity_history", type=float, nargs="+", required=True)
    s.add_argument("--sprint-days", dest="sprint_length_days", type=float, default=14)
    s.add_argument("--hours-per-sprint", dest="hours_per_sprint", type=float, default=0)

    s = sub.add_parser("cpm", help="关键路径")
    s.add_argument("--tasks", required=True, help="JSON 数组：name/duration/predecessors")

    s = sub.add_parser("mc", help="蒙特卡洛排期模拟")
    s.add_argument("--tasks", required=True, help="JSON 数组：name/optimistic/most_likely/pessimistic")
    s.add_argument("--iterations", type=int, default=10000)
    s.add_argument("--seed", type=int, default=42)
    s.add_argument("--target", type=float, default=None)
    s.add_argument("--distribution", action="store_true")
    s.add_argument("--bins", type=int, default=20)

    args = ap.parse_args(argv)
    fn = {"pert": pert_estimate, "cocomo": cocomo_estimate, "sprint": sprint_forecast,
          "cpm": critical_path, "mc": monte_carlo}[args.cmd]
    try:
        data = fn(args)
    except UserError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    print(json.dumps(data, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
