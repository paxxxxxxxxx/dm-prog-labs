#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""启思学习助手 · 后端（main.py）

启动：
    cd prototype/backend
    pip install -r requirements.txt
    uvicorn main:app --reload --port 8000

页面：http://127.0.0.1:8000/app/     接口文档：http://127.0.0.1:8000/docs

本文件在原有「知识点导师对话」之外，新增了实验要求的自由问答入口：
    POST /api/chat            自由问答（必做 5.1）
    POST /api/chat/stream     流式输出（加分题 A，SSE）
    GET  /api/llm/providers   供应商列表（加分题 D）
    POST /api/llm/provider    运行期切换供应商（加分题 D）
"""

from __future__ import annotations

import json
import os
import time
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import knowledge
from orchestrator import orchestrator

app = FastAPI(title="启思学习助手 API", version="1.1",
              description="多供应商 LLM 网关 + 知识点导师 + 自由问答（含降级）")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)

# 前端构建产物（本机没有 npm，用 UMD 版直接加载 src/*.jsx，见 frontend-react/）
_FRONTEND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend-react")
if os.path.isdir(_FRONTEND):
    app.mount("/app", StaticFiles(directory=_FRONTEND, html=True), name="app")


# ---------------------------------------------------------------------------
# 请求模型
# ---------------------------------------------------------------------------
class ChatReq(BaseModel):
    learner_id: str = "u_1001"
    message: str = ""
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    history: list[dict] = Field(default_factory=list)       # 加分题 B：多轮上下文


class LearnReq(BaseModel):
    node_id: str
    message: str
    temperature: float = 0.6


class ProviderReq(BaseModel):
    provider: str


# ---------------------------------------------------------------------------
# 原有接口
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health():
    return {"ok": True, "ts": time.time()}


@app.get("/api/llm/status")
def llm_status():
    """网关状态：前端用它决定是否显示「离线规则模式」徽标。"""
    return {**orchestrator.llm.status(), "fallback_count": orchestrator.fallback_count}


@app.post("/api/llm/test")
def llm_test():
    """连通性自检：真发一次最小请求，返回 ok 或明确失败原因。"""
    t0 = time.perf_counter()
    reply = orchestrator.llm.chat([{"role": "user", "content": "回复两个字：可用"}],
                                  temperature=0.0, max_tokens=16, timeout=15)
    ms = round((time.perf_counter() - t0) * 1000, 1)
    if reply:
        return {"ok": True, "reply": reply, "model": orchestrator.llm.model,
                "provider": orchestrator.llm.provider, "ms": ms}
    return {"ok": False, "error": orchestrator.llm.last_error, "ms": ms,
            "provider": orchestrator.llm.provider, "enabled": orchestrator.llm.enabled}


@app.get("/api/knowledge")
def knowledge_list():
    return {"nodes": knowledge.list_nodes()}


@app.get("/api/knowledge/{node_id}")
def knowledge_one(node_id: str):
    item = knowledge.get(node_id)
    if not item:
        raise HTTPException(status_code=404, detail="知识点不存在")
    return item


@app.post("/api/learn")
def learn(req: LearnReq):
    """原有导师对话：必须携带知识点 node_id。"""
    msg = (req.message or "").strip()
    if not msg:
        raise HTTPException(status_code=400, detail="消息不能为空")
    try:
        out = orchestrator.learn(req.node_id, msg, temperature=req.temperature)
    except KeyError:
        raise HTTPException(status_code=404, detail="知识点不存在")
    return {**out, "node_id": req.node_id}


# ---------------------------------------------------------------------------
# 必修 5.1：自由问答
# ---------------------------------------------------------------------------
@app.post("/api/chat")
def chat(req: ChatReq):
    msg = (req.message or "").strip()
    if not msg:
        raise HTTPException(status_code=400, detail="消息不能为空")
    if len(msg) > 2000:
        raise HTTPException(status_code=400, detail="消息过长，请控制在 2000 字以内")

    history = _trim_history(req.history)          # 加分题 B
    out = orchestrator.chat(msg, temperature=req.temperature, history=history)
    return {"reply": out["reply"], "source": out["source"], "model": out["model"],
            "latency_ms": out.get("latency_ms"), "fallback_reason": out.get("fallback_reason"),
            "learner_id": req.learner_id,
            "history_kept": len(history)}


def _trim_history(history: list[dict], keep: int = 6) -> list[dict]:
    """加分题 B：只保留最近 6 条合法消息，并且超长时截断（前端也会提示）。"""
    cleaned = []
    for m in history or []:
        role = m.get("role")
        content = str(m.get("content", ""))[:1500]
        if role in ("user", "assistant") and content.strip():
            cleaned.append({"role": role, "content": content})
    return cleaned[-keep:]


# ---------------------------------------------------------------------------
# 加分题 A：SSE 流式输出
# ---------------------------------------------------------------------------
@app.post("/api/chat/stream")
def chat_stream(req: ChatReq):
    msg = (req.message or "").strip()
    if not msg:
        raise HTTPException(status_code=400, detail="消息不能为空")
    history = _trim_history(req.history)

    def gen():
        yield "event: meta\ndata: " + json.dumps(
            {"source": "llm" if orchestrator.llm.enabled else "rule",
             "model": orchestrator.llm.model if orchestrator.llm.enabled else "rule-engine"},
            ensure_ascii=False) + "\n\n"

        if not orchestrator.llm.enabled:
            # 降级：把规则回复按块推给前端，体验一致
            text = orchestrator.rule.answer(msg)
            for i in range(0, len(text), 8):
                yield "data: " + json.dumps({"type": "delta", "text": text[i:i + 8]},
                                            ensure_ascii=False) + "\n\n"
                time.sleep(0.01)
            orchestrator.fallback_count += 1
            yield "data: " + json.dumps({"type": "done", "source": "rule"}, ensure_ascii=False) + "\n\n"
            return

        messages = [{"role": "system", "content": "你是启思学习助手，回答简洁、准确。"}]
        messages += history
        messages.append({"role": "user", "content": msg})
        for chunk in orchestrator.llm.chat_stream(messages, temperature=req.temperature):
            yield "data: " + chunk + "\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---------------------------------------------------------------------------
# 加分题 D：运行期切换供应商
# ---------------------------------------------------------------------------
@app.get("/api/llm/providers")
def providers():
    from llm_gateway import PROVIDERS
    return {"current": orchestrator.llm.provider,
            "providers": [{"id": k, "label": v["label"], "model": v["model"],
                           "base_url": v["base_url"]} for k, v in PROVIDERS.items()]}


@app.post("/api/llm/provider")
def set_provider(req: ProviderReq):
    out = orchestrator.llm.set_provider(req.provider)
    if not out.get("ok"):
        raise HTTPException(status_code=400, detail=out.get("error", "切换失败"))
    return out


# ---------------------------------------------------------------------------
# 加分题 C：观测数据（耗时 / 来源 / 失败次数）
# ---------------------------------------------------------------------------
@app.get("/api/llm/metrics")
def metrics():
    llm = orchestrator.llm
    return {"call_count": llm.call_count, "fail_count": llm.fail_count,
            "fallback_count": orchestrator.fallback_count,
            "last_latency_ms": llm.last_latency_ms, "last_error": llm.last_error,
            "success_rate": (round(1 - llm.fail_count / llm.call_count, 3)
                             if llm.call_count else None)}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
