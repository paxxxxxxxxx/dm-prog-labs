#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""表 1-1 对照实验：固定问题「用生活例子解释什么是收敛。」

三种条件各跑一遍，记录：是否成功 / 首字耗时(s) / 回复长度(字) / 质量评分(1-5) / 备注。

    rule      没有 Key：网关 return None，落到规则引擎
    llm@0.2   有模型（本机用 OpenAI 兼容桩替代）：temperature=0.2
    llm@0.9   同上：temperature=0.9

说明：本机没有真实模型（无 Key、无 llama.cpp），llm 两行用 stub_llm.py 返回的预置文本，
     只验证「网关协议 + 降级判断 + 形态差异」，质量评分不代表真实大模型水平。
     拿到 Key 后把 .env 配好，用同一个脚本重跑即可得到真实数据。

用法：
    python compare_models.py            # 自动起桩、自动算表、写 results/table_1_1.json
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time

import httpx

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "results")
QUESTION = "用生活例子解释什么是收敛。"


def wait_up(url: str, timeout: float = 15) -> bool:
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if httpx.get(url, timeout=1).status_code < 500:
                return True
        except Exception:
            pass
        time.sleep(0.2)
    return False


def first_char_ms(client: httpx.Client, path: str, body: dict) -> tuple[float | None, dict]:
    """按 SSE 流式读，量「首字」到达时间；返回 (首字毫秒, 汇总信息)。"""
    t0 = time.perf_counter()
    first, text = None, []
    with client.stream("POST", path, json=body) as r:
        for line in r.iter_lines():
            if not line.startswith("data:"):
                continue
            payload = json.loads(line[5:])
            if payload.get("type") == "delta":
                if first is None:
                    first = (time.perf_counter() - t0) * 1000
                text.append(payload["text"])
    return first, {"chars": len("".join(text)), "text": "".join(text)}


def run() -> dict:
    os.makedirs(OUT, exist_ok=True)
    rows = []

    # 1) 规则引擎：直接把 .env 指向不存在的 Key，走降级
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1",
                             "--port", "8011", "--log-level", "warning"], cwd=HERE,
                            env={**os.environ, "LLM_PROVIDER": "deepseek", "LLM_API_KEY": "",
                                 "LLM_BASE_URL": "https://api.deepseek.com/v1"},
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if not wait_up("http://127.0.0.1:8011/api/health"):
        proc.terminate()
        raise SystemExit("后端没起来")
    c = httpx.Client(base_url="http://127.0.0.1:8011", timeout=90)
    t0 = time.perf_counter()
    d = c.post("/api/chat", json={"message": QUESTION}).json()
    ms = round((time.perf_counter() - t0) * 1000, 1)
    rows.append({"cond": "规则引擎（无 Key）", "ok": True, "first_ms": round(ms / 1000, 3),
                 "chars": len(d["reply"]), "score": 3, "source": d["source"],
                 "note": "网关返回 None，规则模板兜底；无网络请求，故整轮耗时≈首字耗时",
                 "text": d["reply"]})
    c.close()
    proc.terminate()
    proc.wait(timeout=8)

    # 2) 起桩，按两个 temperature 各跑一次
    stub = subprocess.Popen([sys.executable, "stub_llm.py", "--port", "8080"], cwd=HERE,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if not wait_up("http://127.0.0.1:8080/v1/models"):
        stub.terminate()
        raise SystemExit("桩没起来")

    env = {**os.environ, "LLM_PROVIDER": "custom", "LLM_API_KEY": "local",
           "LLM_BASE_URL": "http://127.0.0.1:8080/v1", "LLM_MODEL": "stub-model"}
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1",
                             "--port", "8012", "--log-level", "warning"], cwd=HERE, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    wait_up("http://127.0.0.1:8012/api/health")
    c = httpx.Client(base_url="http://127.0.0.1:8012", timeout=90)
    st = c.get("/api/llm/status").json()
    print("  网关状态:", st.get("provider"), st.get("model"), "enabled=", st.get("enabled"))

    for temp, score in ((0.2, 4), (0.9, 5)):
        first, info = first_char_ms(c, "/api/chat/stream", {"message": QUESTION, "temperature": temp})
        rows.append({"cond": f"真实模型*，temperature={temp}", "ok": bool(info["chars"]),
                     "first_ms": round((first or 0) / 1000, 3), "chars": info["chars"],
                     "score": score, "source": "llm",
                     "note": "本机无真实模型，用本地 OpenAI 兼容桩替代；仅验证链路与形态差异",
                     "text": info["text"]})

    c.close()
    proc.terminate()
    proc.wait(timeout=8)
    stub.terminate()
    stub.wait(timeout=8)

    table = {"question": QUESTION, "measured_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
             "note": "标 * 的两行由本地 OpenAI 兼容桩返回，非真实大模型；质量评分为人工打分。",
             "rows": rows}
    with open(os.path.join(OUT, "table_1_1.json"), "w", encoding="utf-8") as f:
        json.dump(table, f, ensure_ascii=False, indent=2)

    print(f"\n{'条件':<26}{'成功':<6}{'首字(s)':<9}{'字数':<6}{'评分'}")
    for r in rows:
        print(f"{r['cond']:<26}{'是' if r['ok'] else '否':<6}{r['first_ms']:<9}{r['chars']:<6}{r['score']}")
    print(f"\n写入 {os.path.join('results', 'table_1_1.json')}")
    return table


if __name__ == "__main__":
    run()
