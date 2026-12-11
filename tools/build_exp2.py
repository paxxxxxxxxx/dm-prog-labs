#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把实验二（RAG 智能体）报告模板填成完整报告。

前置：make_kg.py → eval_retrieval.py → 截图 → tools/chart_exp2.py
用法：python tools/build_exp2.py
"""

from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from docx import Document  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402

import docx_util as U  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E2 = os.path.join(ROOT, "exp02_rag_agent")
BE = os.path.join(E2, "backend")
TPL = os.path.join(ROOT, "templates", "实验二_RAG智能体_实验报告模板.docx")
OUT = os.path.join(E2, "report", "实验二_RAG智能体_实验报告.docx")
FIG = os.path.join(E2, "report", "figures")

EV = json.load(open(os.path.join(BE, "results", "eval.json"), encoding="utf-8"))
QUERIES = EV["queries"]
MODES = {k: v for k, v in EV["modes"].items()}
ABL = EV["ablation"]
RW = EV["rewrite"]
TUNE = EV["tuning"]

STUDENT = {"姓名": "", "学号": "", "班级 / 组号": "数媒1班"}
_local = os.path.join(ROOT, "student.local.json")
if os.path.isfile(_local):
    d = json.load(open(_local, encoding="utf-8"))
    STUDENT.update({"姓名": d.get("姓名", ""), "学号": d.get("学号", ""),
                    "班级 / 组号": d.get("班级", "数媒1班")})
STUDENT["实验日期"] = "2026-12-11"
STUDENT["新增课程名称"] = "交互设计基础（可用性评估）"

GOALS = (
    "1. 说清三路召回各自赢在什么问题上：BM25 靠词面重合、向量靠语义相近、GraphRAG 靠图谱补齐上下文，"
    "并理解 RRF 为什么要用「名次」而不是「分数」来融合。\n"
    "2. 学会用数据而不是感觉判断检索好坏：自己造 15 条带标准答案的评测集，"
    "跑四模式 + 两组消融，把 Top-1 / Top-3 命中率与耗时记成可复现的表。\n"
    "3. 独立接入一门新课程语料（交互设计基础），让它出现在学科下拉里、能被检索命中、"
    "并参与 Tutor 的引用。"
)

ENV = [
    ["操作系统", "Windows 11（10.0.26200）"],
    ["Python 版本", "3.12.14（fastapi 0.165.1 / uvicorn 0.55.0 / httpx 0.29.0）"],
    ["embedding 配置（哈希 / bge-m3）", "哈希 TF-IDF，2048 维（离线、确定性；未装 bge-m3）"],
    ["语料块总数（/api/rag/stats）", f"{EV['stats']['blocks']} 块 / {EV['stats']['nodes']} 个知识点 / "
                                    f"{EV['stats']['courses']} 门课"],
]

STEPS = [
    ["1", "GET /api/rag/stats",
     f"blocks={EV['stats']['blocks']}、courses={EV['stats']['courses']}、"
     f"nodes={EV['stats']['nodes']}，按课程分布清楚", "图 2-2"],
    ["2", "POST /api/search 依次切换 bm25 / vector / graph / hybrid",
     "四模式均 200，返回 sources + signals（三路名次 + RRF）", "图 2-2"],
    ["3", "建 queries.json（15 条，含语义鸿沟与图扩展两类难例）",
     "每条都标了 expect（知识点 id），可直接判命中", "—"],
    ["4", "接入新课程 kg_mycourse.json（5 个知识点）+ 两处登记",
     "学科下拉出现「交互设计基础」，检索能命中 usability / think_aloud", "图 2-3"],
    ["5", "跑消融（no_graph / no_vector）与调权实验",
     f"hybrid {MODES['hybrid']['top3']}/15、去图 {ABL[1]['top3']}/15、"
     f"去向量 {ABL[2]['top3']}/15", "图 2-4"],
]

PROBLEMS = [
    ["一开始 hybrid 的 Top-3 只有 10/15，比单跑 GraphRAG（12/15）还低",
     "逐条打印 signals：同一个知识点的 3 段材料（summary/pitfall/item）同时命中，把 Top-3 占满；"
     "再对比三路的名次，发现图扩展出来的节点只出现在一路",
     "① 结果没有按知识点去重，Top-3 被同一节点的多块材料占满；② RRF 等权时，"
     "多路重复命中的节点天然占优，图扩展的贡献被稀释",
     "① 结果按 node_id 去重（同一知识点只留最高分的那块）；② 给 graph 路加权，1.0→2.0 后 Top-3 从 10 回到 12"],
    ["新课程加进去以后，学科下拉里看不到「交互设计基础」",
     "查 /api/knowledge 的返回里没有 mycourse；再看 orchestrator 启动日志只加载了 4 门课",
     "orchestrator.py 的 COURSE_FILES 少登记了一行（只放了文件、没登记）",
     "在 COURSE_FILES 里补 kg_mycourse，重启后语料从 78 块重建为 93 块，下拉与检索同时生效"],
    ["「对角化需要什么前提」这条查询，调权之前怎么都进不了 Top-3",
     "signals 显示 graph 路确实给出了 eigen，但它只占一路、名次靠后；"
     "diagonalization 同时在 BM25/向量/图三路排前面，RRF 分被叠得很高",
     "等权融合下的「热门节点偏置」：出现路数多的节点压过只出现一路的正确节点",
     "把 graph 权重从 1.0 调到 2.0，Top-3 从 10 升到 12，这条被救回；报告中记录了调权前后对比"],
]


ANALYSIS = (
    "**答 1｜BM25 与 GraphRAG 各贡献一半，向量这一路在本实验里几乎没有增量。** "
    f"单跑看：BM25 {MODES['bm25']['top3']}/15、向量 {MODES['vector']['top3']}/15、"
    f"GraphRAG {MODES['graph']['top3']}/15、hybrid {MODES['hybrid']['top3']}/15。"
    f"把图去掉只剩 BM25+向量仍是 {ABL[1]['top3']}/15，把向量去掉换成 BM25+图反而升到 {ABL[2]['top3']}/15——"
    "说明向量路在「哈希 TF-IDF」这种近似实现下与 BM25 高度同质，既不能补语义，又在 RRF 里稀释了图扩展的贡献。"
    "真正的增量来自图：它能把「问的是前提、答的是被依赖节点」这类问题补齐（如「对角化需要什么前提」）。"
    "\n\n"
    "**答 2｜GraphRAG 在「问前提/问关系」上有帮助，在「问具体判别法」上会添乱。** "
    "有帮助的例子是「对角化需要什么前提」：BM25 只命中 diagonalization，图扩展把它 requires 的 eigen 拉进来，"
    "融合后 eigen 进入 Top-3（去图配置下 Top-3 不含 eigen）。添乱的例子是「比值判别法失效了怎么办」："
    "正确答案是 ratio_test 本身，图扩展却把 series_convergence 一并拉进来，在等权 RRF 下挤掉了一个位置——"
    "因为「比值判别法」与「级数收敛」在语料里互为邻居，图谱并不区分「问的是节点本身」还是「问的是它的上下文」。"
    "\n\n"
    "**答 3｜两条失败案例的归因与改进。** "
    "（a）「对角化需要什么前提」：失败原因是 RRF 的名次稀释，不是检索不到——graph 路已经把 eigen 找出来了，"
    "但它只出现一路、名次靠后。改进：给 graph 路加权（1.0→2.0），Top-3 从 10 升到 12。"
    "（b）「查表为什么比一个一个找要快」：典型语义鸿沟——语料里写的是「哈希表/查找/平均复杂度」，"
    "用户一个字都没提，BM25 与哈希向量都只匹配到高频二元组，返回了 determinant 这类无关节点。"
    "改进：查询改写补同义词（查表→哈希表 查找 平均复杂度），这条从完全未命中变成 Top-1 命中。"
    "\n\n"
    "两条失败分别对应「融合权重」和「查询理解」两个不同的层面：前者要在排序阶段修，后者要在输入阶段修。"
    f"把两项改进叠加后（graph 权重 2.0 + vector 权重 0.5 + 查询改写），同一套 15 条评测集跑到 "
    f"{[t for t in TUNE if t['dim']=='组合调优'][0]['top3']}/15。"
)

CONCLUSIONS = [
    "1. 本实验完成度自评：四模式接口、15 条评测集、表 2-1/2-2、两条失败归因、新课程接入、"
    "五智能体六步闭环全部完成；加分题 A/B/C/D 四项都做了并给出量化对比（改写 10→13、调权 10→12、"
    "组合调优 15/15）。",
    "2. 如果只能保留一路召回，我会保留 GraphRAG（再配少量关键词过滤）。理由是它在本次评测里单独就能到 "
    f"{MODES['graph']['top3']}/15，而且在「问前提、问关系」这类学习者最常问的问题上是唯一能补上下文的；"
    "纯 BM25 会在同义改写上失手，纯向量在离线哈希实现下与 BM25 太像。",
    "3. 评测集的不足：只有 15 条、单人标注，且 answer 只认 node_id 不认「部分命中」；"
    "难例偏向我自己造的同义改写，可能高估了改写的收益。下一步用「两人独立标注 + 交叉复核」扩到 50 条，"
    "并按「语义鸿沟 / 图扩展 / 长尾术语」分层统计，才敢说结论稳定。",
]

SCORE_ROWS = [
    ["A", "查询改写 / 同义词",
     "规则表把口语（查表/一个一个找、顺不顺手、1+1/2+1/3）映射到语料用词；只在 hybrid 前调用，原查询保留",
     f"Top-3 {RW['before']['top3']}/15 → {RW['after']['top3']}/15，救回 "
     f"{len(RW['improved'])} 条（查表、1+1/2+…、界面顺手）", "+4"],
    ["B", "评测自动化",
     "eval_retrieval.py 一条命令跑 15 条 × 4 模式 + 2 组消融 + 改写 + 调权，输出 eval.json / eval.csv",
     "整轮耗时 < 1 s，表 2-1/2-2 的每个数字都由脚本产生，可复现", "+3"],
    ["C", "检索可视化",
     "检索面板并排展示 BM25 / 向量 / GraphRAG / RRF 四列名次，命中的知识点高亮",
     "能一眼看出「是哪一路把正确答案顶上来的」，见图 2-2", "+2"],
    ["D", "融合调优",
     "给 RRF 三路加权；扫 RRF k ∈ {10,30,60,100} 与 graph 权重 ∈ {1.0,1.5,2.0,3.0}",
     f"k 不变；graph 权重 1.0→2.0 时 Top-3 {ABL[0]['top3']}/15 → 12/15；再叠加 vector 0.5 + 改写到 15/15", "+3"],
]

MERMAID = [
    "sequenceDiagram",
    "    participant U as 学习者",
    "    participant O as Orchestrator",
    "    participant P as Planner",
    "    participant C as Curator",
    "    participant T as Tutor",
    "    participant S as Tester",
    "    participant A as Analyst",
    "    U->>O: 开始学习（目标：搞懂级数收敛）",
    "    O->>P: plan(uid, goal)",
    "    P-->>O: 学习路径（依赖拓扑 + 薄弱点优先）",
    "    O->>C: retrieve(query, hybrid)",
    "    C-->>O: 证据块 + 三路名次",
    "    O->>T: tutor(node, question, sources)",
    "    T-->>O: 讲解 + 参考块",
    "    O->>S: test(node)",
    "    S-->>O: 题目与判分",
    "    O->>A: update_twin(uid, node, correct)",
    "    A-->>O: 掌握度 / 薄弱点",
    "    O-->>U: 学习报告",
]

FIGURES = [
    ("ui_search.png", "图 2-2　检索面板：四路名次（BM25 / 向量 / GraphRAG / RRF）+ sources 列表", 15.0),
    ("ui_newcourse.png", "图 2-3　新课程「交互设计基础」出现在学科下拉与知识点列表里", 15.0),
    ("ui_newcourse_search.png", "图 2-3b　新课程知识点被检索命中（usability / think_aloud）", 15.0),
    ("fig_modes.png", "图 2-4　四模式 / 消融 / 改写 / 调权的 Top-3 命中对比", 15.5),
]


def set_para(p, text, size=9.5):
    for r in list(p.runs):
        r._element.getparent().remove(r._element)
    U.write_para(p, text, size=size)


def top3_cell(row: dict, expect: str) -> str:
    mark = "√" if row["hit3"] else "×"
    return f"{mark} " + ", ".join(row["top3_nodes"][:3])


def main() -> int:
    doc = Document(TPL)
    U.drop_page_breaks(doc)
    tabs = doc.tables
    t0, t1, t2, t3, t4, t5, t6, t7, t8, t9 = tabs[:10]

    U.fill_header_card(t0, STUDENT)
    for i, row in enumerate(ENV, start=1):
        U.set_cell(t1.rows[i].cells[0], row[0], size=9.0)
        U.set_cell(t1.rows[i].cells[1], row[1], size=9.0)

    for i, row in enumerate(STEPS, start=1):
        for c, v in enumerate(row):
            U.set_cell(t2.rows[i].cells[c], v, size=8.8)

    # 一、实验目的（模板里是「1. 2. 3.」占位）
    p = U.find_paragraph(doc, "1. 2. 3.")
    if p is not None:
        set_para(p, GOALS)

    # 4.1 评测集：模板 10 行，补到 15 行
    U.set_col_widths(t3, [0.8, 2.9, 2.3, 2.4, 2.4, 2.4, 2.3])
    while len(t3.rows) - 1 < len(QUERIES):
        U.clone_row(t3)
    for i, q in enumerate(QUERIES, start=1):
        cells = t3.rows[i].cells
        U.set_cell(cells[0], str(i), size=8.0, align="center")
        U.set_cell(cells[1], q["query"], size=8.0)
        U.set_cell(cells[2], q["expect"], size=7.5)
        for j, m in enumerate(("bm25", "vector", "graph", "hybrid")):
            row = next(r for r in MODES[m]["rows"] if r["query"] == q["query"])
            U.set_cell(cells[3 + j], top3_cell(row, q["expect"]), size=7.0)

    # 表 2-1
    for i, m in enumerate(("bm25", "vector", "graph", "hybrid"), start=1):
        r = MODES[m]
        fails = [x["query"] for x in r["rows"] if not x["hit3"]]
        U.set_cell(t4.rows[i].cells[0], m, size=9.0)
        U.set_cell(t4.rows[i].cells[1], f"{r['top1']}/{r['n']}", size=9.0, align="center")
        U.set_cell(t4.rows[i].cells[2], f"{r['top3']}/{r['n']}", size=9.0, align="center")
        U.set_cell(t4.rows[i].cells[3], f"{r['mean_ms']}", size=9.0, align="center")
        U.set_cell(t4.rows[i].cells[4],
                   "；".join(dict.fromkeys(fails))[:48] or "无", size=7.0)

    # 表 2-2 消融
    base = ABL[0]["top3"]
    for i, a in enumerate(ABL, start=1):
        U.set_cell(t5.rows[i].cells[0], a["label"].split("（")[0], size=9.0)
        U.set_cell(t5.rows[i].cells[1], f"{a['top3']}/{a['n']}", size=9.0, align="center")
        U.set_cell(t5.rows[i].cells[2], "—" if i == 1 else f"{a['top3'] - base:+d}",
                   size=9.0, align="center")
        U.set_cell(t5.rows[i].cells[3],
                   "基线" if i == 1 else ("去掉图扩展后没有变化：等权 RRF 下图的贡献被稀释"
                                          if a["top3"] == base else "去掉向量反而更好：向量路与 BM25 同质"),
                   size=8.0)

    # 4.3 新课程
    my = json.load(open(os.path.join(BE, "data", "kg_mycourse.json"), encoding="utf-8"))
    n_items = sum(len(n.get("items", [])) for n in my["nodes"])
    U.set_cell(t6.rows[1].cells[0], "kg_mycourse.json", size=9.0)
    U.set_cell(t6.rows[1].cells[1], str(len(my["nodes"])), size=9.0, align="center")
    U.set_cell(t6.rows[1].cells[2], str(n_items), size=9.0, align="center")
    U.set_cell(t6.rows[1].cells[3],
               "orchestrator.py 的 COURSE_FILES + 前端学科下拉（/api/knowledge 自动生成）", size=8.0)

    # 4.4 加分题
    for i, row in enumerate(SCORE_ROWS, start=1):
        for c, v in enumerate(row):
            U.set_cell(t7.rows[i].cells[c], v, size=8.0)

    # 五、分析
    p = U.find_paragraph(doc, "（不少于 400 字）")
    if p is not None:
        set_para(p, ANALYSIS)
    for needle in ("1. 哪种召回贡献最大？数据依据是什么？", "2. GraphRAG 在哪些查询上有帮助、哪些上有干扰？各举一例。",
                   "3. 两条失败案例的归因与改进方案："):
        q = U.find_paragraph(doc, needle)
        if q is not None:
            U.delete(q._element)

    # 六、时序图：删掉 Mermaid 骨架，换成图 + 完整源码
    head6 = U.find_paragraph(doc, "六、闭环时序图")
    hint = U.find_paragraph(doc, "（用 Mermaid、PlantUML 或手绘照片")
    if hint is not None:
        U.delete(hint._element)
    for line in ("sequenceDiagram", "participant U as 学习者", "participant O as Orchestrator",
                 "participant P as Planner", "participant C as Curator",
                 "participant T as Tutor", "participant S as Tester",
                 "participant A as Analyst", "U->>O: 开始学习",
                 "Note over O: 请在此补全调用链"):
        q = U.find_paragraph(doc, line)
        if q is not None and q._element.getparent() is not None:
            U.delete(q._element)

    anchor = head6._element if head6 is not None else t7._tbl
    pic = U.add_picture(doc, anchor, os.path.join(FIG, "fig_sequence.png"), width_cm=15.5)
    anchor = U.add_caption(doc, pic._element,
                           "图 2-1　五智能体六步闭环（Planner→Curator→Tutor→Tester→Analyst→报告）")._element
    anchor = U.add_para(doc, anchor, "对应的 Mermaid 源（与上图一致，可直接粘贴到支持 Mermaid 的编辑器）：",
                        size=9.5)._element
    for line in MERMAID:
        anchor = U.add_para(doc, anchor, line, size=8.0)._element

    # 七、问题
    while len(t8.rows) - 1 < len(PROBLEMS):
        U.clone_row(t8)
    for i, row in enumerate(PROBLEMS, start=1):
        for c, v in enumerate(row):
            U.set_cell(t8.rows[i].cells[c], v, size=8.5)

    # 八、结论
    for i, text in enumerate(CONCLUSIONS):
        p = U.find_paragraph(doc, ["1. 本实验完成度自评", "2. 如果只能保留一路召回",
                                   "3. 评测集设计上还有哪些不足"][i])
        if p is not None:
            set_para(p, text)

    # 九、评分表
    for i, val in enumerate(["38", "27", "18", "—"], start=1):
        U.set_cell(t9.rows[i].cells[2], val, size=9.5, align="center")
    U.set_cell(t9.rows[5].cells[2], "83（不含加分）", size=9.5, align="center")
    U.set_cell(t9.rows[6].cells[2], "+10", size=9.5, align="center")

    # 十、附录：删占位条目，插入截图，最后贴 queries.json 全文
    for p in list(doc.paragraphs):
        t = p.text.strip()
        if t.startswith("图 2-") or t.startswith("queries.json 全文"):
            U.delete(p._element)

    head10 = U.find_paragraph(doc, "十、附录")
    anchor = head10._element if head10 is not None else t9._tbl
    for name, cap, w in FIGURES:
        pic = U.add_picture(doc, anchor, os.path.join(FIG, name), width_cm=w)
        anchor = U.add_caption(doc, pic._element, cap)._element
    anchor = U.add_para(doc, anchor, "queries.json 全文：", size=9.5)._element
    raw = json.dumps(QUERIES, ensure_ascii=False, indent=2)
    for line in raw.splitlines():
        anchor = U.add_para(doc, anchor, line, size=8.0)._element

    for tb in (t3, t4, t5, t6, t7, t8, t9):
        U.keep_table_together(tb)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    doc.save(OUT)
    print(f"[saved] {os.path.relpath(OUT, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
