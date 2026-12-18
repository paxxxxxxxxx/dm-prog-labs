#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""内存存储（store.py）——只做实验三需要的最小模型

    events   : 每条作答事件 {id, learner_id, node_id, index, answer, ts, client_id, received_at}
    clients  : client_id 集合，用于幂等（同 id 重放只记一次，返回 duplicate=true）
    latest   : (learner_id, node_id, index) → 最新一条事件，用于冲突判定（按 ts 保留较新）

真实系统会落库（SQLite/Postgres + 唯一索引 client_id），这里为了「零依赖可复现」用内存 + 一把锁。
进程重启数据清空，report 会从头再记 —— 报告里对这一点有说明。
"""

from __future__ import annotations

import threading
import time
import uuid

_lock = threading.Lock()
events: list[dict] = []
clients: set[str] = set()
latest: dict[tuple, dict] = {}


def reset() -> None:
    with _lock:
        events.clear()
        clients.clear()
        latest.clear()


def submit(client_id: str, learner_id: str, node_id: str, index: int, answer: int,
           ts: int) -> dict:
    """幂等 + 冲突判定后写入。返回 duplicate / conflict / event_id。"""
    with _lock:
        # ---- 幂等：同一个 client_id 只接受一次 ----
        if client_id in clients:
            return {"ok": True, "duplicate": True, "conflict": False,
                    "event_id": None, "server_answer": None}

        key = (learner_id, node_id, index)
        cur = latest.get(key)

        # ---- 冲突：服务端已有更晚的一条 → 保留服务端，标记冲突 ----
        if cur is not None and cur["ts"] > ts:
            clients.add(client_id)          # 该 id 视为已处理，避免反复重放
            return {"ok": True, "duplicate": False, "conflict": True,
                    "event_id": cur["id"], "server_answer": cur["answer"]}

        ev = {"id": uuid.uuid4().hex[:12], "client_id": client_id, "learner_id": learner_id,
              "node_id": node_id, "index": index, "answer": answer, "ts": ts,
              "received_at": int(time.time())}
        events.append(ev)
        clients.add(client_id)
        latest[key] = ev
        return {"ok": True, "duplicate": False, "conflict": False,
                "event_id": ev["id"], "server_answer": answer}


def report(learner_id: str) -> dict:
    with _lock:
        mine = [e for e in events if e["learner_id"] == learner_id]
        by_node: dict[str, int] = {}
        for e in mine:
            by_node[e["node_id"]] = by_node.get(e["node_id"], 0) + 1
        return {"learner_id": learner_id, "total": len(mine), "count_by_node": by_node,
                "events": sorted(mine, key=lambda x: x["ts"])}
