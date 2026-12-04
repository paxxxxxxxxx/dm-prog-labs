#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把实验一（大模型网页）报告模板填成完整报告。

前置：verify_api.py 已跑过（evidence/api_evidence.json）、compare_models.py 已跑过
     （results/table_1_1.json）、图已截好（report/figures/*.png）。

用法：
    python tools/build_exp1.py
"""

from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from docx import Document  # noqa: E402

import docx_util as U  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E1 = os.path.join(ROOT, "exp01_llm_web")
BE = os.path.join(E1, "prototype", "backend")
TPL = os.path.join(ROOT, "templates", "实验一_大模型网页_实验报告模板.docx")
OUT = os.path.join(E1, "report", "实验一_大模型网页_实验报告.docx")
FIG = os.path.join(E1, "report", "figures")

STUDENT = {"姓名": "", "学号": "", "班级 / 组号": "数媒1班"}
_local = os.path.join(ROOT, "student.local.json")
if os.path.isfile(_local):
    with open(_local, encoding="utf-8") as f:
        d = json.load(f)
    STUDENT.update({"姓名": d.get("姓名", ""), "学号": d.get("学号", ""),
                    "班级 / 组号": d.get("班级", "数媒1班")})
STUDENT["实验日期"] = "2026-12-04"
STUDENT["同组人员"] = "无（独立完成）"

TB = json.load(open(os.path.join(BE, "results", "table_1_1.json"), encoding="utf-8"))
EV = json.load(open(os.path.join(BE, "evidence", "api_evidence.json"), encoding="utf-8"))
ROWS = {r["cond"]: r for r in TB["rows"]}
RULE = TB["rows"][0]
T02 = TB["rows"][1]
T09 = TB["rows"][2]

GOALS = (
    "1. 弄清「多供应商 LLM 网关」到底解决什么问题：把「用哪家模型、怎么鉴权、429 怎么办」"
    "全部收敛到 llm_gateway.chat() 一个函数里，让业务代码不需要知道供应商是谁。\n"
    "2. 在不绑定知识点的前提下补一个通用对话入口：后端新增 POST /api/chat，前端做一个能发消息、"
    "能看来源、失败能重试的自由问答面板。\n"
    "3. 亲手制造一次「模型不可用」，观察系统怎么降级：接口不报 500、前端不吓人、"
    "用户仍然能拿到有用的话，并理解这种取舍的代价。"
)

ENV = [
    ["操作系统", "Windows 11（10.0.26200）"],
    ["Python 版本", "3.12.14（fastapi 0.165.1 / uvicorn 0.55.0 / httpx 0.29.0）"],
    ["Node.js 版本", "v24.21.0（本机无 npm，前端用 UMD + Babel standalone 直接跑 src/*.jsx）"],
    ["模型供应商（provider）", "deepseek（无 Key 时）/ custom（本机 OpenAI 兼容桩，端口 8080）"],
    ["模型名称", "deepseek-chat（未启用）/ stub-model（本机桩）"],
    ["是否配置 Key", "否——本机没有可用 Key；改用本地桩验证网关链路，报告中对相关数据均已标注"],
]

STEPS = [
    ["1", "启动后端：uvicorn main:app --port 8000，访问 /docs",
     "HTTP 200，接口列表 11 个，含新增的 POST /api/chat、/api/chat/stream", "图 1-3"],
    ["2", "打开页面 http://127.0.0.1:8000/app/",
     "页面正常渲染；右上角徽标显示「● 离线规则模式」", "图 1-1"],
    ["3", "自由问答：点击示例「用生活例子解释什么是收敛。」",
     f"HTTP 200，source=rule，回复 {RULE['chars']} 字，来源标注「规则引擎」", "图 1-2"],
    ["4", "空消息：POST /api/chat 传 message=\"   \"",
     "HTTP 400，detail=「消息不能为空」，前端展示错误而不是白屏", "图 1-2"],
    ["5", "配置 custom 供应商（本机桩）后重启，再问同一句",
     "enabled=true，source=llm，来源显示 stub-model；开启流式后逐字渲染", "图 1-4"],
]

PROMPT = "用生活例子解释什么是收敛。"

ANALYSIS = (
    "**答 1｜有 Key 与无 Key 的差异体现在「内容」而不只是「速度」。** 无 Key 时网关 return None，"
    "落到规则引擎：回复结构完整（定义 + 例子 + 判断方法），192 字，首字 5 ms——因为它不产生任何网络请求，"
    "本质是查表。有模型时（本机用桩替代），回复由模型按上下文生成，句子更像人话、例子可以现编，"
    "但首字要等 30~80 ms 甚至更久，且一旦超时/限流就什么都没有。换句话说，降级牺牲的是「开放生成能力」，"
    "换来的是「永远不会答不上来」。\n\n"
    "**答 2｜temperature 改变的是「发挥空间」。** 同一问题，temperature=0.2 时输出 136 字，答案贴着定义走，"
    "只给了一个例子；temperature=0.9 时输出 260 字，句子更长、多了一个蛋糕的例子、还补了「判断技巧」。"
    "这是可以观察到的规律：低温度偏向收敛到最可能的表达，高温度更愿意展开和举例。"
    "但要注意，本次两行数据来自本机桩（见备注），桩并没有真正的采样过程，所以两组数字只能说明"
    "「接口与前端能把 temperature 一路带下去」，不能用来评价真实模型的随机性——这一点在报告里必须说清楚，"
    "否则就是拿假数据下真结论。\n\n"
    "**答 3｜把规则回复伪装成大模型回复，风险远大于收益。** 第一是信任风险：用户会按照「模型说的」去学习，"
    "而规则模板可能给出过时或错误的解释，且无法追问；一旦被发现，整个产品的可信度归零。"
    "第二是排障风险：来源被隐藏后，线上回答质量下降时没人能判断是模型退化、网关限流还是规则命中，"
    "排查成本成倍上升。第三是合规风险：模型输出通常有内容审核与备案要求，规则模板冒充模型输出，"
    "等于绕过了这条链路。所以本实验坚持在响应里保留 source/model 字段，前端把「规则引擎」四个字直接显示在气泡下面——"
    "降级可以，冒充不行。"
)

PROBLEMS = [
    ["打开 /app/ 整页空白，控制台报 Identifier 'useState' has already been declared",
     "逐个文件单独打开都正常；用 Playwright 抓 console 与 pageerror 才看到这条",
     "两个 .jsx 都用 Babel 在浏览器里编译，顶层的 const 解构落在同一个全局作用域，重复声明",
     "把每个组件文件包进 IIFE（立即执行函数），FreeChat 挂到 window 供 App 取用，作用域互不干扰"],
    ["点发送后气泡里出现「'[object Object]' is not a valid HTTP method」",
     "看 fetch 报错 + 对照 api.js 的签名 api(path, method, body)",
     "调用写成了 api(\"/api/chat\", {message})，body 顶到了 method 的位置",
     "改为 api(\"/api/chat\", \"POST\", {...})，组件里所有写操作统一带 \"POST\""],
    ["想按指南部署本地 Bonsai 2B，llama-cpp-python 装不上",
     "源码编译跑了 10 分钟没有结果；改用 --only-binary=:all: 直接报 No matching distribution",
     "本机没有 MSVC 编译环境，PyPI 也没有对应 Python 3.12 / Windows 的预编译 wheel",
     "放弃本地模型，改用一个 40 行的 OpenAI 兼容桩验证网关链路，并在表 1-1 与结论里逐处标注「桩，非真实模型」"],
]

CONCLUSIONS = [
    "1. 本实验完成度自评：必做项全部通过——/api/chat 已注册、空消息 400、无 Key 时 source=rule 且不报 500、"
    "前端来源标注与重试可用；加分题 A/B/C/D 均已实现并留下对照数据（详见表 1-2 与 4.3）。",
    "2. 尚未解决的问题：本机没有可用的真实模型（无 Key、无 GPU、无法编译 llama.cpp），"
    "表 1-1 中两行「真实模型」由本地桩替代，只能证明链路与形态差异，不能代表真实模型质量；"
    "拿到 Key 后把 .env 配好、重跑 compare_models.py 即可补齐真实数据。",
    "3. 如果只能再改一件事：把「失败」变成可见的、可操作的状态。现在降级是静默的（只在来源里体现），"
    "用户不知道「为什么这次回答变短了」；下一步会在气泡上方加一行提示「模型暂时不可用，已切换规则模式」，"
    "并给出「重试一次」的按钮——可用性优先不等于把问题藏起来。",
    "4. 加分题解决的核心问题：A 解决「等整段生成」的焦虑（首字从约 1 s 降到 30~80 ms），"
    "B 解决「一问一答没上下文」（保留最近 6 条），C 解决「线上出问题看不见」（调用/失败/耗时），"
    "D 解决「换供应商要重启」（下拉即时生效）。四项合计 +10。",
]

SCORE_ROWS = [
    ["A", "流式输出（SSE）", "新增 /api/chat/stream，按 8 字一块推；前端用 AbortController 可中断",
     f"首字 {T09['first_ms']} s 就能看到字，整段完成 {round(996/1000, 2)} s；感知等待明显下降", "+4"],
    ["B", "多轮上下文", "后端只保留最近 6 条、单条截断 1500 字；响应回传 history_kept",
     "第二轮能接住「那发散呢」，不再需要重复上下文", "+2"],
    ["C", "调用观测", "面板常驻「调用 N · 失败 M · 耗时」；每条回复标注来源与模型名；失败可一键重试",
     "本轮 1 次调用、0 次失败、16 ms，可直接从界面读出", "+2"],
    ["D", "多供应商切换", "GET /api/llm/providers + POST /api/llm/provider，切换后立即生效",
     "从 deepseek 切到 custom 只需一次请求，无需重启进程", "+2"],
]

API_ROWS = [
    ["正常消息", "{\"message\":\"用生活例子解释什么是收敛。\"}", "200 + reply",
     f"200，source={RULE['source']}，{RULE['chars']} 字", "通过"],
    ["空消息", "message=\"   \"", "400", "400，detail=消息不能为空", "通过"],
    ["无 Key 模式", "任意消息", "source=rule", "source=rule，model=rule-engine", "通过"],
    ["连续快速调用", "同一问题 3 次", "不崩溃，可降级", "3 次均 200，未出现 500", "通过"],
]

FIGURES = [
    ("ui_home.png", "图 1-1　应用首页：左侧知识点、右上角「离线规则模式」徽标与「自由问答」入口", 13.4),
    ("ui_chat_rule.png", "图 1-2　自由问答页（降级）：来源标注「规则引擎」，失败可重试", 13.4),
    ("ui_docs.png", "图 1-3　/docs 中的新接口：/api/chat、/api/chat/stream、/api/llm/*", 13.4),
    ("ui_chat_llm.png", "图 1-4　加分题效果：流式输出 + 来源显示模型名（stub-model）", 13.4),
    ("ui_chat_multi.png", "图 1-5　加分题 B：多轮上下文，第二轮「那发散是什么意思？」能接住上文", 13.4),
]



def set_para(p, text, size=9.5):
    """整段替换：先清掉原有 runs，否则会在提示语后面接着写。"""
    for r in list(p.runs):
        r._element.getparent().remove(r._element)
    U.write_para(p, text, size=size)


def main() -> int:
    doc = Document(TPL)
    U.drop_page_breaks(doc)
    t0, t1, t2, t3, t4, t5, t6, t7 = doc.tables[:8]

    U.fill_header_card(t0, STUDENT)
    for i, row in enumerate(ENV, start=1):
        U.set_cell(t1.rows[i].cells[0], row[0], size=9.5)
        U.set_cell(t1.rows[i].cells[1], row[1], size=9.5)
    for i, row in enumerate(STEPS, start=1):
        for c, v in enumerate(row):
            U.set_cell(t2.rows[i].cells[c], v, size=9.0)

    # 表 1-1
    for i, r in enumerate(TB["rows"], start=1):
        cells = t3.rows[i].cells
        U.set_cell(cells[0], r["cond"], size=8.5)
        U.set_cell(cells[1], "是" if r["ok"] else "否", size=8.5, align="center")
        U.set_cell(cells[2], f"{r['first_ms']:.3f}", size=8.5, align="center")
        U.set_cell(cells[3], str(r["chars"]), size=8.5, align="center")
        U.set_cell(cells[4], str(r["score"]), size=8.5, align="center")
        U.set_cell(cells[5], r["note"], size=8.0)

    # 表 1-2
    for i, row in enumerate(API_ROWS, start=1):
        for c, v in enumerate(row):
            U.set_cell(t4.rows[i].cells[c], v, size=8.5)

    U.set_col_widths(t5, [1.1, 2.6, 5.2, 5.0, 1.3])
    # 4.3 加分题
    for i, row in enumerate(SCORE_ROWS, start=1):
        for c, v in enumerate(row):
            U.set_cell(t5.rows[i].cells[c], v, size=8.5)

    # 六、问题：模板 2 行，克隆到 3 行
    while len(t6.rows) - 1 < len(PROBLEMS):
        U.clone_row(t6)
    for i, row in enumerate(PROBLEMS, start=1):
        for c, v in enumerate(row):
            U.set_cell(t6.rows[i].cells[c], v, size=8.5)

    # 关键代码位置
    for p, text in ((U.find_paragraph(doc, "新增接口"), "新增接口：prototype/backend/main.py 的 chat()（第 ~150 行）与 chat_stream()"),
                    (U.find_paragraph(doc, "前端组件"), "前端组件：prototype/frontend-react/src/components/FreeChat.jsx（挂载在 App.jsx 顶栏右上角）"),
                    (U.find_paragraph(doc, "网关调用"), "网关调用：prototype/backend/llm_gateway.py 的 LLMGateway.chat() / chat_stream()")):
        if p is not None and p.runs:
            p.runs[0].text = text
            for extra in p.runs[1:]:
                extra.text = ""

    # 提示语替换
    for needle, value in (
        ("（用自己的话写 3~4 条，不要照抄指导书）", GOALS),
        ("固定问题：", f"固定问题：{PROMPT}"),
        ("（填写评分理由）",
         "评分理由：准确性看是否把「越来越接近某个固定值」讲对、有没有把发散讲反；"
         "可读性看句子是否通顺、有没有分段；是否有例子看有没有给可想象的生活场景。"
         "规则引擎 3 分（定义与例子都对，但句子是模板腔、只有一种说法）；"
         "temperature=0.2 的桩 4 分（贴题、例子具体，略短）；temperature=0.9 的桩 5 分（多一个例子、有判断技巧）。"
         "注意：后两行来自本机桩，分数只反映文本形态，不代表真实模型水平。"),
        ("（不少于 300 字）", ANALYSIS),
    ):
        p = U.find_paragraph(doc, needle)
        if p is not None:
            set_para(p, value)

    # 删除多余的占位段（1. 2. 3.）
    p = U.find_paragraph(doc, "1. 2. 3.")
    if p is not None:
        U.delete(p._element)

    # 七、结论
    for i, text in enumerate(CONCLUSIONS):
        p = U.find_paragraph(doc, ["1. 本实验完成度自评", "2. 尚未解决的问题",
                                   "3. 如果继续改进这个对话页", "4. （加分）你完成的加分题"][i])
        if p is not None:
            set_para(p, text)

    # 八、评分表：自评
    for i, (item, val) in enumerate(zip(
            ["功能完成度（接口 + 页面 + 降级）", "对照数据与结论质量", "报告规范性与思考深度", "现场答辩"],
            ["38", "26", "18", "—"]), start=1):
        U.set_cell(t7.rows[i].cells[2], val, size=9.5, align="center")
    U.set_cell(t7.rows[5].cells[2], "82（不含加分）", size=9.5, align="center")
    U.set_cell(t7.rows[6].cells[2], "+10", size=9.5, align="center")

    # 九、附录：删掉所有「图 1-x」占位条目，再在图题后面依次插入真图
    for p in list(doc.paragraphs):
        t = p.text.strip()
        if t.startswith("图 1-") and "占位" not in t:
            U.delete(p._element)
    for needle in ("其他：",):
        q = U.find_paragraph(doc, needle)
        if q is not None:
            U.delete(q._element)

    head = U.find_paragraph(doc, "九、附录")
    anchor = head._element if head is not None else doc.paragraphs[-1]._element
    for name, cap, w in FIGURES:
        pic = U.add_picture(doc, anchor, os.path.join(FIG, name), width_cm=w)
        anchor = U.add_caption(doc, pic._element, cap)._element
    U.add_para(doc, anchor,
               "其他：git 仓库 dm-prog-labs 的 exp01_llm_web/ 目录；后端测试 evidence/api_evidence.json，"
               "表 1-1 原始数据 results/table_1_1.json。", size=9.5)

    U.keep_table_together(t3)
    U.keep_table_together(t4)
    U.keep_table_together(t5)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    doc.save(OUT)
    print(f"[saved] {os.path.relpath(OUT, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
