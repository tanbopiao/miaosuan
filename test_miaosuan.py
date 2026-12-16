#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""庙算 miaosuan 红蓝自攻测试。python test_miaosuan.py 直接运行。"""
import json
import subprocess
import sys

import miaosuan as ms

PASS = 0
FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
        print("FAIL %s %s" % (name, detail))


def ns(**kw):
    import argparse
    return argparse.Namespace(**kw)


# ---------- PERT ----------
r = ms.pert_estimate(ns(optimistic=2, most_likely=4, pessimistic=12, unit="hours"))
check("pert.expected", abs(r["expected"] - 5.0) < 1e-9, r["expected"])
check("pert.variance", abs(r["variance"] - 2.7778) < 0.005, r["variance"])
check("pert.std", abs(r["stdDeviation"] - 1.6667) < 0.005)
check("pert.p80", abs(r["interval"]["p80"][0] - (5 - 1.2816 * 1.6667)) < 1e-2)
check("pert.risk_high", r["riskLevel"] == "high")
check("pert.confidence95_lower_clamped", r["confidence95"][0] >= 0)
r = ms.pert_estimate(ns(optimistic=4, most_likely=4, pessimistic=4, unit="d"))
check("pert.degenerate", r["expected"] == 4.0 and r["variance"] == 0.0 and r["riskLevel"] == "low")
for bad in [(5, 4, 12), (-1, 4, 12), (2, 4, 1)]:
    try:
        ms.pert_estimate(ns(optimistic=bad[0], most_likely=bad[1], pessimistic=bad[2], unit="h"))
        check("pert.reject_%s" % (bad,), False)
    except ms.UserError:
        check("pert.reject_%s" % (bad,), True)

# ---------- COCOMO ----------
r = ms.cocomo_estimate(ns(kloc=15, reasoning=1.2, context=1.0, transformation=0.8,
                          cycles=1.5, oversight=1.2))
nominal = 2.94 * (15 ** 1.1)
check("cocomo.nominal", abs(r["personMonthsNominal"] - nominal) < 0.01, r["personMonthsNominal"])
check("cocomo.product", abs(r["effortMultipliers"]["product"] - 1.728) < 1e-6)
check("cocomo.adjusted", abs(r["personMonthsAdjusted"] - nominal * 1.728) < 0.01)
try:
    ms.cocomo_estimate(ns(kloc=0, reasoning=1, context=1, transformation=1, cycles=1, oversight=1))
    check("cocomo.reject_zero", False)
except ms.UserError:
    check("cocomo.reject_zero", True)

# ---------- Sprint ----------
r = ms.sprint_forecast(ns(backlog_points=100, velocity_history=[20, 25, 22, 23],
                          sprint_length_days=14, hours_per_sprint=80))
check("sprint.avg", abs(r["averageVelocity"] - 22.5) < 1e-9)
check("sprint.required", abs(r["requiredSprints"] - 4.4) < 0.06, r["requiredSprints"])
check("sprint.pessimistic", abs(r["pessimisticSprints"] - 4.9) < 0.06, r["pessimisticSprints"])
check("sprint.hpp", abs(r["hoursPerPoint"] - 3.56) < 0.01)
check("sprint.days", r["completionDays"] == 62, r["completionDays"])
r = ms.sprint_forecast(ns(backlog_points=10, velocity_history=[20], sprint_length_days=14,
                          hours_per_sprint=0))
check("sprint.single_no_hours", "hoursPerPoint" not in r and r["pessimisticSprints"] == r["requiredSprints"])
for bad in [[], [0, 5], [-3]]:
    try:
        ms.sprint_forecast(ns(backlog_points=10, velocity_history=bad, sprint_length_days=14,
                              hours_per_sprint=0))
        check("sprint.reject_%s" % (bad,), False)
    except ms.UserError:
        check("sprint.reject_%s" % (bad,), True)

# ---------- CPM ----------
tasks = [{"name": "A", "duration": 5, "predecessors": []},
         {"name": "B", "duration": 3, "predecessors": ["A"]},
         {"name": "C", "duration": 4, "predecessors": ["A"]}]
r = ms.critical_path(ns(tasks=tasks))
check("cpm.total", r["total_duration"] == 9.0, r["total_duration"])
check("cpm.path", r["critical_path"] == ["A", "C"], r["critical_path"])
check("cpm.slack", r["slack_per_task"] == {"A": 0.0, "B": 1.0, "C": 0.0}, r["slack_per_task"])
check("cpm.merge_points", r["merge_points"] == 0)
# 菱形 + 汇合
tasks2 = tasks + [{"name": "D", "duration": 2, "predecessors": ["B", "C"]}]
r2 = ms.critical_path(ns(tasks=tasks2))
check("cpm.diamond_total", r2["total_duration"] == 11.0, r2["total_duration"])
check("cpm.diamond_cp", r2["critical_path"] == ["A", "C", "D"], r2["critical_path"])
check("cpm.merge_bias_nonneg", r2["merge_bias_adjustment"] >= 0.0)
check("cpm.diamond_merge_points", r2["merge_points"] == 1)
for bad, label in [([{"name": "A", "duration": 1, "predecessors": ["X"]}], "unknown_pred"),
                   ([{"name": "A", "duration": 1, "predecessors": ["B"]},
                     {"name": "B", "duration": 1, "predecessors": ["A"]}], "cycle"),
                   ([{"name": "A", "duration": 0, "predecessors": []}], "zero_dur"),
                   ([{"name": "A", "duration": 1, "predecessors": []},
                     {"name": "A", "duration": 2, "predecessors": []}], "dup")]:
    try:
        ms.critical_path(ns(tasks=bad))
        check("cpm.reject_%s" % label, False)
    except ms.UserError:
        check("cpm.reject_%s" % label, True)
try:
    ms.critical_path(ns(tasks="not json"))
    check("cpm.reject_badjson", False)
except ms.UserError:
    check("cpm.reject_badjson", True)

# ---------- Monte Carlo ----------
mtasks = [{"name": "A", "optimistic": 2, "most_likely": 4, "pessimistic": 8},
          {"name": "B", "optimistic": 1, "most_likely": 3, "pessimistic": 6}]
r = ms.monte_carlo(ns(tasks=mtasks, iterations=10000, seed=42, target=None,
                      distribution=False, bins=20))
r2 = ms.monte_carlo(ns(tasks=mtasks, iterations=10000, seed=42, target=None,
                       distribution=False, bins=20))
check("mc.deterministic", r == r2)
check("mc.ordering", r["p10"] <= r["p50"] <= r["p80"] <= r["p95"], r)
check("mc.p50_near_expected", abs(r["p50"] - 7.91) < 0.5, r["p50"])
check("mc.no_target", "criticalPathProbability" not in r)
r3 = ms.monte_carlo(ns(tasks=mtasks, iterations=10000, seed=42, target=9.0,
                       distribution=True, bins=10))
check("mc.target", 0.0 <= r3["criticalPathProbability"] <= 1.0, r3.get("criticalPathProbability"))
check("mc.distribution", len(r3["distribution"]) == 10 and
      sum(b["count"] for b in r3["distribution"]) == 10000)
check("mc.risk_events", isinstance(r["riskEvents"], list) and len(r["riskEvents"]) <= 5)
r4 = ms.monte_carlo(ns(tasks=[{"name": "F", "optimistic": 3, "most_likely": 3, "pessimistic": 3}],
                       iterations=100, seed=1, target=None, distribution=False, bins=20))
check("mc.degenerate", r4["p50"] == 3.0, r4["p50"])
for bad, label in [([{"name": "A", "optimistic": 8, "most_likely": 4, "pessimistic": 2}], "order"),
                  ([{"name": "A", "optimistic": 2, "most_likely": 4, "pessimistic": 8}], "iters")]:
    try:
        if label == "iters":
            ms.monte_carlo(ns(tasks=bad, iterations=0, seed=1, target=None,
                              distribution=False, bins=20))
        else:
            ms.monte_carlo(ns(tasks=bad, iterations=100, seed=1, target=None,
                              distribution=False, bins=20))
        check("mc.reject_%s" % label, False)
    except ms.UserError:
        check("mc.reject_%s" % label, True)

# ---------- MCP 往返 ----------
def mcp_roundtrip(msgs):
    p = subprocess.run([sys.executable, "miaosuan.py", "--mcp"],
                       input="\n".join(msgs) + "\n", capture_output=True, text=True, timeout=60)
    return [json.loads(l) for l in p.stdout.splitlines() if l.strip()]

init = mcp_roundtrip([json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                  "params": {"protocolVersion": "2024-11-05"}}),
                      json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
                      json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})])
check("mcp.init", init[0]["result"]["serverInfo"]["name"] == "miaosuan")
check("mcp.tools", len(init[-1]["result"]["tools"]) == 5 and
      all(t["name"].startswith("miaosuan_") for t in init[-1]["result"]["tools"]))
calls = mcp_roundtrip([
    json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": "miaosuan_pert", "arguments":
                           {"optimistic": 2, "most_likely": 4, "pessimistic": 12}}}),
    json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                "params": {"name": "miaosuan_monte_carlo", "arguments":
                           {"tasks": mtasks, "iterations": 2000, "seed": 7}}}),
    json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                "params": {"name": "miaosuan_nope", "arguments": {}}}),
    json.dumps({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
                "params": {"name": "miaosuan_pert", "arguments":
                           {"optimistic": 9, "most_likely": 4, "pessimistic": 2}}}),
    json.dumps({"jsonrpc": "2.0", "id": 5, "method": "bogus/xyz"}),
])
check("mcp.call_pert", "期望" in calls[0]["result"]["content"][0]["text"])
check("mcp.call_mc", "p50" in calls[1]["result"]["content"][0]["text"])
check("mcp.unknown_tool", "error" in calls[2]["result"])
check("mcp.user_error", calls[3]["result"].get("isError") is True)
check("mcp.unknown_method", calls[4]["result"]["error"]["code"] == -32601)
raw = subprocess.run([sys.executable, "miaosuan.py", "--mcp"], input="not json\n",
                     capture_output=True, text=True, timeout=30)
check("mcp.parse_error", json.loads(raw.stdout)["error"]["code"] == -32700)

# ---------- CLI 冒烟 ----------
p = subprocess.run([sys.executable, "miaosuan.py", "pert", "--optimistic", "2",
                    "--most-likely", "4", "--pessimistic", "12"],
                   capture_output=True, text=True, timeout=30)
check("cli.pert", p.returncode == 0 and json.loads(p.stdout)["expected"] == 5.0)
p = subprocess.run([sys.executable, "miaosuan.py", "pert", "--optimistic", "9",
                    "--most-likely", "4", "--pessimistic", "2"],
                   capture_output=True, text=True, timeout=30)
check("cli.err_rc", p.returncode == 2 and "error:" in p.stderr)

print("\n%d passed, %d failed" % (PASS, FAIL))
sys.exit(1 if FAIL else 0)
