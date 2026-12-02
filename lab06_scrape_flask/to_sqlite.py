#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 06 讲 拓展任务：把 items.csv 导入 SQLite（to_sqlite.py）

    python to_sqlite.py                 # 生成 data/items.db
    LAB06_STORE=db python app.py        # 让 Flask 从数据库读

只做一件事：证明「存储层可替换，展示层不用动」——CSV 和 SQLite 读出来的条数、搜索结果完全一致。
"""

from __future__ import annotations

import csv
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(HERE, "data", "items.csv")
DB_PATH = os.path.join(HERE, "data", "items.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    title    TEXT NOT NULL,
    price    REAL NOT NULL,
    rating   INTEGER NOT NULL,
    in_stock INTEGER NOT NULL,
    url      TEXT NOT NULL UNIQUE,
    page     TEXT
);
CREATE INDEX IF NOT EXISTS idx_title ON items(title);
"""


def main() -> int:
    if not os.path.exists(CSV_PATH):
        print("先跑 crawler.py 生成 data/items.csv")
        return 1
    rows = list(csv.DictReader(open(CSV_PATH, encoding="utf-8-sig", newline="")))

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    conn.execute("DELETE FROM items")
    conn.executemany(
        "INSERT OR IGNORE INTO items (title, price, rating, in_stock, url, page) VALUES (?,?,?,?,?,?)",
        [(r["title"], float(r["price_gbp"]), int(r["rating"]), int(r["in_stock"]),
          r["url"], r["source_page"]) for r in rows])
    conn.commit()

    n_db = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
    n_csv = len(rows)
    # 两边搜索结果对比
    checks = {}
    for kw in ("art", "the", "zzzzz"):
        a = sum(1 for r in rows if kw in r["title"].lower())
        b = conn.execute("SELECT COUNT(*) FROM items WHERE lower(title) LIKE ?",
                         (f"%{kw}%",)).fetchone()[0]
        checks[kw] = (a, b)
    conn.close()

    print(f"CSV {n_csv} 条 → SQLite {n_db} 条（{'一致' if n_csv == n_db else '不一致！'}）")
    for kw, (a, b) in checks.items():
        print(f"  搜索 {kw:<6} CSV {a:>2} 条 / SQL {b:>2} 条  {'一致' if a == b else '不一致！'}")
    return 0 if n_csv == n_db and all(a == b for a, b in checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
