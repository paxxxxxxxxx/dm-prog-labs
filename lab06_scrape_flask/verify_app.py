#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第 06 讲：Flask 应用的自动检查 + 运行证据采集（verify_app.py）

做三件事：
    1) 用 Flask 的 test_client 跑一遍：列表、搜索、空结果、翻页、XSS 转义；
    2) 真的起一次服务器（127.0.0.1:5000），用 requests 打真实 HTTP 请求，
       把状态码、耗时、返回字节数记下来；
    3) 把首页与搜索结果页的 HTML 存到 data/ 下，供报告引用。

用法：
    python verify_app.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time

import requests

import app as flask_app

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "data")
os.makedirs(OUT, exist_ok=True)


def client_checks() -> list[dict]:
    """用测试客户端跑功能检查（不占端口）。"""
    c = flask_app.app.test_client()
    checks = []

    def add(name, resp, want_status, must_contain=(), must_not=()):
        html = resp.get_data(as_text=True)
        ok = (resp.status_code == want_status
              and all(s in html for s in must_contain)
              and all(s not in html for s in must_not))
        checks.append({"case": name, "status": resp.status_code, "ok": ok,
                       "contains": list(must_contain), "forbidden": list(must_not)})
        return html

    add("列表首页", c.get("/"), 200, ["books.toscrape 抓取结果", "第 1 / 6 页"])
    add("搜索 art", c.get("/?q=art"), 200, ["匹配 <strong>5</strong>"])
    add("搜索无结果", c.get("/?q=zzzzz-not-exist"), 200, ["没有匹配"])
    add("翻页第 2 页", c.get("/?page=2"), 200, ["第 2 / 6 页"])
    add("非法页码", c.get("/?page=abc"), 200, ["第 1 / 6 页"])

    # XSS：把一条带 <script> 的标题塞进数据集，确认模板把它转义了
    orig = flask_app.load_items()
    evil = {"title": '<script>alert("xss")</script>', "price_gbp": 1.0, "rating": 1,
            "in_stock": True, "url": "https://example.com/x"}
    flask_app.load_items = lambda: [evil]
    try:
        html = add("XSS 转义", c.get("/?q=script"), 200,
                   ["&lt;script&gt;"], ["<script>alert"])
    finally:
        flask_app.load_items = orig
    return checks


def live_checks(port: int = 5000) -> tuple[list[dict], dict]:
    """真起服务器、真发 HTTP 请求。"""
    proc = subprocess.Popen([sys.executable, "app.py"], cwd=HERE,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    base = f"http://127.0.0.1:{port}"
    rows, saved = [], {}
    try:
        for _ in range(60):                     # 最多等 6 秒
            try:
                requests.get(base + "/health", timeout=1)
                break
            except requests.RequestException:
                time.sleep(0.1)
        else:
            raise RuntimeError("服务器没起来")

        for name, path in [("首页", "/"), ("搜索 art", "/?q=art"),
                           ("搜索无结果", "/?q=zzzzz"), ("第 2 页", "/?page=2")]:
            t0 = time.perf_counter()
            r = requests.get(base + path, timeout=10)
            ms = (time.perf_counter() - t0) * 1000
            rows.append({"case": name, "path": path, "status": r.status_code,
                         "bytes": len(r.content), "ms": round(ms, 1),
                         "content_type": r.headers.get("Content-Type", "")})
            saved[name] = r.text
            print(f"  GET {path:<22} {r.status_code}  {len(r.content):>6} 字节  {ms:5.1f} ms")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    for name, html in saved.items():
        fn = os.path.join(OUT, "page_" + {"首页": "index", "搜索 art": "search",
                                          "搜索无结果": "empty", "第 2 页": "page2"}[name] + ".html")
        with open(fn, "w", encoding="utf-8") as f:
            f.write(html)
    return rows, saved


def main() -> int:
    print("=== 1) 功能检查（test_client） ===")
    checks = client_checks()
    for c in checks:
        print(f"  {'OK ' if c['ok'] else 'FAIL'} {c['case']:<12} HTTP {c['status']}")

    print("\n=== 2) 真实 HTTP（起服务器） ===")
    live, _ = live_checks()

    result = {"checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
              "functional": checks, "live": live,
              "items_csv": os.path.join("data", "items.csv")}
    with open(os.path.join(OUT, "app_evidence.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    ok = all(c["ok"] for c in checks) and all(r["status"] == 200 for r in live)
    print(f"\n结论：{'全部通过' if ok else '有失败项'}，证据写入 data/app_evidence.json")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
