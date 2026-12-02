#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 06 / 08 讲报告的插图（复用 tools/chart.py 的画布与字体）。"""

from __future__ import annotations

import sys

from chart import (ACCENT, ACCENT2, FOOTER, GREEN, HEADER, INK, LIGHT, MARGIN,
                   MUTED, WHITE, canvas, footer, header, save, text)


# ---------------------------------------------------------------------------
# 第 06 讲：抓取 → CSV → Flask 的流水线
# ---------------------------------------------------------------------------
def pipeline_figure(stats: dict, out: str) -> str:
    h = 730
    img, d = canvas(1800, h)
    header(d, "一条数据从网页走到浏览器：六道关卡",
           "每一道关卡都对应指南里的一个要求；绿色标签是「合规」相关的检查点")

    top = HEADER + 70
    stages = [
        ("① robots.txt", "先问能不能抓\n404 → 视为不限制", GREEN),
        ("② 带 UA 请求", "超时 10 s\n失败重试 3 次（1/2/4 s 退避）", ACCENT),
        ("③ 选择器解析", "article.product_pod\n标题 / 价格 / 评分 / 库存", ACCENT),
        ("④ 清洗去重", "按链接去重、丢空标题\n标点统一", ACCENT),
        ("⑤ 写 CSV", f"utf-8-sig\n{stats['items']} 条 / 6 列", ACCENT),
        ("⑥ Flask 渲染", "读 CSV → 模板\n搜索 + 分页 + 空结果", ACCENT2),
    ]
    n = len(stages)
    box_w, gap = 250, 38
    total = n * box_w + (n - 1) * gap
    x0 = (1800 - total) // 2

    for i, (title, body, color) in enumerate(stages):
        x = x0 + i * (box_w + gap)
        d.rounded_rectangle([x, top, x + box_w, top + 150], radius=14, fill=WHITE,
                            outline=color, width=3)
        d.rectangle([x, top, x + box_w, top + 44], fill=color)
        text(d, (x + box_w // 2, top + 12), title, size=19, fill=WHITE, bold=True, anchor="ma")
        for j, line in enumerate(body.split("\n")):
            text(d, (x + box_w // 2, top + 62 + j * 30), line, size=16, fill=MUTED, anchor="ma")
        if i < n - 1:
            ax = x + box_w + 4
            d.line([ax, top + 75, ax + gap - 10, top + 75], fill=INK, width=4)
            d.polygon([(ax + gap - 10, top + 66), (ax + gap - 2, top + 75),
                       (ax + gap - 10, top + 84)], fill=INK)

    # 底部：礼让与用途
    y = top + 190
    d.rounded_rectangle([MARGIN, y, 1800 - MARGIN, y + 110], radius=12, fill=LIGHT)
    text(d, (MARGIN + 24, y + 16), "礼让与边界", size=19, bold=True)
    text(d, (MARGIN + 24, y + 50),
         f"翻页之间固定停 1.2 s，只抓目录页（{stats['pages']} 页 / 每页 20 条），不碰用户数据、不抓详情页；"
         f"整轮 {stats['requests']} 次请求、{stats['seconds']} 秒，用途仅课程实验。",
         size=17, fill=MUTED)

    # 底部：实际数字
    y2 = y + 130
    facts = [("抓到条目", f"{stats['items']}"), ("重复", f"{stats['dup']}"),
             ("脏数据", f"{stats['bad']}"), ("请求次数", f"{stats['requests']}"),
             ("总耗时", f"{stats['seconds']} s")]
    w = (1800 - 2 * MARGIN) // len(facts)
    for i, (k, v) in enumerate(facts):
        x = MARGIN + i * w
        text(d, (x, y2 + 6), v, size=30, bold=True, fill=ACCENT)
        text(d, (x, y2 + 46), k, size=16, fill=MUTED)
    footer(d, "图 1  抓取—存储—展示的完整链路与合规关卡", 1800, h)
    return save(img, out)


# ---------------------------------------------------------------------------
# 第 08 讲：四版提示词的要素矩阵
# ---------------------------------------------------------------------------
def prompt_matrix_figure(rows: list, out: str) -> str:
    """rows = [(版本, 名称, [是否含: 角色/格式/数量约束/思维链/JSON/示例], token 估算)]"""
    cols = ["角色设定", "输出格式", "数量约束", "思维链", "JSON 结构", "少样本示例"]
    row_h = 92
    h = HEADER + 70 + len(rows) * row_h + 60
    img, d = canvas(1800, h)
    header(d, "四版提示词，各自加了什么要素",
           "横轴是要素，纵轴是版本 —— 每一版只在前一版的基础上动一个变量")

    x0 = MARGIN + 430
    col_w = (1760 - x0) // len(cols)
    y0 = HEADER + 70
    for j, c in enumerate(cols):
        text(d, (x0 + j * col_w + col_w // 2, y0 - 44), c, size=18, bold=True, anchor="ma")
        d.line([x0 + j * col_w + 8, y0 - 18, x0 + (j + 1) * col_w - 8, y0 - 18], fill=INK, width=1)

    for i, (vid, name, flags, toks) in enumerate(rows):
        y = y0 + i * row_h
        d.rectangle([MARGIN, y, 1760, y + row_h - 8], fill=LIGHT if i % 2 == 0 else WHITE)
        text(d, (MARGIN + 18, y + 14), vid, size=24, bold=True, fill=ACCENT)
        text(d, (MARGIN + 80, y + 16), name, size=18)
        text(d, (MARGIN + 80, y + 44), f"约 {toks} 字", size=15, fill=MUTED)
        for j, ok in enumerate(flags):
            cx = x0 + j * col_w + col_w // 2
            cy = y + row_h // 2 - 6
            if ok:
                d.ellipse([cx - 15, cy - 15, cx + 15, cy + 15], fill=GREEN)
                d.line([cx - 6, cy, cx - 1, cy + 6], fill=WHITE, width=4)
                d.line([cx - 1, cy + 6, cx + 7, cy - 6], fill=WHITE, width=4)
            else:
                d.ellipse([cx - 13, cy - 13, cx + 13, cy + 13], outline=(203, 213, 225), width=3)

    footer(d, "图 1  四版提示词的要素构成（● 表示包含）", 1800, h)
    return save(img, out)


# ---------------------------------------------------------------------------
# 第 08 讲：得分对比
# ---------------------------------------------------------------------------
def score_bars_figure(rows: list, out: str) -> str:
    """堆叠柱：完整性×4 + 准确性×4 + 格式×2"""
    h = 800
    img, d = canvas(1800, h)
    header(d, "同一任务、同一模型，只换提示词：分数差在哪",
           "总分 = 完整性×4 + 准确性×4 + 格式×2（满分 100）；每段是一部分的贡献")

    top = HEADER + 80
    base_y = top + 400
    max_h = 380
    parts = [("完整性", "#2563EB", 4), ("准确性", "#059669", 4), ("格式", "#F59E0B", 2)]
    colors = [ACCENT, GREEN, ACCENT2]

    n = len(rows)
    slot = 1760 // n
    for i, r in enumerate(rows):
        cx = MARGIN + slot * i + slot // 2
        y = base_y
        for (label, _hexc, w), color, key in zip(parts, colors,
                                                 ("completeness", "accuracy", "format")):
            seg = r[key] * w / 100 * max_h
            d.rectangle([cx - 66, y - seg, cx + 66, y], fill=color)
            if seg > 30:
                text(d, (cx, y - seg / 2), f"{r[key] * w:.0f}", size=17, fill=WHITE,
                     bold=True, anchor="mm")
            y -= seg
        text(d, (cx, base_y - (r["total"] / 100 * max_h) - 46), f"{r['total']:.0f}",
             size=30, bold=True, fill=INK, anchor="ma")
        text(d, (cx, base_y + 18), r["version"], size=21, bold=True, anchor="ma")
        short = r["name"].replace("（迭代）", "").strip()
        text(d, (cx, base_y + 48), short[:11], size=15, fill=MUTED, anchor="ma")

    d.line([MARGIN, base_y, 1760, base_y], fill=INK, width=2)
    # 图例
    lx = MARGIN
    for (label, _c, w), color in zip(parts, colors):
        d.rectangle([lx, top - 40, lx + 26, top - 20], fill=color)
        text(d, (lx + 34, top - 42), f"{label}（{w * 10} 分）", size=16, fill=MUTED)
        lx += 250
    footer(d, "图 2  四版提示词的得分构成", 1800, h)
    return save(img, out)


# ---------------------------------------------------------------------------
# 第 08 讲：同一条待办的四种写法
# ---------------------------------------------------------------------------
def wording_evolution_figure(rows: list, out: str) -> str:
    """rows = [(版本, 对这一条待办的写法, 得分标记)]"""
    row_h = 168
    h = HEADER + 70 + len(rows) * row_h + 40
    img, d = canvas(1800, h)
    header(d, "同一条待办，被四版提示词写成了什么样",
           "以「支付联调」这条为例：从「能看懂」到「能直接执行、能核对」")

    top = HEADER + 70
    for i, (vid, line, tag) in enumerate(rows):
        y = top + i * row_h
        color = GREEN if tag == "好" else (ACCENT2 if tag == "差" else MUTED)
        d.rounded_rectangle([MARGIN, y, 1760, y + row_h - 22], radius=12,
                            fill=LIGHT, outline=color, width=3)
        text(d, (MARGIN + 24, y + 14), vid, size=19, bold=True, fill=color)
        tag_text = {"好": "可直接执行", "差": "缺负责人和截止时间"}.get(tag, "可核查，但多了一条")
        text(d, (MARGIN + 320, y + 16), tag_text, size=15, fill=MUTED)
        # 中文近似等宽：每行 52 字，最多 3 行
        per_line = 52
        for j, k in enumerate(range(0, len(line), per_line)):
            if j >= 3:
                break
            text(d, (MARGIN + 24, y + 48 + j * 30), line[k:k + per_line], size=17)
    footer(d, "图 3  同一条待办在四版提示词下的表述", 1800, h)
    return save(img, out)
