#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""评测脚本（eval_retrieval.py）——加分题 B：一条命令跑 14 条 × 4 模式

产出：
    results/eval.json    完整数据（逐条命中、四模式汇总、消融、改写前后、融合调优）
    results/eval.csv     逐条明细（可直接贴表 2-1）
    results/summary.md   人读版汇总

命中定义（与指南一致）：返回的前 k 条 sources 中，存在 node_id == expect 的条目。
"""

from __future__ import annotations

import csv
import json
import os
import statistics
import time

from orchestrator import orchestrator

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results")
MODES = ["bm25", "vector", "graph", "hybrid"]
ABLATION = [("hybrid", "hybrid"), ("no_graph", "去 GraphRAG（仅 BM25+向量）"),
            ("no_vector", "去向量（仅 BM25+GraphRAG）")]


def hit(res: dict, expect: str, k: int) -> bool:
    return any(s["node_id"] == expect for s in res["sources"][:k])


def run_mode(queries: list[dict], mode: str, rewrite: bool = False, top_k: int = 5) -> dict:
    rows, t_all = [], []
    for q in queries:
        t0 = time.perf_counter()
        res = orchestrator.search(q["query"], mode=mode, top_k=top_k, rewrite=rewrite)
        ms = (time.perf_counter() - t0) * 1000
        t_all.append(ms)
        rows.append({
            "query": q["query"], "expect": q["expect"], "mode": mode,
            "top3_nodes": [s["node_id"] for s in res["sources"][:3]],
            "hit1": hit(res, q["expect"], 1), "hit3": hit(res, q["expect"], 3),
            "ms": round(ms, 2),
        })
    return {"mode": mode, "rewrite": rewrite,
            "top1": sum(r["hit1"] for r in rows), "top3": sum(r["hit3"] for r in rows),
            "n": len(rows), "mean_ms": round(statistics.mean(t_all), 2), "rows": rows}


def tune() -> list[dict]:
    """加分题 D：调 RRF 的 k 与图谱扩展权重，看 Top-3 怎么变。"""
    import retriever as R
    out = []
    base_k = R.RRF_K
    base_w = dict(R.WEIGHTS)

    for k in (10, 30, 60, 100):
        R.RRF_K = k
        s = run_mode(QUERIES, "hybrid")
        out.append({"dim": "RRF k", "value": str(k), "top3": s["top3"],
                    "n": s["n"], "mean_ms": s["mean_ms"]})
    R.RRF_K = base_k

    for w in (1.0, 1.5, 2.0, 3.0):
        R.WEIGHTS["graph"] = w
        s = run_mode(QUERIES, "hybrid")
        out.append({"dim": "graph 权重", "value": str(w), "top3": s["top3"],
                    "n": s["n"], "mean_ms": s["mean_ms"]})
    R.WEIGHTS.update(base_w)
    return out


QUERIES: list[dict] = []


def main() -> int:
    global QUERIES
    os.makedirs(OUT, exist_ok=True)
    QUERIES = json.load(open(os.path.join(HERE, "queries.json"), encoding="utf-8"))

    print(f"评测集 {len(QUERIES)} 条，语料 {orchestrator.rag_stats()}")

    results = {m: run_mode(QUERIES, m) for m in MODES}
    for m, r in results.items():
        print(f"  {m:<8} Top-1 {r['top1']}/{r['n']}  Top-3 {r['top3']}/{r['n']}  {r['mean_ms']} ms")

    ab = [{"key": k, "label": lbl, **{kk: vv for kk, vv in run_mode(QUERIES, k).items()
                                      if kk in ("top1", "top3", "n", "mean_ms")}}
          for k, lbl in ABLATION]
    for a in ab:
        print(f"  消融 {a['label']:<26} Top-3 {a['top3']}/{a['n']}")

    rw_before = run_mode(QUERIES, "hybrid", rewrite=False)
    rw_after = run_mode(QUERIES, "hybrid", rewrite=True)
    improved = []
    for b, a in zip(rw_before["rows"], rw_after["rows"]):
        if not b["hit3"] and a["hit3"]:
            improved.append({"query": b["query"], "expect": b["expect"],
                             "before": b["top3_nodes"], "after": a["top3_nodes"]})
    print(f"  改写前 Top-3 {rw_before['top3']}/{rw_before['n']} → 改写后 {rw_after['top3']}/{rw_after['n']}"
          f"（新救回 {len(improved)} 条）")

    tuning = tune()

    # 组合调优：graph 2.0 + vector 0.5 + 改写，看能不能把剩下的失败也救回来
    import retriever as R
    R.WEIGHTS.update({"graph": 2.0, "vector": 0.5})
    best = run_mode(QUERIES, "hybrid", rewrite=True)
    R.WEIGHTS.update({"graph": 1.0, "vector": 1.0})
    print(f"  组合调优（graph2.0 + vector0.5 + 改写）Top-3 {best['top3']}/{best['n']}")
    tuning.append({"dim": "组合调优", "value": "graph2.0+vector0.5+改写",
                   "top3": best["top3"], "n": best["n"], "mean_ms": best["mean_ms"]})
    for t in tuning:
        print(f"  调优 {t['dim']}={t['value']:<5} Top-3 {t['top3']}/{t['n']}")

    data = {"queries": QUERIES, "stats": orchestrator.rag_stats(),
            "modes": results, "ablation": ab,
            "rewrite": {"before": {k: v for k, v in rw_before.items() if k != "rows"},
                        "after": {k: v for k, v in rw_after.items() if k != "rows"},
                        "improved": improved},
            "tuning": tuning}
    with open(os.path.join(OUT, "eval.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    with open(os.path.join(OUT, "eval.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["序号", "query", "expect", "bm25 Top-3", "vector Top-3", "graph Top-3",
                    "hybrid Top-3", "bm25 命中", "vector 命中", "graph 命中", "hybrid 命中"])
        for i, q in enumerate(QUERIES, start=1):
            row = [i, q["query"], q["expect"]]
            hits = []
            for m in MODES:
                r = next(x for x in results[m]["rows"] if x["query"] == q["query"])
                row.append(" / ".join(r["top3_nodes"]))
                hits.append("√" if r["hit3"] else "×")
            w.writerow(row + hits)

    lines = ["# 四模式检索评测", "", f"- 评测集：{len(QUERIES)} 条", f"- 语料：{orchestrator.rag_stats()['blocks']} 块", ""]
    lines += ["| 模式 | Top-1 | Top-3 | 平均耗时(ms) |", "| --- | --- | --- | --- |"]
    for m, r in results.items():
        lines.append(f"| {m} | {r['top1']}/{r['n']} | {r['top3']}/{r['n']} | {r['mean_ms']} |")
    lines += ["", "| 配置 | Top-3 | 平均耗时(ms) |", "| --- | --- | --- |"]
    for a in ab:
        lines.append(f"| {a['label']} | {a['top3']}/{a['n']} | {a['mean_ms']} |")
    open(os.path.join(OUT, "summary.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")

    print(f"\n写入 results/eval.json、eval.csv、summary.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
