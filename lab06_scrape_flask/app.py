#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 06 讲 实验二：Flask 读取 CSV，模板渲染列表 + 搜索 + 分页（app.py）

    GET /               列表（每页 10 条）
    GET /?q=poetry      搜索标题（大小写不敏感）
    GET /?q=xxx&page=2  搜索 + 翻页

安全要点：
    * 用 Jinja2 模板渲染，默认自动转义 —— 抓来的标题里若带 <script> 也只会当文字显示；
    * 不对用户输入做字符串拼接进 HTML；
    * 搜索结果为空时给出明确提示，而不是空白页。
"""

from __future__ import annotations

import csv
import os

from flask import Flask, render_template, request

HERE = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(HERE, "data", "items.csv")
PER_PAGE = 10

app = Flask(__name__)


def load_from_db() -> list[dict]:
    """拓展任务：从 SQLite 读（LAB06_STORE=db 时启用），字段与 CSV 版完全一致。"""
    import sqlite3
    db = os.path.join(HERE, "data", "items.db")
    if not os.path.exists(db):
        return []
    conn = sqlite3.connect(db)
    rows = [{"title": t, "price_gbp": p, "rating": r, "in_stock": bool(s), "url": u}
            for t, p, r, s, u in conn.execute(
                "SELECT title, price, rating, in_stock, url FROM items ORDER BY id")]
    conn.close()
    return rows


def load_items() -> list[dict]:
    """读数据；文件缺失时返回空列表（页面上给出提示，而不是 500）。"""
    if os.environ.get("LAB06_STORE") == "db":
        return load_from_db()
    if not os.path.exists(CSV_PATH):
        return []
    with open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["rating"] = int(r.get("rating") or 0)
        r["price_gbp"] = float(r.get("price_gbp") or 0)
        r["in_stock"] = r.get("in_stock") == "1"
    return rows


def search(rows: list[dict], q: str) -> list[dict]:
    """按标题做大小写不敏感的包含匹配；空关键词返回全部。"""
    q = (q or "").strip().lower()
    if not q:
        return rows
    return [r for r in rows if q in r["title"].lower()]


@app.route("/")
def index():
    rows = load_items()
    q = request.args.get("q", "")
    hits = search(rows, q)

    try:
        page = max(1, int(request.args.get("page", 1)))
    except ValueError:
        page = 1
    pages = max(1, -(-len(hits) // PER_PAGE))          # 向上取整
    page = min(page, pages)
    chunk = hits[(page - 1) * PER_PAGE: page * PER_PAGE]

    return render_template("index.html", items=chunk, total=len(hits), all_count=len(rows),
                           q=q, page=page, pages=pages, per_page=PER_PAGE,
                           missing=not os.path.exists(CSV_PATH))


@app.route("/health")
def health():
    return {"ok": True, "items": len(load_items())}


if __name__ == "__main__":
    print(f"数据文件：{CSV_PATH}")
    print(f"共 {len(load_items())} 条，打开 http://127.0.0.1:5000/")
    app.run(host="127.0.0.1", port=5000, debug=False)
