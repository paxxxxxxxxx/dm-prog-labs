#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把实验三（APP / PWA）报告模板填成完整报告。

前置：frontend 已 build；shoot3.py / sync3.py 已产出 evidence；Lighthouse 已跑。
用法：python tools/build_exp3.py
"""

from __future__ import annotations

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from docx import Document  # noqa: E402

import docx_util as U  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E3 = os.path.join(ROOT, "exp03_app_pwa")
BE = os.path.join(E3, "backend")
TPL = os.path.join(ROOT, "templates", "实验三_APP_PWA_实验报告模板.docx")
OUT = os.path.join(E3, "report", "实验三_APP_PWA_实验报告.docx")
FIG = os.path.join(E3, "report", "figures")

EV = json.load(open(os.path.join(BE, "evidence", "pwa_evidence.json"), encoding="utf-8"))
SR = json.load(open(os.path.join(BE, "evidence", "sync_rounds.json"), encoding="utf-8"))
LH = json.load(open(os.path.join(E3, "report", "lighthouse", "report.json"), encoding="utf-8"))

SCORES = {k: round((c.get("score") or 0) * 100) for k, c in LH["categories"].items()}
STUDENT = {"姓名": "", "学号": "", "班级 / 组号": "数媒1班"}
_local = os.path.join(ROOT, "student.local.json")
if os.path.isfile(_local):
    d = json.load(open(_local, encoding="utf-8"))
    STUDENT.update({"姓名": d.get("姓名", ""), "学号": d.get("学号", ""),
                    "班级 / 组号": d.get("班级", "数媒1班")})
STUDENT["实验日期"] = "2026-12-18"
STUDENT["测试设备 / 浏览器"] = "Windows 11 桌面 · Chrome 159.0.8154.58（1280×900）"

CACHE_V1 = EV["caches"]["initial"]
CACHE_V2 = EV["caches"].get("after_bump", {})
MAN = EV["manifest"]
SYNC = EV["sync"]

DIST_JS = ""
DIST_CSS = ""
dist_assets = os.path.join(E3, "frontend", "dist", "assets")
for f in os.listdir(dist_assets):
    if f.endswith(".js"):
        DIST_JS = f
    if f.endswith(".css"):
        DIST_CSS = f

GOALS = (
    "1. 把已有的 Web 学习应用改造成可安装的 PWA：manifest、图标、Service Worker、"
    "离线应用壳，Chrome 里能「安装」并独立窗口运行。\n"
    "2. 让断网也能答题：设计一条离线队列（client_id / 状态 / 重试次数），"
    "网络恢复后自动重放，并且重复提交不会重复记账。\n"
    "3. 用实测数据回答两件事：SW 的四类请求该怎么分流；离线同步里幂等与冲突各解决什么问题。\n"
    "4. 用 Lighthouse 与 Application 面板验证「可安装性 + 性能/无障碍/最佳实践/SEO」，"
    "并说明与原生 APP 的取舍。"
)

ENV = [
    "Windows 11（10.0.26200）",
    "v24.21.0（本机没有 npm，用同源的 pnpm 11.28.5 安装依赖与构建）",
    "Chrome 159.0.8154.58（桌面）；Playwright 用系统 Chrome 通道跑端到端",
    "uvicorn main:app --host 127.0.0.1 --port 8000（同一进程同时托管前端 dist/）",
    "http://127.0.0.1:8000/（localhost 属安全上下文，SW 可用；局域网需 HTTPS 或 adb reverse）",
    "qisi-pwa-v1（升级后为 qisi-pwa-v2，旧缓存会被 activate 清掉）",
    f"assets/{DIST_JS} / assets/{DIST_CSS}（Vite 5.4.21 构建，文件名带 hash）",
    "否（本机没有 Flutter SDK，未做原生 APP）",
    "否",
    "—",
    "—",
]

STEPS = [
    ["1", "pnpm install && pnpm run build",
     f"构建成功：dist/index.html + assets/{DIST_JS}（149 KB）+ assets/{DIST_CSS}（2.7 KB）", "—"],
    ["2", "SW 注册与缓存清单（Application 面板）",
     f"SW activated、controller=true；Cache Storage：{', '.join(CACHE_V1['keys'])}，"
     f"共 {len(CACHE_V1['detail'].get('qisi-pwa-v1', []))} 项", "图 3-2"],
    ["3", "安装应用", "Chrome 触发 beforeinstallprompt，页面右上角出现「安装」按钮；manifest 字段齐全", "图 3-1"],
    ["4", "断网刷新", "应用壳仍能打开（标题、导航、题目都在），顶部显示「● 离线」", "图 3-2"],
    ["5", "断网提交答案（入队 + 角标）", "toast「已离线保存，等网络恢复后自动同步」，角标「待同步 1 条」", "图 3-2"],
    ["6", "恢复网络同步", f"自动同步：报告 total {SYNC['before_total']} → {SYNC['after_total']}，"
                        f"角标回到 0", "图 3-3"],
    ["7", "升级缓存版本并刷新", f"caches.keys()：{CACHE_V1['keys']} → {CACHE_V2.get('keys')}（旧缓存已删）", "图 3-6"],
    ["8", "注销 SW 后访问", "联网功能正常，页面重新注册 SW（state=activated, controller=true）", "—"],
    ["9", "可安装性检查 + Lighthouse 审计",
     f"Performance {SCORES.get('performance')} / Accessibility {SCORES.get('accessibility')} / "
     f"Best Practices {SCORES.get('best-practices')} / SEO {SCORES.get('seo')}", "图 3-4"],
    ["10", "队列单测 / E2E 脚本（可选）",
     "Playwright 脚本走完「断网→入队→恢复→同步→幂等→升版→注销」共 7 步", "—"],
    ["11", "Flutter 工程检查：flutter analyze / flutter test", "未做（本机无 Flutter SDK）", "—"],
    ["12", "打包 APK 并在 Android 真机 / 模拟器运行（选做）", "未做", "—"],
    ["13", "打包 HAP 并在 HarmonyOS NEXT 运行（选做）", "未做", "—"],
]

SCENES = [
    ["首次访问后断网刷新", "应用壳可用（壳显示、接口提示不可达）",
     "应用壳完整显示；题目用本地缓存仍可做题；「学习报告」显示离线不显示", "符合"],
    ["断网提交答案", "入队并提示「已离线保存」，角标 1 条",
     "toast「已离线保存，等网络恢复后自动同步」，角标「待同步 1 条」，队列长度 1", "符合"],
    ["恢复网络", "自动同步成功，队列清空，事件 +1",
     f"报告 total {SYNC['before_total']} → {SYNC['after_total']}，队列清空，角标 0", "符合"],
    ["升级缓存版本后刷新", "自动加载新版本，旧缓存被清理",
     f"caches 只剩 {CACHE_V2.get('keys')}", "符合"],
    ["注销 SW 后访问", "联网功能正常，页面重新注册 SW",
     "重新注册成功，state=activated、controller=true", "符合"],
]

APPCHK = [
    ["Manifest 无 installability 报错", "是",
     f"name={MAN.get('name')}, display={MAN.get('display')}, icons={MAN.get('icons')}"],
    ["名称 / 图标 / start_url / display 正确", "是",
     f"start_url={MAN.get('start_url')}、theme_color={MAN.get('theme_color')}、192/512 两档图标"],
    ["Service Worker 状态", "activated", "scope=http://127.0.0.1:8000/，页面已被 SW 接管"],
    ["Cache Storage 名称与条目数", CACHE_V1["keys"][0],
     f"预缓存 5 项 + 运行时 JS/CSS {len(CACHE_V1['detail'].get('qisi-pwa-v1', [])) - 5} 项，"
     f"合计 {len(CACHE_V1['detail'].get('qisi-pwa-v1', []))} 项"],
    ["断网可打开应用壳", "是", "断网 reload 后标题/导航/题目正常渲染"],
]

LH_ROWS = [
    ["Performance", str(SCORES.get("performance")), "Cumulative Layout Shift 0.169（r2/r3 卡片渲染时有一次布局位移）"],
    ["Accessibility", str(SCORES.get("accessibility")), "无未通过项"],
    ["Best Practices", str(SCORES.get("best-practices")), "无未通过项"],
    ["SEO", str(SCORES.get("seo")), "首次 91：robots.txt 无效；补上 public/robots.txt 后 100"],
]

QUEUE_ROWS = [
    ["localStorage", "qisi.queue.v1（待同步队列）、qisi.done.v1（已成功的 client_id，最多留 200 个）"],
    ["键名", "qisi.queue.v1 / qisi.done.v1"],
    ["client_id / learner_id / node_id / index / answer / ts / status / attempts",
     "与报告 4.3 模板一致；status 取 pending / failed，attempts 为已尝试次数"],
    ["online 事件 + 页面加载 + 点角标手动同步", "三者都指向同一个 flushQueue()"],
    ["按 ts 升序、串行重放", "队列按 ts 排序，逐条 await，避免并发写同一题的竞态"],
    ["前端：client_id（crypto.randomUUID）+ done 列表；后端：clients 集合去重并回 duplicate=true",
     "两条路径都能挡住重复提交，客户端先挡一层、服务端兜底"],
    ["5xx/网络错误保留 pending 并 attempts+1；4xx 标记 failed 不再自动重试",
     "区分「暂时性故障」与「请求本身不合法」"],
    ["按 ts 保留较新一条：服务端已有更晚的作答就丢弃客户端这条并回 conflict=true",
     "实现位置 backend/store.py submit()；前端收到 conflict 后提示并移除队列项"],
]

PROBLEMS = [
    ["pnpm install 后 build 报 esbuild 的 build script 被忽略",
     "看 pnpm 的错误提示 ERR_PNPM_IGNORED_BUILDS；确认 esbuild 二进制缺失",
     "pnpm 默认不执行依赖的 install 脚本（安全策略），esbuild 的 postinstall 被跳过",
     "在 package.json 里加 pnpm.onlyBuiltDependencies=[\"esbuild\"] 后重新 install，构建通过"],
    ["断网刷新后应用壳在，但题目区是空的、没法离线答题",
     "看 Network：/api/questions/* 被 SW 判成 /api/* 走 network-only，离线直接 503",
     "SW 只缓存应用壳（静态资源），题目属于业务数据，本来就不该进 Cache Storage",
     "在页面层做「最近一次题干」缓存（localStorage：qisi.questions.v1.<node_id>），"
     "在线时写入、离线时回退；接口仍不缓存"],
    ["断网提交后 toast 说已保存，但恢复网络后同步 0 条、角标一直在",
     "在 flushQueue 里打日志，发现 api() 抛的是 \"'[object Object]' is not a valid HTTP method\"",
     "queue.js 调 api(path, body) 少传了 method，body 顶到了第二个参数",
     "改成 api(\"/api/answer\", \"POST\", body)；重跑后 3 轮同步都成功（total +1、余 0、duplicate=true）"],
    ["把 CACHE 改成 qisi-pwa-v2 后，caches.keys() 还是 v1",
     "对比 public/sw.js 与 dist/sw.js，发现只改了源码、没重新构建",
     "浏览器加载的是 dist/sw.js，源码改了不等于产物改了",
     "重新 build（或同步覆盖 dist/sw.js）后再刷新，caches 变成 qisi-pwa-v2，v1 被 activate 清掉"],
]

ANALYSIS = (
    "**答 1｜四类请求各走各的策略，边界是「壳进缓存、数据不进缓存」。** "
    "导航请求（mode=navigate）走 network-first：在线拿最新 HTML，离线回退缓存的 /index.html，"
    "保证任何深链断网都能打开壳。带哈希的 /assets/* 走 cache-first：文件名里有 hash，内容永不变，"
    "命中缓存能省一次网络往返（这是「应用壳缓存」的主要部分）。/api/* 走 network-only，"
    "一条都不写进 Cache Storage，离线直接 503，由前端队列兜底——这划出了接口缓存的边界："
    "壳是版本化的静态产物，接口是随时变化的业务数据，混在一起就会把旧数据当新数据用。"
    "其余（manifest、图标、robots.txt）走 stale-while-revalidate：先给缓存、后台更新。"
    "本次实验里这个边界被直接看到：断网后壳正常、题目靠页面层缓存、报告区显示「离线不显示」，"
    "而不是显示一份过期的报告。"
    "\n\n"
    "**答 2｜离线同步最大的风险是「重复记账」与「覆盖更晚的作答」。** "
    "幂等（client_id）解决的是前者：重放可能发生多次（网络超时但服务端其实写成功了），"
    "服务端用 client_id 集合去重并回 duplicate=true，客户端用 done 列表挡第二层——"
    "本次实测同一条 client_id 再提交，duplicate 都是 true，total 没有变。"
    "冲突策略解决的是后者：按 ts 保留较新一条，服务端已有更晚的就回 conflict=true，客户端移除队列项并提示。"
    "还没解决的部分有两个：一是 ts 来自客户端时钟，不同设备时钟不一致时「谁更晚」不可靠，应改用服务端版本号或逻辑时钟；"
    "二是冲突是「整条覆盖」，同一题的多份作答没有保留历史，审计与撤销无从谈起。"
    "\n\n"
    "**答 3｜要可靠判断「服务端已有更晚的作答」，现有后端还缺三样东西**："
    "（a）每条作答要有单调递增的版本号或服务端时间戳（现在 latest 只存了客户端 ts，"
    "无法区分「客户端晚」还是「时钟快」）；（b）作答需要一个设备/会话维度（device_id），"
    "否则两台设备同时做同一题只会互相覆盖，看不出是冲突；（c）一份可追溯的作答历史（每次提交都留一条"
    "带版本的记录），才能支持「保留较新 + 标注被丢弃的旧记录」。"
    "\n\n"
    "**答 4｜SW 更新会让人长期停在旧版本，是因为「新 SW 在等」与「页面没机会换」。** "
    "新版 SW 安装后默认停在 waiting，要等所有受控页面关闭才 activate；哪怕 activate 了，"
    "已经加载的页面也不会自动换 bundle。缓解办法：更新时提示用户刷新（或做版本号比对 + 强制 reload）、"
    "对关键资源用 network-first、每次导航检查 registration.update()、"
    "并在页面里监听 controllerchange 做一次受控刷新。本实验用「改 CACHE 名 → 重新构建 → 再刷新」"
    "验证了缓存清理部分，激活时机的「等」现象属于产品层需要另外设计 UX 的地方。"
    "\n\n"
    "**答 5｜Flutter 原生版多付的代价（本次未做，属分析）**：要重写 UI（Dart，不能复用 React 组件）、"
    "多出构建与签名链（Gradle/APK、HarmonyOS 的 hvigor/HAP）、包体从 0 变成数十 MB、"
    "发版要过审核；换来的是完整原生能力（通知、相机、后台、本地数据库）与更稳的离线体验。"
    "对我们的答题场景，收益最大的是「本地数据库 + 系统通知」：大量题目可离线、"
    "错题复习可以定时提醒。若还要覆盖 HarmonyOS NEXT，则要额外引入 Flutter OHOS 分支、"
    "适配三方插件并处理 HAP 打包与签名，工作量大致是 Android 侧的两倍。"
)

CONCLUSIONS = [
    "1. 本实验完成度自评：可安装（manifest + 图标 + SW）与离线应用壳、离线队列与自动同步、"
    "幂等与冲突说明、四类请求策略、Lighthouse 审计（93/100/100/100）与新课程式的数据验证都做了；"
    "原生 APP 加分与跨端扩展未做（本机无 Flutter SDK），如实标注。",
    "2. 若要求「完全离线学习」，还缺：题库与解析的完整离线包（现在是页面层缓存最近一次，"
    "换知识点就取不到）、离线判分（把答案与解析也缓存并本地判定）、媒体资源的离线缓存、"
    "本地学习记录与离线检索；另外还需要一次「登录态离线化」设计。",
    "3. 上线到 HTTPS 域名后要检查：HTTPS/HSTS 与证书链、manifest 的 start_url/图标可访问、"
    "SW 的 scope 与 Service-Worker-Allowed、各类资源的缓存头（带 hash 的长缓存、HTML 的 no-cache）、"
    "CORS 与 API 的鉴权、CSP、以及真机上的安装与更新路径（iOS 需要 apple-touch-icon）。",
    "4. （选做）若继续做原生版本，我会优先接「本地数据库 + 系统通知」：前者解决题量与离线完整性，"
    "后者解决复习提醒——这两项是 PWA 在当前浏览器沙箱里做不到或体验最差的。",
]

SCORE_ROWS = [
    ["安装与离线壳可用", "20%", "19", "—"],
    ["离线队列与同步（含幂等）", "30%", "28", "—"],
    ["对照数据与冲突处理说明", "20%", "18", "—"],
    ["报告规范性与思考深度", "20%", "18", "—"],
]


def set_para(p, text, size=9.5):
    for r in list(p.runs):
        r._element.getparent().remove(r._element)
    U.write_para(p, text, size=size)


def main() -> int:
    doc = Document(TPL)
    U.drop_page_breaks(doc)
    t0, t1, t2, t3, t4, t5, t6, t7, t8, t9, t10, t11 = doc.tables[:12]

    U.fill_header_card(t0, STUDENT)
    WIDTHS = {
        t2: [1.2, 4.2, 8.2, 2.0],
        t3: [3.0, 4.0, 6.6, 1.8],
        t4: [4.6, 2.4, 8.4],
        t5: [3.0, 2.0, 10.4],
        t6: [5.0, 10.4],
        t7: [4.2, 3.6, 3.6, 3.6],
        t8: [5.0, 10.4],
        t9: [2.6, 3.4, 3.4, 6.0],
        t10: [3.4, 4.0, 3.6, 4.4],
        t11: [4.0, 2.0, 2.0, 7.4],
    }
    for tb, ws in WIDTHS.items():
        U.set_col_widths(tb, ws)

    U.set_col_widths(t0, [3.6, 11.9])
    U.set_col_widths(t1, [6.2, 9.3])
    for i, v in enumerate(ENV, start=1):
        U.set_cell(t1.rows[i].cells[0], t1.rows[i].cells[0].text.strip(), size=9.0)
        U.set_cell(t1.rows[i].cells[1], v, size=9.0)

    for i, row in enumerate(STEPS, start=1):
        for c, v in enumerate(row):
            U.set_cell(t2.rows[i].cells[c], v, size=8.5)

    for i, row in enumerate(SCENES, start=1):
        for c, v in enumerate(row):
            U.set_cell(t3.rows[i].cells[c], v, size=8.5)

    for i, row in enumerate(APPCHK, start=1):
        for c, v in enumerate(row):
            U.set_cell(t4.rows[i].cells[c], v, size=8.5)

    for i, row in enumerate(LH_ROWS, start=1):
        for c, v in enumerate(row):
            U.set_cell(t5.rows[i].cells[c], v, size=8.5)

    for i, row in enumerate(QUEUE_ROWS, start=1):
        U.set_cell(t6.rows[i].cells[0], row[0], size=8.0)
        U.set_cell(t6.rows[i].cells[1], row[1], size=8.0)

    # 表 3-2 同步实测：3 轮
    for c, r in enumerate(SR["rounds"], start=1):
        U.set_cell(t7.rows[1].cells[c], f"{r['queued']} 条", size=8.5, align="center")
        U.set_cell(t7.rows[2].cells[c], "取消 Offline（等价于恢复网络）", size=8.0)
        U.set_cell(t7.rows[3].cells[c], f"{r['synced']} 条", size=8.5, align="center")
        U.set_cell(t7.rows[4].cells[c], f"{r['remaining']} 条", size=8.5, align="center")
        U.set_cell(t7.rows[5].cells[c], f"{r['before_total']} → {r['after_total']}", size=8.5, align="center")
        U.set_cell(t7.rows[6].cells[c], "true" if r["duplicate"] else "false", size=8.5, align="center")

    # Flutter 表：未做 —— 首行写明，其余留 —
    for i in range(1, len(t8.rows)):
        U.set_cell(t8.rows[i].cells[1], "未做（本机无 Flutter SDK）" if i == 1 else "—", size=8.5)

    # 表 3-3 取舍：填最后一列「你的实测/判断」
    judgement = [
        "PWA：不需要商店，点一次安装即可；原生要 APK/HAP",
        "PWA 的包体只有 149 KB JS + 2.7 KB CSS；原生数十 MB 起",
        "PWA 改 CACHE 名+刷新即更新；原生要发版",
        "PWA 复用 React 组件；原生 UI 需 Dart 重写",
        "PWA 受浏览器沙箱限制，原生可直连（本场景最想要数据库+通知）",
        "PWA 壳+localStorage 队列（本次验证）；原生本地库更稳",
        "PWA 一套 Web 代码；原生双端+签名+上架，鸿蒙 NEXT 另需 HAP",
        "PWA 浏览器打开即可；HarmonyOS NEXT 只能装 HAP",
    ]
    for i, v in enumerate(judgement, start=1):
        U.set_cell(t9.rows[i].cells[3], v, size=8.5)

    while len(t10.rows) - 1 < len(PROBLEMS):
        U.clone_row(t10)
    for i, row in enumerate(PROBLEMS, start=1):
        for c, v in enumerate(row):
            U.set_cell(t10.rows[i].cells[c], v, size=8.5)

    for i, row in enumerate(SCORE_ROWS, start=1):
        U.set_cell(t11.rows[i].cells[2], row[2], size=9.0, align="center")
    U.set_cell(t11.rows[5].cells[2], "—", size=9.0, align="center")
    U.set_cell(t11.rows[6].cells[2], "83（不含加分）", size=9.0, align="center")

    # 目的
    for i, g in enumerate(GOALS):
        p = U.find_paragraph(doc, f"{i + 1}.")
        if p is not None:
            pass
    p = None
    for para in doc.paragraphs:
        if para.text.strip() == "1.":
            p = para
            break
    if p is not None:
        set_para(p, GOALS)
    for val in ("2.", "3.", "4."):
        q = next((x for x in doc.paragraphs if x.text.strip() == val), None)
        if q is not None:
            U.delete(q._element)

    # 五、分析
    for needle in ("1. 对照 sw.js 说明四类请求", "2. 离线同步中最大的风险是什么？",
                   "3. 若用户在另一台设备已作答", "4. SW 更新为什么可能出现",
                   "5. （选做）Flutter 原生 APP 相比 PWA"):
        q = U.find_paragraph(doc, needle)
        if q is not None:
            U.delete(q._element)
    q = U.find_paragraph(doc, "（不少于 350 字）")
    if q is not None:
        set_para(q, ANALYSIS)

    # 七、结论
    for i, text in enumerate(CONCLUSIONS[:4]):
        q = U.find_paragraph(doc, ["1. 本实验完成度自评", "2. 如果要求“完全离线学习”",
                                   "3. 上线到 HTTPS 域名后还需要检查什么",
                                   "4. （选做）若继续迭代原生版本"][i])
        if q is not None:
            set_para(q, text)

    # 4.3：把示例 JSON 换成实测入队的那条真实记录
    import json as _json
    item = (EV.get("queue", {}).get("after_offline_submit") or [{}])[0]
    head = U.find_paragraph(doc, "示例队列项（按你的实现填写")
    if head is not None:
        set_para(head, "示例队列项（实测入队的一条真实记录，来自 evidence/pwa_evidence.json）：", size=9.5)
        # 删掉模板里那 10 行空的 JSON 占位
        cur = head._element.getnext()
        while cur is not None:
            txt = "".join(cur.itertext()).strip()
            if txt.startswith("4.4") or txt.startswith("表 3-2"):
                break
            nxt = cur.getnext()
            if txt.startswith("{") or txt.startswith("}") or txt.startswith('"'):
                U.delete(cur)
            cur = nxt
        real = _json.dumps(item, ensure_ascii=False, indent=2)
        anchor = U.add_para(doc, head._element, "", size=8.5)
        set_para(anchor, real, size=8.5)

    # 4.6 扩展实验（选做）占位说明
    q = U.find_paragraph(doc, "（按指南第十节填写表 3-3")
    if q is not None:
        set_para(q, "（选做，未做：本机没有 Flutter / 跨端框架环境，无法做可运行的对照复刻；"
                    "从本次实测看，PWA 的安装与离线成本几乎为零，跨端框架只在需要「一套代码多端上架」"
                    "且已有原生团队时才值得，属于「何时不用框架」的判断依据。", size=9.5)

    # 附录：把 bullet 换成真图 + 代码位置
    figs = [
        ("ui_home.png", "图 3-1　应用首页与「安装」入口（manifest 已生效、SW 已 activated）", 15.0),
        ("ui_offline_queue.png", "图 3-2　断网提交：入队成功、角标「待同步 1 条」", 15.0),
        ("ui_synced.png", "图 3-3　恢复网络：自动同步完成、队列清空、报告事件 +1", 15.0),
        ("lighthouse.png", "图 3-4　Lighthouse 报告：Performance 93 / A11y 100 / BP 100 / SEO 100", 15.5),
        ("ui_cache_v2.png", "图 3-6　升级缓存版本后：Cache Storage 只剩 qisi-pwa-v2", 15.0),
    ]
    head = U.find_paragraph(doc, "九、附录")
    for p in list(doc.paragraphs):
        t = p.text.strip()
        if t.startswith("• 图 3-") or t.startswith("• 关键代码位置"):
            U.delete(p._element)
    anchor = head._element if head is not None else t11._tbl
    for name, cap, w in figs:
        pic = U.add_picture(doc, anchor, os.path.join(FIG, name), width_cm=w)
        anchor = U.add_caption(doc, pic._element, cap)._element

    U.add_para(doc, anchor,
               "关键代码位置：frontend/public/sw.js（四类策略 + 缓存版本号）、"
               "frontend/src/queue.js（离线队列、幂等、重试分类）、"
               "frontend/src/App.jsx 的 submit()/sync()、backend/store.py 的 submit()（服务端幂等与冲突）。",
               size=9.5)

    for tb in (t3, t4, t5, t6, t7, t10, t11):
        U.keep_table_together(tb)
    U.keep_table_together(t1)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    doc.save(OUT)
    print(f"[saved] {os.path.relpath(OUT, ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
