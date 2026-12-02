#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成第 06、08 讲的插图（数据取自两个实验目录里的 results / data）。

用法：
    python tools/make_figures_l68.py
"""

from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import chart_lab68 as C  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L6 = os.path.join(ROOT, "lab06_scrape_flask")
L8 = os.path.join(ROOT, "lab08_prompt_compare")

PROMPTS = [
    ("v1", "零样本", [0, 0, 0, 0, 0, 0], 62),
    ("v2", "角色+格式+约束", [1, 1, 1, 0, 0, 0], 210),
    ("v3", "思维链+JSON", [0, 1, 1, 1, 1, 0], 330),
    ("v4", "思维链+JSON+示例", [0, 1, 1, 1, 1, 1], 470),
]


def main() -> int:
    out6 = os.path.join(L6, "report", "figures")
    out8 = os.path.join(L8, "report", "figures")
    os.makedirs(out6, exist_ok=True)
    os.makedirs(out8, exist_ok=True)

    log = json.load(open(os.path.join(L6, "data", "crawl_log.json"), encoding="utf-8"))
    stats = {"items": log["kept"], "dup": log["duplicates"], "bad": log["invalid"],
             "requests": len([r for r in log["requests"] if "status" in r]),
             "seconds": f"{log['total_seconds']:.1f}", "pages": len(log["pages"])}
    print("[figure]", os.path.relpath(C.pipeline_figure(stats, os.path.join(out6, "fig1_pipeline.png")), ROOT))

    score = json.load(open(os.path.join(L8, "results", "score.json"), encoding="utf-8"))
    print("[figure]", os.path.relpath(C.prompt_matrix_figure(PROMPTS, os.path.join(out8, "fig1_matrix.png")), ROOT))
    print("[figure]", os.path.relpath(C.score_bars_figure(score["rows"], os.path.join(out8, "fig2_scores.png")), ROOT))

    wording = [
        ("v1 零样本", "2. 完成支付联调，确保 Beta 上线可用", "差"),
        ("v2 角色+格式+约束", "- [陈昊] 给出支付联调结论，走不通就先用货到付款兜底（11-24）", "好"),
        ("v3 思维链+JSON",
         '{"owner":"陈昊","task":"给出支付联调结论，不成先用货到付款兜底","due":"2026-11-24",'
         '"source":"11 月 24 日前必须给出结论"}', "中"),
        ("v4 思维链+JSON+示例",
         '{"owner":"陈昊","task":"给出支付联调结论，走不通就先用货到付款兜底","due":"2026-11-24",'
         '"source":"11 月 24 日前必须给出结论，实在不行就先用「货到付款」兜底"}', "好"),
    ]
    print("[figure]", os.path.relpath(C.wording_evolution_figure(wording, os.path.join(out8, "fig3_wording.png")), ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
