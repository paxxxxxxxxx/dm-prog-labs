#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""本地 OpenAI 兼容桩（stub_llm.py）——**不是真实大模型**，只用来验证网关链路。

为什么需要它：
    本机没有 API Key，也没有可用的本地推理引擎（llama.cpp 需要编译环境 / 预编译包不可得）。
    为了把「网关 → OpenAI 协议 → 降级判断 → 前端来源标注」这条链路真正跑通一次，
    这里起一个最小的 /v1/chat/completions 服务，返回两段预置文本（按 temperature 区分）。
    报告里凡是用到它的数据都会标注「桩（stub），非真实模型」。

启动：
    python stub_llm.py --port 8080
"""

from __future__ import annotations

import argparse
import json
import time

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

app = FastAPI(title="OpenAI 兼容桩（仅用于链路自测）")

SHORT = (
    "收敛就是「越来越靠近一个固定的目标」。\n"
    "生活里：往杯子倒水，每次倒进剩下空间的一半——1/2、3/4、7/8……总量一直在涨，"
    "却始终到不了 1 杯，只会无限接近它。这个「1」就是极限，这种「越来越靠近」就是收敛。\n"
    "反过来，如果它越走越远、或者反复横跳没有目标，那就是发散。"
)

LONG = (
    "先说结论：收敛＝「越往后越靠近某个固定的数」。\n\n"
    "举个生活例子：你从 1 米外走向墙，每次只走剩下距离的一半——0.5 米、0.25 米、0.125 米……"
    "你永远到不了墙，但你离墙的距离越来越接近 0。这就是「收敛到 0」。\n\n"
    "再换一个：把一块蛋糕每天吃掉剩下的一半，剩下的量是 1/2、1/4、1/8……它收敛到 0；"
    "但如果每天吃掉固定的一块（比如 1/3 块），吃到第 4 天就没了，这种「提前耗尽」就不是收敛。\n\n"
    "判断技巧：别盯着「当前值」，盯着「剩余量」——剩余量趋于 0，说明收敛；剩余量不趋于 0，说明发散。"
)


@app.post("/v1/chat/completions")
async def chat(req: Request):
    body = await req.json()
    temperature = float(body.get("temperature", 0.7))
    text = SHORT if temperature <= 0.5 else LONG
    model = body.get("model", "stub-model")

    if body.get("stream"):
        def gen():
            for i in range(0, len(text), 6):
                chunk = {"id": "stub", "object": "chat.completion.chunk", "model": model,
                         "choices": [{"index": 0, "delta": {"content": text[i:i + 6]}}]}
                yield "data: " + json.dumps(chunk, ensure_ascii=False) + "\n\n"
                time.sleep(0.02)
            yield "data: [DONE]\n\n"
        return StreamingResponse(gen(), media_type="text/event-stream")

    return {
        "id": "stub", "object": "chat.completion", "model": model,
        "choices": [{"index": 0, "message": {"role": "assistant", "content": text},
                     "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 20, "completion_tokens": len(text), "total_tokens": 20 + len(text)},
    }


@app.get("/v1/models")
def models():
    return {"object": "list", "data": [{"id": "stub-model", "object": "model"}]}


if __name__ == "__main__":
    import uvicorn
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8080)
    args = ap.parse_args()
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
