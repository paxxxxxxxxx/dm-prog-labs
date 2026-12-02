#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把第 08 讲实验报告模板填成完整报告。

先跑过：score.py → tools/make_figures_l68.py
用法：
    python tools/build_lab8.py
"""

from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from docx import Document  # noqa: E402

import docx_util as U  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L8 = os.path.join(ROOT, "lab08_prompt_compare")
TPL = os.path.join(ROOT, "templates", "第08讲-三种提示词策略对比-实验报告.docx")
OUT = os.path.join(L8, "report", "第08讲-三种提示词策略对比-实验报告.docx")
FIG = os.path.join(L8, "report", "figures")

STUDENT = {"班级": "", "姓名": "", "学号": "", "日期": ""}
_local = os.path.join(ROOT, "student.local.json")
if os.path.isfile(_local):
    with open(_local, encoding="utf-8") as f:
        STUDENT.update(json.load(f))
STUDENT["日期"] = "2026-12-02"

SC = json.load(open(os.path.join(L8, "results", "score.json"), encoding="utf-8"))
ROWS = {r["version"]: r for r in SC["rows"]}

GOALS = [
    "1. 掌握五种提示词要素在同一个任务上的具体写法：角色、约束、输出格式、少样本、思维链——"
    "并且做到每迭代一版只改一个变量。",
    "2. 用一套可执行的标准给输出打分：把「完整性 / 准确性 / 格式」拆成可自动判定的规则，"
    "任何人跑同一个脚本都得到同样的分数，而不是凭感觉说「这版更好」。",
    "3. 从分数差里指出哪些要素真正有效，并把最优版整理成一份同学能直接套用的模板。",
]

ENV = [
    "自备笔记本：Windows 11（10.0.26200），Intel 处理器 24 线程，内存 15.7 GB。",
    "同一对话大模型（DeepSeek，同一会话内、温度等参数保持默认）；Python 3.12.14 与自写脚本 "
    "score.py、make_figures_l68.py 负责打分与出图。",
    "素材：自写的约 800 字会议记录（meeting_notes.md）、4 版提示词、4 份输出、"
    "标准答案 gold.json、评分结果 results/score.json 与 score.csv。",
]

STEPS = [
    ("准备任务素材",
     "写 800 字会议记录；刻意放入 5 条真待办 + 3 类干扰项（被否的换框架提议、行政报销、计划性事项）",
     "meeting_notes.md：5 条待办分属李雯/赵启/王倩/陈昊/全体，各有明确截止日期"),
    ("先定评分标准，再写提示词",
     "把三项标准写成可执行规则：完整性=关键词命中×2、准确性=10−错日期1.5/错人1.5/多出1、"
     "格式=JSON可解析4+字段齐3+条数对3；权重 40/40/20",
     "score.py 落盘，gold.json 给出标准答案与允许的人名/日期白名单"),
    ("v1 零样本",
     "提示词只有一句：「把下面的会议记录总结成 5 条待办。」",
     f"{ROWS['v1']['items']} 条，无负责人、无日期；混入「收集发票报销」，漏掉「周报」→ "
     f"完整 {ROWS['v1']['completeness']} / 准确 {ROWS['v1']['accuracy']} / 格式 {ROWS['v1']['format']}"),
    ("v2 角色+格式+约束",
     "项目经理角色 + 固定格式「- [负责人] 事项（MM-DD）」+ 5 条硬约束（人名必须来自原文、"
     "相对时间按 11-18 换算、一条一个动作、只输出 5 行）",
     f"{ROWS['v2']['items']} 条全部正确，负责人与日期无一错 → "
     f"完整 {ROWS['v2']['completeness']} / 准确 {ROWS['v2']['accuracy']} / 格式 {ROWS['v2']['format']}"),
    ("v3 思维链+JSON",
     "要求先按 5 步内部分析（找动作句→定负责人→换算时间→剔除干扰→排序取前 5），再只输出 JSON，"
     "每条带 source 原文片段",
     f"内容更全、可核查，但输出 {ROWS['v3']['items']} 条（多捞了「林可下周三联调」）→ "
     f"完整 {ROWS['v3']['completeness']} / 准确 {ROWS['v3']['accuracy']} / 格式 {ROWS['v3']['format']}"),
    ("v4 只改一个变量：加一个示例",
     "在 v3 基础上只追加 1 个少样本示例，示例里同时演示「相对时间换算」和「剔除被否提议」",
     f"回到 {ROWS['v4']['items']} 条，且保留 source 字段 → "
     f"完整 {ROWS['v4']['completeness']} / 准确 {ROWS['v4']['accuracy']} / 格式 {ROWS['v4']['format']}"),
    ("自动打分",
     "python score.py；两套解析器（JSON 直解 / Markdown 正则），按 gold.json 逐条比对",
     "输出 results/score.json 与 score.csv；四版总分 "
     + " / ".join(f"{ROWS[v]['total']:.0f}" for v in ("v1", "v2", "v3", "v4"))),
    ("人工抽查 source 是否真在原文",
     "把 v4 的 5 条 source 逐条回原文检索",
     "5/5 命中，无编造；对比 v1 的「确保 Beta 上线可用」是改写而非原文，说明 source 字段本身就有防幻觉作用"),
]

RESULTS = (
    "四版在同一模型、同一任务、同一参数下生成，只改提示词。总分："
    f"v1 零样本 {ROWS['v1']['total']:.0f}、v2 角色+格式+约束 {ROWS['v2']['total']:.0f}、"
    f"v3 思维链+JSON {ROWS['v3']['total']:.0f}、v4 思维链+JSON+示例 {ROWS['v4']['total']:.0f}（满分 100）。\n"
    "最大的跃迁出现在 v1→v2（+32），来自「固定输出格式 + 明确的取舍约束」；"
    "v3 虽然内容更全，却因为多输出一条（6 条）被格式项扣分，反而低于 v2；"
    "v4 只增加一个示例就把条数校准回 5 条，同时保住了可核查的 source 字段。\n"
    "完整数据：results/score.json、score.csv；提示词与输出原文见 prompts/ 与 outputs/ 目录。"
)

SCORE_ROWS = [
    [v, ROWS[v]["name"], f"{ROWS[v]['completeness']:.1f}", f"{ROWS[v]['accuracy']:.1f}",
     f"{ROWS[v]['format']:.1f}", f"{ROWS[v]['total']:.0f}"]
    for v in ("v1", "v2", "v3", "v4")
]

PROBLEMS = [
    ("v1 把「收集打印物料发票、月底报销」当成了待办，反而漏掉了「提交周报」",
     "零样本只看到「有动作」的句子，分不清「项目待办」和「行政杂事」；"
     "而「周报」写成了「全体成员……发到周敏邮箱」，主体是「全体」，容易被忽略",
     "在 v2 的约束里明确写「负责人必须是人名，不许写团队/相关同学」，并在评分脚本里对"
     "「混入标准答案以外的待办」每条约扣 1 分——把这类错误从「感觉不对」变成可计分的错误"),
    ("v3 输出了 6 条，多出「林可下周三跟着陈昊做接口联调」",
     "思维链第 1 步要求「逐句扫描所有谁要做什么」，它把这条计划性事项也捞了进来；"
     "第 4 步只说剔除「被否决的提议、纯行政报销」，没覆盖「计划尚未落到人头」这一类",
     "不改描述、只加一个示例（v4）：示例里演示「提议被否 → 不输出待办」，模型立刻把边界校准回来，"
     "条数从 6 回到 5——说明边界类规则用示例教比用文字描述更可靠"),
    ("四版输出格式不统一（Markdown 列表 / JSON），没法直接比较",
     "v1、v2 是自然语言列表，v3、v4 是 JSON；如果人工誊到表格里，抄错一个数字就会污染结论",
     "在 score.py 里写两套解析器：.json 直接 json.loads 并校验 owner/task/due 三字段，"
     ".md 用正则逐行解析并统计「带负责人和日期的行数占比」作为格式分——机器读，人只核对最终表"),
]

CONCLUSIONS = [
    "1. 有效要素排序（按本次分数差）：**输出格式模板 > 明确的取舍规则/示例 > 角色设定**。"
    "v1→v2 一次拿到 +32 分，几乎全部来自「固定成 [负责人] 事项（日期）」和「必须来自原文」这两条；"
    "角色设定（项目经理）很难单独衡量，它与格式捆绑出现。",
    "2. 思维链不是分数万能药：v3 让输出更「全」、还带来可核查的 source 字段，但「全」不等于「对」——"
    "多出的第 6 条直接扣掉格式分。思维链真正的价值是**可验证**（每条能回原文核对），而不是更高分。",
    "3. 评分必须可执行：把完整性、准确性、格式拆成关键词命中、字段校验、条数校验之后，"
    "同一份 gold.json 跑出来的分数是确定的；这比「三份输出都挺好」有用得多，因为差异被定位到了具体条目。",
    "4. 公平对比的前提是「只改一个变量」：四版用的是同一模型、同一任务、同一参数，"
    "v4 相对 v3 只多了一个示例——所以 v3→v4 的 +10 分可以明确归因到「示例」这一个变量。",
    "5. 拓展：把 v4 提炼成 prompts/template_meeting_todo.md，同学只要替换会议记录就能用；"
    "下一步可以把这个模板套到「周报生成」「需求评审纪要」上，验证它在别的任务上是否同样有效。",
]


def main() -> int:
    doc = Document(TPL)
    U.drop_page_breaks(doc)
    t0, t1, t2, t3, t4, t5, t6, t7 = doc.tables[:8]
    U.fill_header_card(t0, STUDENT)

    for i, g in enumerate(GOALS):
        U.set_cell(t1.rows[i].cells[0], g, size=10.5)
    for i, v in enumerate(ENV):
        U.set_cell(t2.rows[i].cells[1], v, size=10.5)
    for i, (op, params, res) in enumerate(STEPS, start=1):
        row = t3.rows[i]
        U.set_cell(row.cells[1], op, size=9.5)
        U.set_cell(row.cells[2], params, size=9.5)
        U.set_cell(row.cells[3], res, size=9.5)
    U.keep_table_together(t3)

    # 模板里的提示语删掉
    for needle in ("（对照实验指南的「实验目标」", "（按实验指南的步骤记录",
                   "（粘贴 2–4 张关键截图", "（至少记录 1 个真实问题",
                   "（结论回答实验目标", "（在此粘贴关键截图"):
        p = U.find_paragraph(doc, needle)
        if p is not None:
            U.delete(p._element)

    # 四、结果
    from docx.oxml.ns import qn
    U.set_cell(t4.rows[0].cells[0], RESULTS, size=9.5)
    trPr = t4.rows[0]._tr.trPr
    if trPr is not None:
        for h in trPr.findall(qn("w:trHeight")):
            trPr.remove(h)

    tbl = U.add_table(doc, t4._tbl,
                      ["版本", "提示词策略", "完整性", "准确性", "格式", "总分"],
                      SCORE_ROWS, widths_cm=[1.4, 5.4, 2.2, 2.2, 2.2, 2.2], size=9.0)
    anchor = tbl._tbl
    figs = [("fig1_matrix.png", "图 1　四版提示词各自包含哪些要素（● 表示包含）", 16.0),
            ("fig2_scores.png", "图 2　四版得分构成：v2 的跃迁几乎全部来自格式项", 15.5),
            ("fig3_wording.png", "图 3　同一条待办在四版提示词下的表述差异", 15.5)]
    for name, cap, w in figs:
        pic = U.add_picture(doc, anchor, os.path.join(FIG, name), width_cm=w)
        anchor = U.add_caption(doc, pic._element, cap)._element

    p = U.find_paragraph(doc, "作品或数据文件路径")
    if p is not None and len(p.runs) >= 2:
        p.runs[1].text = ("dm-prog-labs/lab08_prompt_compare/（meeting_notes.md、prompts/ 5 份、"
                          "outputs/ 4 份、score.py、gold.json、results/；报告在本目录 report/ 下）")
        p.runs[1].font.color.rgb = U.RGBColor.from_string(U.INK)

    U.keep_table_together(t5)
    for i, (q, cause, fix) in enumerate(PROBLEMS, start=1):
        U.set_cell(t5.rows[i].cells[0], q, size=8.8)
        U.set_cell(t5.rows[i].cells[1], cause, size=8.8)
        U.set_cell(t5.rows[i].cells[2], fix, size=8.8)

    for i, text in enumerate(CONCLUSIONS[:len(t6.rows)]):
        U.set_cell(t6.rows[i].cells[0], text, size=9.5)

    # 七、提交物自查：把 □ 换成 √
    for needle in ("3 版提示词", "3 份输出与评分表", "一页改进结论"):
        for p in doc.paragraphs:
            if needle in p.text and p.runs and "□" in p.runs[0].text:
                p.runs[0].text = "√  "

    p = U.find_paragraph(doc, "其他附件")
    if p is not None and len(p.runs) >= 2:
        p.runs[1].text = ("git 仓库 dm-prog-labs（lab08_prompt_compare）；"
                          "可复用模板 prompts/template_meeting_todo.md 已附在仓库里")
        p.runs[1].font.color.rgb = U.RGBColor.from_string(U.INK)

    U.keep_table_together(t7)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    doc.save(OUT)
    print(f"[saved] {os.path.relpath(OUT, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
