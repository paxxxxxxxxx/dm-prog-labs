#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""启思学习助手 · 后端（实验三：APP / PWA 的同步与幂等）

启动：
    cd exp03_app_pwa/backend
    pip install -r requirements.txt
    uvicorn main:app --host 0.0.0.0 --port 8000

接口：
    GET  /api/health                      存活
    GET  /api/questions/{node_id}         取 3 道题（答题页用）
    POST /api/answer                      作答入库：{client_id, learner_id, node_id, index, answer, ts}
                                          → {ok, duplicate, conflict, event_id, server_answer}
    GET  /api/report/{learner_id}         学习报告：事件列表 + 每个知识点的作答次数
    POST /api/admin/reset                 清空（测试用）
前端构建产物 dist/ 挂在 /（SPA：未命中的路径回退 index.html）。
"""

from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import store

app = FastAPI(title="启思学习助手 API（实验三 PWA）", version="3.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, "..", "frontend", "dist")

QUESTIONS = {
    "series_convergence": [
        {"q": "下面哪个级数一定收敛？", "options": ["∑1/n", "∑1/n²", "∑1", "∑(-1)ⁿ"], "answer": 1},
        {"q": "级数收敛的必要条件是？", "options": ["部分和有界", "通项趋于 0", "通项单调", "项为正"], "answer": 1},
        {"q": "调和级数 ∑1/n 的性质是？", "options": ["收敛", "发散", "条件收敛", "绝对收敛"], "answer": 1},
    ],
    "harmonic_series": [
        {"q": "调和级数的部分和大约按什么增长？", "options": ["常数", "ln n", "n", "n²"], "answer": 1},
        {"q": "判断调和级数发散常用的方法是？", "options": ["比值法", "积分判别法", "洛必达", "泰勒"], "answer": 1},
        {"q": "「通项趋于 0」能否保证级数收敛？", "options": ["能", "不能", "仅正项级数能", "仅交错级数能"], "answer": 1},
    ],
    "linear_system": [
        {"q": "方程组有唯一解的充要条件是？", "options": ["r(A)=r(A|b)=n", "r(A)<n", "r(A)≠r(A|b)", "|A|=1"], "answer": 0},
        {"q": "r(A)=r(A|b)<n 时解的个数是？", "options": ["0", "1", "无穷多", "不确定"], "answer": 2},
        {"q": "无解时秩满足？", "options": ["r(A)=r(A|b)", "r(A)<r(A|b)", "r(A)>r(A|b)", "相等且为 n"], "answer": 1},
    ],
}


class AnswerReq(BaseModel):
    client_id: str
    learner_id: str = "u_1001"
    node_id: str
    index: int
    answer: int
    ts: int = 0


@app.get("/api/health")
def health():
    return {"ok": True, "events": len(store.events)}


@app.get("/api/questions/{node_id}")
def questions(node_id: str):
    if node_id not in QUESTIONS:
        raise HTTPException(status_code=404, detail="知识点不存在")
    return {"node_id": node_id, "items": QUESTIONS[node_id]}


@app.post("/api/answer")
def answer(req: AnswerReq):
    if not req.client_id or not req.node_id:
        raise HTTPException(status_code=400, detail="client_id 与 node_id 必填")
    return store.submit(req.client_id, req.learner_id, req.node_id, req.index,
                        req.answer, req.ts or 0)


@app.get("/api/report/{learner_id}")
def report(learner_id: str):
    return store.report(learner_id)


@app.post("/api/admin/reset")
def admin_reset():
    store.reset()
    return {"ok": True}


@app.post("/api/admin/replay/{client_id}")
def replay_demo(client_id: str):
    """测试用：把某个 client_id 再提交一次，验证 duplicate=true。"""
    ev = next((e for e in store.events if e["client_id"] == client_id), None)
    if not ev:
        raise HTTPException(status_code=404, detail="没有这条 client_id")
    return store.submit(ev["client_id"], ev["learner_id"], ev["node_id"],
                        ev["index"], ev["answer"], ev["ts"] - 1)


# ---- 静态资源（SPA 回退）------------------------------------------------
if os.path.isdir(DIST):
    app.mount("/assets", StaticFiles(directory=os.path.join(DIST, "assets")), name="assets")
    app.mount("/icons", StaticFiles(directory=os.path.join(DIST, "icons")), name="icons")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="not found")
        f = os.path.join(DIST, full_path)
        if full_path and os.path.isfile(f):
            return FileResponse(f)
        return FileResponse(os.path.join(DIST, "index.html"))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
