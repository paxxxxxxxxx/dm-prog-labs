#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 06 讲 实验一：抓取 → CSV（crawler.py）

目标站：https://books.toscrape.com/  ——  一个专门给爬虫练习用的公开站点（沙箱）。
合规做法：
    1) 先读 robots.txt（该站返回 404，按 RFC 9309 视为「没有限制」），
       再用页面的 <meta name="robots"> 复核（只有 NOARCHIVE,NOCACHE，没禁止抓取）；
    2) 带真实 UA + 联系方式，超时 10 s，失败重试 3 次（指数退避）；
    3) 翻页之间固定停 1.2 s（约 0.8 页/秒），只抓目录页，不碰用户数据；
    4) 只抓 3 页（60 条），用途仅课程实验，抓完即止。

用法：
    python crawler.py                    # 默认抓 3 页
    python crawler.py --pages 2          # 抓 2 页
    python crawler.py --out data/items.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import re
import sys
import time
import urllib.robotparser
from datetime import datetime, timezone

import requests
from bs4 import BeautifulSoup

BASE = "https://books.toscrape.com/"
CATALOGUE = BASE + "catalogue/"
UA = "DMProgLab/1.0 (coursework crawler; contact: 2025310570@example.edu)"
TIMEOUT = 10
RETRIES = 3
DELAY = 1.2          # 每次请求之间的间隔（秒）
RATING_MAP = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}

HERE = os.path.dirname(os.path.abspath(__file__))


# ---------------------------------------------------------------------------
def check_robots(url: str) -> tuple[bool, str]:
    """先问 robots.txt：返回 (是否允许, 说明)。"""
    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(BASE + "robots.txt")
    try:
        resp = requests.get(BASE + "robots.txt", headers={"User-Agent": UA}, timeout=TIMEOUT)
        if resp.status_code == 404:
            return True, "robots.txt 返回 404（站点没有该文件），按 RFC 9309 视为不限制"
        if resp.status_code != 200:
            return False, f"robots.txt 返回 {resp.status_code}，保守起见不抓"
        rp.parse(resp.text.splitlines())
        ok = rp.can_fetch(UA, url)
        return ok, ("robots.txt 允许该 UA 抓取" if ok else "robots.txt 明确禁止该路径")
    except Exception as e:
        return False, f"读 robots.txt 失败（{type(e).__name__}），保守起见不抓"


def fetch(session: requests.Session, url: str, log: dict) -> str | None:
    """带超时 + 重试 + 退避的 GET。"""
    for attempt in range(1, RETRIES + 1):
        t0 = time.perf_counter()
        try:
            r = session.get(url, headers={"User-Agent": UA}, timeout=TIMEOUT)
            ms = (time.perf_counter() - t0) * 1000
            log["requests"].append({"url": url, "attempt": attempt, "status": r.status_code,
                                    "bytes": len(r.content), "ms": round(ms)})
            if r.status_code == 200:
                r.encoding = r.apparent_encoding or "utf-8"
                return r.text
            if 400 <= r.status_code < 500:
                return None                     # 4xx 重试没意义
        except requests.RequestException as e:
            log["requests"].append({"url": url, "attempt": attempt,
                                    "error": f"{type(e).__name__}: {str(e)[:80]}"})
        if attempt < RETRIES:
            time.sleep(min(2 ** (attempt - 1), 4))   # 1s, 2s, 4s
    return None


def parse_page(html: str, page_url: str) -> list[dict]:
    """用 CSS 选择器解析目录页：标题 / 价格 / 评分 / 库存 / 链接。"""
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for art in soup.select("article.product_pod"):
        a = art.select_one("h3 a")
        title = a.get("title") or a.get_text(strip=True)
        href = a.get("href", "")
        link = requests.compat.urljoin(page_url, href)

        price_txt = art.select_one("p.price_color").get_text(strip=True)
        price = float(re.sub(r"[^0-9.]", "", price_txt) or 0)

        star = art.select_one("p.star-rating")
        rating_word = next((c for c in star["class"] if c in RATING_MAP), "")
        rating = RATING_MAP.get(rating_word, 0)

        stock_txt = art.select_one("p.instock.availability")
        in_stock = bool(stock_txt and "In stock" in stock_txt.get_text())

        rows.append({
            "title": re.sub(r"\s+", " ", title).strip(),
            "price_gbp": f"{price:.2f}",
            "rating": rating,
            "in_stock": int(in_stock),
            "url": link,
            "source_page": page_url,
        })
    return rows


def clean(rows: list[dict]) -> tuple[list[dict], dict]:
    """清洗 + 去重：按链接去重，丢掉标题为空的脏数据。"""
    seen, out, dup, bad = set(), [], 0, 0
    for r in rows:
        if not r["title"] or not r["url"]:
            bad += 1
            continue
        if r["url"] in seen:
            dup += 1
            continue
        seen.add(r["url"])
        out.append(r)
    return out, {"duplicates": dup, "invalid": bad}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", type=int, default=3, help="抓几页目录（每页 20 条）")
    ap.add_argument("--out", default=os.path.join(HERE, "data", "items.csv"))
    ap.add_argument("--log", default=os.path.join(HERE, "data", "crawl_log.json"))
    args = ap.parse_args(argv)

    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    log: dict = {"started": started, "user_agent": UA, "timeout_s": TIMEOUT,
                 "retries": RETRIES, "delay_s": DELAY, "pages": [], "requests": []}

    allowed, reason = check_robots(CATALOGUE + "page-1.html")
    log["robots"] = {"allowed": allowed, "reason": reason}
    print(f"[robots] {reason}")
    if not allowed:
        print("按 robots.txt 不允许，终止。")
        return 2

    session = requests.Session()
    all_rows, total_seconds = [], 0.0
    for p in range(1, args.pages + 1):
        url = CATALOGUE + f"page-{p}.html"       # 第 1 页也是 page-1.html
        t0 = time.perf_counter()
        html = fetch(session, url, log)
        cost = time.perf_counter() - t0
        total_seconds += cost
        if html is None:
            log["pages"].append({"page": p, "url": url, "ok": False})
            print(f"[{p}/{args.pages}] 失败：{url}")
            continue
        rows = parse_page(html, url)
        all_rows.extend(rows)
        log["pages"].append({"page": p, "url": url, "ok": True,
                             "items": len(rows), "bytes": len(html), "seconds": round(cost, 2)})
        print(f"[{p}/{args.pages}] {len(rows)} 条  {cost:.2f}s  {url}")
        if p < args.pages:
            time.sleep(DELAY + random.uniform(0, 0.3))     # 礼让：别把人家站当压测

    rows, stats = clean(all_rows)
    log.update({"finished": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "raw_items": len(all_rows), "kept": len(rows), **stats,
                "total_seconds": round(total_seconds, 2)})

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["title", "price_gbp", "rating", "in_stock", "url", "source_page"])
        w.writeheader()
        w.writerows(rows)

    os.makedirs(os.path.dirname(os.path.abspath(args.log)), exist_ok=True)
    with open(args.log, "w", encoding="utf-8") as f:
        json.dump(log, f, ensure_ascii=False, indent=2)

    print(f"\n写出 {args.out}：{len(rows)} 条（原始 {len(all_rows)}，去重 {stats['duplicates']}，"
          f"丢弃 {stats['invalid']}）")
    print(f"请求 {len([r for r in log['requests'] if 'status' in r])} 次，"
          f"其中重试 {len([r for r in log['requests'] if r['attempt'] > 1])} 次；"
          f"抓取耗时 {total_seconds:.2f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
