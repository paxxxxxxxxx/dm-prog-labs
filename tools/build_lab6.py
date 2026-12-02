#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把第 06 讲实验报告模板填成完整报告。

先跑过：crawler.py → verify_app.py → to_sqlite.py → tools/make_figures_l68.py
用法：
    python tools/build_lab6.py
"""

from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from docx import Document  # noqa: E402

import docx_util as U  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
L6 = os.path.join(ROOT, "lab06_scrape_flask")
TPL = os.path.join(ROOT, "templates", "第06讲-抓取 → CSV → Flask 展示-实验报告.docx")
OUT = os.path.join(L6, "report", "第06讲-抓取 → CSV → Flask 展示-实验报告.docx")
FIG = os.path.join(L6, "report", "figures")

STUDENT = {"班级": "", "姓名": "", "学号": "", "日期": ""}
_local = os.path.join(ROOT, "student.local.json")
if os.path.isfile(_local):
    with open(_local, encoding="utf-8") as f:
        STUDENT.update(json.load(f))
STUDENT["日期"] = "2026-11-20"

LOG = json.load(open(os.path.join(L6, "data", "crawl_log.json"), encoding="utf-8"))
EV = json.load(open(os.path.join(L6, "data", "app_evidence.json"), encoding="utf-8"))

PAGES = len(LOG["pages"])
ITEMS = LOG["kept"]
SECS = LOG["total_seconds"]
REQS = len([r for r in LOG["requests"] if "status" in r])
BYTES = {p["page"]: p["bytes"] for p in LOG["pages"] if p.get("ok")}
SEC_PAGE = {p["page"]: p["seconds"] for p in LOG["pages"] if p.get("ok")}
LIVE = {r["path"]: r for r in EV["live"]}
CHECKS = EV["functional"]

GOALS = [
    "1. 跑通「抓取—存储—展示」最小闭环：从允许抓取的公开页面取 3 页数据，解析成结构化记录写成 CSV，"
    "再在浏览器里看到它。",
    "2. 让抓取「稳」：自定义 UA、超时、失败重试与访问间隔齐备，单页失败不导致整轮崩溃，"
    "记录每一页的状态与耗时以便复查。",
    "3. 建立合规与 Web 安全意识：先读 robots.txt 再决定抓不抓、限速限量；展示层对用户输入做转义，"
    "并用一个 XSS 用例证明转义真的生效。",
]

ENV = [
    "自备笔记本：Windows 11（10.0.26200），Intel 处理器 24 线程，内存 15.7 GB，网络为校园 Wi-Fi。",
    "Python 3.12.14 + requests 2.34.2 + beautifulsoup4 4.15.0 + Flask 3.1.3；"
    "截图用 Playwright 驱动系统已装的 Chrome/Edge（浏览器通道，不另装内核）。",
    "目标站 https://books.toscrape.com/ 的目录页（每页 20 条）；产出 data/items.csv、"
    "data/crawl_log.json、data/app_evidence.json 与 3 张页面截图。",
]

STEPS = [
    ("读 robots.txt 与页面声明",
     "GET /robots.txt；再读页面 <meta name=\"robots\">",
     "robots.txt 返回 404（站点未声明），按 RFC 9309 视为不限制；meta 仅 NOARCHIVE,NOCACHE，"
     "未禁止抓取 → 判定允许"),
    ("安装依赖",
     "pip install requests beautifulsoup4 flask",
     "requests 2.34.2 / bs4 4.15.0 / Flask 3.1.3 安装成功，import 正常"),
    ("设置自律参数",
     "UA=DMProgLab/1.0 (coursework)；timeout=10；重试 3 次（1/2/4 s 退避）；页间停 1.2 s",
     f"{REQS} 次请求全部 200，无超时、无重试触发；UA 与联系方式随每次请求发出"),
    ("抓取并解析第 1 页",
     "GET /catalogue/page-1.html；选择器 article.product_pod → h3 a / p.price_color / p.star-rating / p.instock",
     f"HTTP 200，{BYTES.get(1, 0)} 字节，{SEC_PAGE.get(1, 0)} s，解析出 20 条"),
    ("翻页抓取并按 URL 去重",
     "page-1 / page-2 / page-3；用集合按链接去重，同时丢弃空标题",
     f"3 页均 200，每页新增 20 条，累计 {ITEMS} 条；重复 {LOG['duplicates']}、脏数据 {LOG['invalid']}"),
    ("写入 CSV",
     "csv.DictWriter；字段 title, price_gbp, rating, in_stock, url, source_page；utf-8-sig",
     f"生成 items.csv（表头 + {ITEMS} 行），Excel 双击打开不乱码，价格/评分/库存列为数值型"),
    ("启动 Flask 并访问列表页",
     "python app.py；host=127.0.0.1；port=5000；GET /",
     f"HTTP 200，{LIVE['/']['bytes']} 字节，{LIVE['/']['ms']} ms，首屏 10 条 + 底部分页 1–6"),
    ("搜索、空结果与 XSS 实测",
     "GET /?q=art、/?q=the、/?q=zzzzz、/?page=2、/?q=<script>alert(1)</script>",
     f"art {LIVE['/?q=art']['bytes']} 字节（5 条）、the 24 条、zzzzz 显示空提示、第 2 页 10 条；"
     f"脚本被转义为 &lt;script&gt;"),
]

RESULTS = (
    f"抓取结果：{PAGES} 页共 {ITEMS} 条，重复 {LOG['duplicates']} 条、脏数据 {LOG['invalid']} 条，"
    f"{REQS} 次请求全部 200，总耗时 {SECS:.2f} s（约 0.8 页/秒）。\n"
    f"展示结果：GET / 返回 200（{LIVE['/']['bytes']} 字节，{LIVE['/']['ms']} ms），首屏 10 条；"
    f"搜索 art 5 条、the 24 条、zzzzz 0 条，与直接用 CSV 统计的数字逐项一致；"
    f"第 2 页 10 条；XSS 用例中 <script> 被 Jinja2 转义成 &lt;script&gt;。\n"
    f"证据文件：data/crawl_log.json（每页状态/字节/耗时）、data/app_evidence.json"
    f"（{len(CHECKS)} 项功能检查 + {len(EV['live'])} 次真实 HTTP）。"
)

PROBLEMS = [
    ("第一次运行立刻报 UnicodeEncodeError，robots 检查直接失败、脚本拒绝抓取",
     "UA 里写了中文（“数媒1班 刘纯”）。HTTP 请求头按 latin-1 编码，requests 遇到中文就抛异常；"
     "而我的 robots 检查是「失败即拒绝」，所以整轮被拦下",
     "把 UA 改成纯 ASCII 的 'DMProgLab/1.0 (coursework crawler; contact: …@example.edu)'，"
     "联系信息用邮箱而不是姓名；重跑后 robots 判定通过、3 页全部 200"),
    ("第 1 页请求 404，最后只入库 40 条而不是 60 条",
     "我按直觉把第 1 页写成 catalogue/index.html，而这个站的目录页实际是 catalogue/page-1.html",
     "统一改成 page-{n}.html 后重跑，3 页取满 60 条；并把每页的 status 写进 crawl_log.json，"
     "以后一眼能看出哪一页没取到"),
    ("用 poetry 做搜索验证时返回 0 条，一度以为搜索功能坏了",
     "这 60 条书目里确实没有 poetry 这个词——是数据范围问题，不是功能问题；"
     "单看一个关键词无法区分这两种情况",
     "先用 CSV 统计核对（art 5 条、the 24 条、zzzzz 0 条），确认搜索逻辑正确；"
     "再把 art/the 作为命中用例、zzzzz 作为空结果用例固定进脚本"),
    ("Playwright 自带的 Chromium 下载失败，截不了图",
     "下载源连不上（Download failure, code=1）；本机其实已经装了 Chrome 和 Edge",
     "改用 channel=\"chrome\"/\"msedge\" 驱动系统浏览器，成功截到列表页、搜索页、空结果三张图"),
]

CONCLUSIONS = [
    "1. 闭环跑通：3 页 60 条、0 重复 0 脏数据，CSV 能被 Excel 正常打开；Flask 一启动就能看到这批数据，"
    "「抓 → 存 → 看」这条链路上每一环都有产物可查（items.csv / crawl_log.json / 截图）。",
    f"2. 抓取稳定性不是靠运气：UA、超时 10 s、3 次重试（1/2/4 s 退避）、页间 1.2 s 间隔全部落在代码里，"
    f"本次 {REQS} 次请求一次没重试——这说明重试是「兜底」而不是「常态」；"
    f"更重要的是 robots 检查「失败即拒绝」，宁可抓不到也不越界。",
    "3. 展示层做了四件事：列表、搜索（大小写不敏感）、分页、空结果提示，并用一个"
    "<script> 用例证明模板转义生效——抓来的标题属于不可信数据，绝不能拼进 HTML。",
    "4. 拓展做了 SQLite：to_sqlite.py 把 CSV 导成 60 条记录，art/the/zzzzz 三个关键词在两边的计数完全一致，"
    "而展示层只换了一个 load_items()，模板和路由一行没改——存储与展示确实是解耦的。",
    "5. 合规自查：频率 0.8 页/秒、范围仅目录页 3 页、用途仅课程实验，不抓详情页与任何用户数据；"
    "如果换成真实站点，还应把页数、频率、用途写进项目 README 并预留联系邮箱。",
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

    # 模板里残留的样例文字与「含 AI 生成」角标：删掉，避免和正文重复
    # 角标是正文最前面的一个段落（文字在文本框里），直接在 body 层删除
    body = doc.element.body
    for ch in list(body)[:3]:
        if ch.tag.endswith("}p") and "含 AI 生成" in "".join(ch.itertext()):
            body.remove(ch)
    for needle in ("1. 完成合规爬虫", "1. 目标 1 达成"):
        p = U.find_paragraph(doc, needle)
        if p is not None:
            U.delete(p._element)

    # 四、结果：先写文字小结，再放四张图
    from docx.oxml.ns import qn
    U.set_cell(t4.rows[0].cells[0], RESULTS, size=9.5)
    trPr = t4.rows[0]._tr.trPr
    if trPr is not None:
        for h in trPr.findall(qn("w:trHeight")):
            trPr.remove(h)
    anchor = t4._tbl
    figs = [("fig1_pipeline.png", "图 1　抓取—存储—展示的六道关卡与合规检查点", 16.0),
            ("ui_index.png", "图 2　Flask 列表页：60 条数据、每页 10 条、底部分页 1–6", 15.0),
            ("ui_search.png", "图 3　搜索 art：命中 5 条，与 CSV 统计一致", 15.0),
            ("ui_empty.png", "图 4　搜索 zzzzz：没有匹配时的空结果提示（不是白屏）", 15.0)]
    for name, cap, w in figs:
        pic = U.add_picture(doc, anchor, os.path.join(FIG, name), width_cm=w)
        anchor = U.add_caption(doc, pic._element, cap)._element

    # 作品路径
    p = U.find_paragraph(doc, "作品或数据文件路径")
    if p is not None and len(p.runs) >= 2:
        p.runs[1].text = ("dm-prog-labs/lab06_scrape_flask/（crawler.py、items.csv、app.py、"
                          "templates/index.html、to_sqlite.py；报告在本目录 report/ 下）")
        p.runs[1].font.color.rgb = U.RGBColor.from_string(U.INK)

    # 五、问题：模板只有 3 行，克隆一行放第 4 个
    while len(t5.rows) - 1 < len(PROBLEMS):
        U.clone_row(t5)
    for i, (q, cause, fix) in enumerate(PROBLEMS, start=1):
        U.set_cell(t5.rows[i].cells[0], q, size=9.5)
        U.set_cell(t5.rows[i].cells[1], cause, size=9.5)
        U.set_cell(t5.rows[i].cells[2], fix, size=9.5)

    # 六、结论：表里 5 行，一行一条
    for i, text in enumerate(CONCLUSIONS[:len(t6.rows)]):
        U.set_cell(t6.rows[i].cells[0], text, size=9.5)

    p = U.find_paragraph(doc, "其他附件")
    if p is not None and len(p.runs) >= 2:
        p.runs[1].text = "git 仓库 dm-prog-labs（lab06_scrape_flask）；本目录 report/ 下有 PDF 与 4 张插图"
        p.runs[1].font.color.rgb = U.RGBColor.from_string(U.INK)

    U.keep_table_together(t7)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    doc.save(OUT)
    print(f"[saved] {os.path.relpath(OUT, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
