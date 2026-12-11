#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""启思学习助手 · 后端（实验二：RAG 智能体）

启动：
    cd exp02_rag_agent/backend
    pip install -r requirements.txt
    uvicorn main:app --reload --port 8000

本实验新增：
    GET  /api/rag/stats            语料统计（块数 / 课程 / 来源）
    POST /api/search               四模式检索（bm25 / vector / graph / hybrid，另含消融与改写开关）
    GET  /api/kg/{uid}             图谱节点与边
    GET  /api/path/{uid}           学习路径（拓扑序）
    POST /api/agent/run            五智能体六步闭环
沿用实验一：/api/chat、/api/chat/stream、/api/llm/*、/api/learn。
"""

from __future__ import annotations

import os
import time

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from orchestrator import orchestrator

app = FastAPI(title="启思学习助手 API（实验二 RAG）", version="2.0",
              description="BM25 + 向量 + GraphRAG 三路召回 / RRF 融合 / 五智能体闭环")

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

_FRONTEND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend")
if os.path.isdir(_FRONTEND):
    app.mount("/app", StaticFiles(directory=_FRONTEND, html=True), name="app")


class SearchReq(BaseModel):
    query: str
    mode: str = "hybrid"          # bm25 | vector | graph | hybrid | no_graph | no_vector
    top_k: int = Field(default=5, ge=1, le=20)
    rewrite: bool = False         # 加分题 A


class LearnReq(BaseModel):
    node_id: str
    message: str
    temperature: float = 0.6
    use_rag: bool = True


class ChatReq(BaseModel):
    learner_id: str = "u_1001"
    message: str = ""
    temperature: float = 0.7
    history: list[dict] = Field(default_factory=list)


class AgentReq(BaseModel):
    uid: str = "u_1001"
    goal: str = "我想搞懂级数收敛"
    answer_correct: bool = True


@app.get("/api/health")
def health():
    return {"ok": True, "ts": time.time()}


@app.get("/api/rag/stats")
def rag_stats():
    return orchestrator.rag_stats()


@app.post("/api/search")
def search(req: SearchReq):
    q = (req.query or "").strip()
    if not q:
        raise HTTPException(status_code=400, detail="查询不能为空")
    if req.mode not in ("bm25", "vector", "graph", "hybrid", "no_graph", "no_vector"):
        raise HTTPException(status_code=400, detail=f"未知模式：{req.mode}")
    t0 = time.perf_counter()
    out = orchestrator.search(q, mode=req.mode, top_k=req.top_k, rewrite=req.rewrite)
    out["ms"] = round((time.perf_counter() - t0) * 1000, 2)
    return out


@app.get("/api/kg/{uid}")
def kg(uid: str):
    return orchestrator.kg(uid)


@app.get("/api/path/{uid}")
def path(uid: str):
    p = orchestrator.learning_path(uid)
    return {"uid": uid, "path": p}


@app.post("/api/agent/run")
def agent_run(req: AgentReq):
    return orchestrator.agents.run(req.uid, req.goal, req.answer_correct)


@app.post("/api/learn")
def learn(req: LearnReq):
    msg = (req.message or "").strip()
    if not msg:
        raise HTTPException(status_code=400, detail="消息不能为空")
    try:
        out = orchestrator.learn(req.node_id, msg, req.temperature, req.use_rag)
    except KeyError:
        raise HTTPException(status_code=404, detail="知识点不存在")
    return {**out, "node_id": req.node_id}


@app.get("/api/knowledge")
def knowledge_list():
    seen = {}
    for nid, n in orchestrator.knowledge.items():
        course = orchestrator.node_course.get(nid, "")
        seen.setdefault(course, []).append({"node_id": nid, "title": n["name"]})
    return {"courses": [{"subject": k, "nodes": v} for k, v in seen.items()]}


@app.get("/api/llm/status")
def llm_status():
    return {**orchestrator.llm.status(), "fallback_count": orchestrator.fallback_count}


@app.post("/api/chat")
def chat(req: ChatReq):
    msg = (req.message or "").strip()
    if not msg:
        raise HTTPException(status_code=400, detail="消息不能为空")
    out = orchestrator.chat(msg, temperature=req.temperature, history=req.history[-6:])
    return {"reply": out["reply"], "source": out["source"], "model": out["model"],
            "latency_ms": out.get("latency_ms"), "learner_id": req.learner_id}


@app.post("/api/chat/stream")
def chat_stream(req: ChatReq):
    msg = (req.message or "").strip()
    if not msg:
        raise HTTPException(status_code=400, detail="消息不能为空")

    def gen():
        import json as _json
        yield "event: meta\ndata: " + _json.dumps({"source": "rule", "model": "rule-engine"}) + "\n\n"
        text = orchestrator.rule.answer(msg)
        for i in range(0, len(text), 8):
            yield "data: " + _json.dumps({"type": "delta", "text": text[i:i + 8]},
                                         ensure_ascii=False) + "\n\n"
        yield "data: " + _json.dumps({"type": "done"}) + "\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
