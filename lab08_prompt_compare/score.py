#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 08 讲：用一套可执行的标准给三（四）版输出打分（score.py）。

评分标准（写死在代码里，谁跑都是同一套，不靠感觉）：
    完整性 10 分：5 条标准待办里，有几条被覆盖到（按关键词命中，一条 2 分）
    准确性 10 分：满分 10，然后扣分——
         · 某条的截止日期与标准答案不符      −1.5 / 条
         · 某条的负责人与标准答案不符        −1.5 / 条
         · 抽取出标准答案里没有的待办        −1.0 / 条（混入无关内容）
         · 负责人不在原文出现过的名单里      −2.0 / 条（凭空编人）
    格式   10 分：
         · JSON 输出：能解析 +4；每条都有 owner/task/due 三个字段 +3；条数正好 5 条 +3
         · Markdown 列表：每行都带「[负责人]」和日期 → 10；按比例给分

    总分 = 完整性×4 + 准确性×4 + 格式×2（即 40 / 40 / 20，合计 100）

用法：
    python score.py            # 打分并写出 results/score.json + score.csv
"""

from __future__ import annotations

import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results")

VERSIONS = [
    ("v1", "零样本", "outputs/v1_zero_shot.md", "md"),
    ("v2", "角色+格式+约束", "outputs/v2_role_format.md", "md"),
    ("v3", "思维链+JSON", "outputs/v3_cot_json.json", "json"),
    ("v4", "思维链+JSON+示例（迭代）", "outputs/v4_cot_json_fewshot.json", "json"),
]

DATE_PATTERNS = [
    re.compile(r"(20\d{2})-(\d{1,2})-(\d{1,2})"),
    re.compile(r"(\d{1,2})\s*[-月/]\s*(\d{1,2})"),
]


def norm_date(text: str, meeting_year: int = 2026) -> str | None:
    """把各种写法统一成 YYYY-MM-DD。"""
    m = DATE_PATTERNS[0].search(text)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    m = DATE_PATTERNS[1].search(text)
    if m:
        return f"{meeting_year:04d}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
    return None


def parse_md(path: str, owners: list[str]) -> list[dict]:
    """解析 markdown 列表：每行 -> {owner, task, due, raw}"""
    items = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        m = re.match(r"^(?:\d+[.、)]|[-*])\s*(.+)$", line)
        if not m:
            continue
        body = m.group(1)
        owner = next((o for o in owners if f"[{o}]" in body or body.startswith(o)), None)
        due = norm_date(body)
        task = re.sub(r"^\[[^\]]+\]\s*", "", body)
        task = DATE_PATTERNS[0].sub("", task)
        task = DATE_PATTERNS[1].sub("", task)
        task = re.sub(r"[（(]\s*[)）]", "", task).strip(" ，,。;；")
        items.append({"owner": owner, "task": task, "due": due, "raw": line})
    return items


def parse_json(path: str) -> tuple[list[dict], bool, bool]:
    """返回 (items, 能否解析, 字段是否齐全)"""
    raw = open(path, encoding="utf-8").read().strip()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return [], False, False
    todos = data.get("todos", []) if isinstance(data, dict) else []
    items, keys_ok = [], True
    for t in todos:
        if not isinstance(t, dict):
            keys_ok = False
            continue
        for k in ("owner", "task", "due"):
            if not t.get(k):
                keys_ok = False
        items.append({"owner": t.get("owner"), "task": t.get("task", ""),
                      "due": norm_date(str(t.get("due", ""))), "raw": t})
    return items, True, keys_ok


def score(items: list[dict], gold: dict, kind: str, parsed: bool = True,
          keys_ok: bool = True) -> dict:
    todos = gold["todos"]
    owners = set(gold["owners"])

    # ---- 完整性：关键词命中 ----
    hit_ids, matched = set(), {}
    for g in todos:
        for it in items:
            text = (str(it["task"]) + str(it["raw"])).lower()
            if any(k.lower() in text for k in g["keywords"]):
                hit_ids.add(g["id"])
                matched.setdefault(g["id"], it)
                break
    completeness = len(hit_ids) * 2.0

    # ---- 准确性 ----
    accuracy, notes = 10.0, []
    for g in todos:
        it = matched.get(g["id"])
        if not it:
            continue
        if it["due"] and it["due"] != g["due"]:
            accuracy -= 1.5
            notes.append(f"{g['id']} 日期不符：输出 {it['due']}，标准 {g['due']}")
        if it["owner"] and it["owner"] != g["owner"]:
            accuracy -= 1.5
            notes.append(f"{g['id']} 负责人不符：输出 {it['owner']}，标准 {g['owner']}")

    extra = [it for gid, it in [(g["id"], matched.get(g["id"])) for g in todos] if it]
    used = {id(v) for v in matched.values()}
    for it in items:
        if id(it) in used:
            continue
        accuracy -= 1.0
        notes.append(f"多出无关待办：{str(it['task'])[:24]}")
        if it["owner"] and it["owner"] not in owners:
            accuracy -= 2.0
            notes.append(f"负责人不在原文：{it['owner']}")
    accuracy = max(0.0, accuracy)

    # ---- 格式 ----
    if kind == "json":
        fmt = (4.0 if parsed else 0.0) + (3.0 if keys_ok else 0.0) + (3.0 if len(items) == len(todos) else 0.0)
    else:
        ok = sum(1 for it in items if it["owner"] and it["due"])
        fmt = round(10.0 * ok / len(items), 1) if items else 0.0

    total = round(completeness * 4 + accuracy * 4 + fmt * 2, 1)
    return {"completeness": round(completeness, 1), "accuracy": round(accuracy, 1),
            "format": fmt, "total": total, "items": len(items),
            "matched": len(hit_ids), "deductions": notes}


def main() -> int:
    gold = json.load(open(os.path.join(HERE, "gold.json"), encoding="utf-8"))
    rows = []
    for vid, name, rel, kind in VERSIONS:
        path = os.path.join(HERE, rel)
        if kind == "json":
            items, parsed, keys_ok = parse_json(path)
        else:
            items, parsed, keys_ok = parse_md(path, gold["owners"]), True, True
        r = score(items, gold, kind, parsed, keys_ok)
        rows.append({"version": vid, "name": name, "file": rel, **r})
        print(f"{vid} {name:<22} 完整 {r['completeness']:>4}/10  准确 {r['accuracy']:>4}/10  "
              f"格式 {r['format']:>4}/10  总分 {r['total']:>5}")
        for d in r["deductions"]:
            print(f"      - {d}")

    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "score.json"), "w", encoding="utf-8") as f:
        json.dump({"rubric": "complete40/accuracy40/format20", "rows": rows}, f,
                  ensure_ascii=False, indent=2)
    with open(os.path.join(OUT, "score.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["version", "name", "completeness", "accuracy",
                                          "format", "total", "items", "matched"])
        w.writeheader()
        for r in rows:
            w.writerow({k: r[k] for k in w.fieldnames})
    print(f"\n结果写入 {os.path.join('results', 'score.json')} 与 score.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
