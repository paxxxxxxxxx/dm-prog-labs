#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""实验二的两张图：闭环时序图 + 四模式/调优对比。"""

from __future__ import annotations

import json
import sys

from chart import (ACCENT, ACCENT2, FOOTER, GREEN, HEADER, INK, LIGHT, MARGIN,
                   MUTED, WHITE, canvas, footer, header, save, text)

LANES = ["学习者 U", "Orchestrator", "Planner", "Curator", "Tutor", "Tester", "Analyst"]
STEPS = [
    ("学习者 U", "Orchestrator", "① 开始学习：目标「搞懂级数收敛」"),
    ("Orchestrator", "Planner", "② 排学习路径（依赖拓扑 + 薄弱点优先）"),
    ("Orchestrator", "Curator", "③ 检索证据块（BM25+向量+图 → RRF）"),
    ("Orchestrator", "Tutor", "④ 依据证据讲解，回传参考块"),
    ("Orchestrator", "Tester", "⑤ 抽题评测，判分"),
    ("Orchestrator", "Analyst", "⑥ 更新数字孪生 → 输出学习报告"),
]


def sequence_figure(out: str) -> str:
    h = HEADER + 120 + len(STEPS) * 118 + 120 + FOOTER
    img, d = canvas(1800, h)
    header(d, "五智能体六步闭环：一次「开始学习」都发生了什么",
           "每一步都留下可检查的产物：路径、证据块、引用、判分、掌握度")

    top = HEADER + 110
    left, right = MARGIN + 40, 1800 - MARGIN - 40
    step = (right - left) / (len(LANES) - 1)
    xs = {name: left + i * step for i, name in enumerate(LANES)}

    # 参与者头
    for name, x in xs.items():
        w = 190 if len(name) > 8 else 150
        d.rounded_rectangle([x - w / 2, top - 56, x + w / 2, top - 6], radius=10, fill=INK)
        text(d, (x, top - 44), name, size=17, fill=WHITE, bold=True, anchor="ma")
        d.line([x, top - 4, x, top + len(STEPS) * 118 + 10], fill=(205, 213, 225), width=2)

    # 消息
    for i, (a, b, label) in enumerate(STEPS):
        y = top + 40 + i * 118
        x1, x2 = xs[a], xs[b]
        d.line([x1, y, x2, y], fill=ACCENT, width=3)
        direction = 1 if x2 > x1 else -1
        d.polygon([(x2, y), (x2 - 12 * direction, y - 7), (x2 - 12 * direction, y + 7)], fill=ACCENT)
        lx = min(x1, x2) + 8
        text(d, (lx, y - 32), label, size=17, fill=INK)
        d.line([x2, y + 22, x1, y + 22], fill=(180, 190, 205), width=2)
        text(d, (lx + 320, y + 26), "返回结果", size=13, fill=MUTED)

    # 底部说明
    y = top + len(STEPS) * 118 + 30
    d.rounded_rectangle([MARGIN, y, 1800 - MARGIN, y + 76], radius=10, fill=LIGHT)
    text(d, (MARGIN + 20, y + 14),
         "Planner 决定学什么、Curator 决定凭什么回答、Tutor 负责讲、Tester 负责验、Analyst 负责记账 —— 六个步骤串成一次闭环。",
         size=16, fill=MUTED)
    footer(d, "图 2-1　五智能体六步闭环时序图", 1800, h)
    return save(img, out)


def modes_figure(eval_json: dict, out: str) -> str:
    h = HEADER + 60 + 520 + 90 + FOOTER
    img, d = canvas(1800, h)
    header(d, "四模式、消融、改写、调权：Top-3 命中怎么变",
           "同一套 15 条评测集；柱高 = Top-3 命中条数（满分 15）")

    rows = []
    for m in ("bm25", "vector", "graph", "hybrid"):
        r = eval_json["modes"][m]
        rows.append((m, r["top3"], ACCENT))
    for a in eval_json["ablation"]:
        rows.append((a["label"].split("（")[0], a["top3"], ACCENT2))
    rw = eval_json["rewrite"]
    rows.append(("+ 查询改写", rw["after"]["top3"], GREEN))
    best = [t for t in eval_json["tuning"] if t["dim"] == "组合调优"]
    if best:
        rows.append(("+ 组合调优", best[0]["top3"], GREEN))

    top = HEADER + 90
    base = top + 400
    n = len(rows)
    slot = (1760 - MARGIN) // n
    max_h = 380
    total = eval_json["queries"].__len__()

    for i, (label, val, color) in enumerate(rows):
        cx = MARGIN + slot * i + slot // 2
        hh = val / total * max_h
        d.rectangle([cx - 52, base - hh, cx + 52, base], fill=color)
        text(d, (cx, base - hh - 30), f"{val}/{total}", size=22, bold=True, fill=INK, anchor="ma")
        text(d, (cx, base + 14), label, size=15, fill=MUTED, anchor="ma")
    d.line([MARGIN, base, 1760, base], fill=INK, width=2)

    # 调优曲线小注记
    tune = [t for t in eval_json["tuning"] if t["dim"] == "graph 权重"]
    if tune:
        txt = " · ".join(f"graph={t['value']} → {t['top3']}" for t in tune)
        text(d, (MARGIN, base + 52), "调权：" + txt, size=15, fill=MUTED)

    footer(d, "图 2-4　四模式 / 消融 / 改写 / 调权的 Top-3 命中", 1800, h)
    return save(img, out)


if __name__ == "__main__":
    e2 = r"C:\Users\luv\Desktop\程序设计\dm-prog-labs\exp02_rag_agent"
    fig_dir = e2 + r"\report\figures"
    import os
    os.makedirs(fig_dir, exist_ok=True)
    print(sequence_figure(fig_dir + r"\fig_sequence.png"))
    ev = json.load(open(e2 + r"\backend\results\eval.json", encoding="utf-8"))
    print(modes_figure(ev, fig_dir + r"\fig_modes.png"))
