#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""实验一：把后端真起来，逐条打接口并把证据存档（verify_api.py）

覆盖验收标准：
    1) /docs 可访问、/api/chat 出现在 OpenAPI 里
    2) 空消息 → 400（中文 detail）
    3) 无 Key → source=rule、不报 500
    4) 有模型（本机 llama-server / 兼容服务）→ source=llm
    5) 多轮上下文、流式 SSE、供应商切换、观测指标

用法：
    python verify_api.py                 # 自动起 uvicorn 再测
    python verify_api.py --base http://127.0.0.1:8000   # 测已经在跑的实例
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

import httpx

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "evidence")


def wait_up(base: str, timeout: float = 20.0) -> bool:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if httpx.get(base + "/api/health", timeout=1).status_code == 200:
                return True
        except Exception:
            pass
        time.sleep(0.2)
    return False


def run_checks(base: str) -> dict:
    c = httpx.Client(base_url=base, timeout=60)
    ev: dict = {"base": base, "checks": []}

    def add(name, **kw):
        ev["checks"].append({"name": name, **kw})
        print(f"  {'OK ' if kw.get('ok') else 'FAIL'} {name}")

    # 1) /docs 与 OpenAPI
    docs = c.get("/docs")
    spec = c.get("/openapi.json").json()
    paths = sorted(spec["paths"].keys())
    add("docs 可访问", ok=docs.status_code == 200, status=docs.status_code)
    add("/api/chat 已注册", ok="/api/chat" in paths, paths=paths)

    # 2) 空消息
    r = c.post("/api/chat", json={"learner_id": "u_1001", "message": "   "})
    detail = r.json().get("detail") if r.headers.get("content-type", "").startswith("application/json") else r.text
    add("空消息返回 400", ok=r.status_code == 400 and bool(detail), status=r.status_code, detail=detail)

    # 3) 状态
    st = c.get("/api/llm/status").json()
    add("状态可读", ok="enabled" in st, **st)

    # 4) 自由问答
    q = "用生活例子解释什么是收敛。"
    t0 = time.perf_counter()
    r = c.post("/api/chat", json={"message": q})
    ms = round((time.perf_counter() - t0) * 1000, 1)
    body = r.json()
    add("自由问答可用", ok=r.status_code == 200 and bool(body.get("reply")),
        status=r.status_code, source=body.get("source"), model=body.get("model"),
        chars=len(body.get("reply", "")), ms=ms,
        reply_head=body.get("reply", "")[:60])

    # 5) 多轮上下文（加分 B）
    hist = [{"role": "user", "content": "什么是收敛？"},
            {"role": "assistant", "content": "收敛就是越来越接近某个固定值。"}]
    r = c.post("/api/chat", json={"message": "那发散呢？", "history": hist})
    add("多轮上下文", ok=r.status_code == 200, history_kept=r.json().get("history_kept"))

    # 6) 流式（加分 A）
    chunks, text = 0, []
    try:
        with c.stream("POST", "/api/chat/stream", json={"message": q}) as resp:
            for line in resp.iter_lines():
                if line.startswith("data:"):
                    payload = json.loads(line[5:])
                    if payload.get("type") == "delta":
                        chunks += 1
                        text.append(payload["text"])
        add("流式 SSE", ok=chunks > 0, chunks=chunks, chars=len("".join(text)))
    except Exception as e:
        add("流式 SSE", ok=False, error=f"{type(e).__name__}: {e}")

    # 7) 供应商列表与切换（加分 D）
    pv = c.get("/api/llm/providers").json()
    sw = c.post("/api/llm/provider", json={"provider": "custom"}).json()
    add("供应商切换", ok=bool(pv.get("providers")) and sw.get("ok") is not False,
        current_before=pv.get("current"), after=sw.get("provider"),
        model=sw.get("model"), enabled=sw.get("enabled"))
    c.post("/api/llm/provider", json={"provider": pv.get("current") or "openai"})

    # 8) 观测（加分 C）
    m = c.get("/api/llm/metrics").json()
    add("观测指标", ok="call_count" in m, **m)

    # 9) 知识点导师（原有功能）
    r = c.post("/api/learn", json={"node_id": "k_convergence", "message": "举个例子"})
    add("导师对话仍可用", ok=r.status_code == 200, source=r.json().get("source"))

    c.close()
    ev["all_ok"] = all(x.get("ok") for x in ev["checks"])
    return ev


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()

    os.makedirs(OUT, exist_ok=True)
    proc = None
    base = args.base
    if not base:
        base = f"http://127.0.0.1:{args.port}"
        proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app",
                                 "--host", "127.0.0.1", "--port", str(args.port), "--log-level", "warning"],
                                cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if not wait_up(base):
            proc.terminate()
            print("服务器没起来")
            return 1

    try:
        ev = run_checks(base)
    finally:
        if proc:
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()

    with open(os.path.join(OUT, "api_evidence.json"), "w", encoding="utf-8") as f:
        json.dump(ev, f, ensure_ascii=False, indent=2)
    print(f"\n{'全部通过' if ev['all_ok'] else '有失败项'} → evidence/api_evidence.json")
    return 0 if ev["all_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
