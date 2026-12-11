#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""编排层（orchestrator.py）——实验二在实验一的基础上加了「语料 + 检索 + 数字孪生」

    self.graphs   : 启动时加载四门课 + 新增课程，并自动切分语料
    self.retriever: BM25 / 向量 / GraphRAG 三路召回 + RRF 融合
    self.twin     : 学习者数字孪生（掌握度、薄弱点）
    self.llm      : 与实验一同一套网关（没 Key 时自动降级到规则引擎）
"""

from __future__ import annotations

import json
import os

from agents import Agents
from llm_gateway import LLMGateway
from retriever import Retriever, build_corpus
from rule_engine import RuleEngine

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")

# 新增课程只要在这里登记一行，重启后语料自动重建
COURSE_FILES = ["kg_math", "kg_calculus", "kg_linalg", "kg_code", "kg_mycourse"]

os.environ.setdefault("LLM_ENV_FILE", os.path.join(HERE, ".env"))


class Orchestrator:
    def __init__(self):
        self.graphs: dict[str, dict] = {}
        for name in COURSE_FILES:
            p = os.path.join(DATA, name + ".json")
            if os.path.exists(p):
                self.graphs[name] = json.load(open(p, encoding="utf-8"))

        self.corpus = build_corpus(self.graphs)
        self.retriever = Retriever(self.corpus, self.graphs)

        # 知识卡：从图谱里抽出 id → {title, summary, pitfall, items}
        self.knowledge: dict[str, dict] = {}
        self.node_course: dict[str, str] = {}
        for gname, g in self.graphs.items():
            for n in g.get("nodes", []):
                self.knowledge[n["id"]] = n
                self.node_course[n["id"]] = g.get("subject", gname)

        self.llm = LLMGateway(os.environ["LLM_ENV_FILE"])
        self.rule = RuleEngine()
        self.twin: dict[str, dict] = {
            "u_1001": {"mastery": {"sequence_limit": 0.6, "derivative_def": 0.5}, "weak": ["series_convergence"]},
        }
        self.fallback_count = 0
        self.agents = Agents(self)

    # -- 统计 ---------------------------------------------------------------
    def rag_stats(self) -> dict:
        by_course = {}
        for b in self.corpus:
            by_course[b.subject] = by_course.get(b.subject, 0) + 1
        return {"blocks": len(self.corpus), "courses": len(self.graphs),
                "nodes": len(self.knowledge), "by_course": by_course,
                "rrf_k": 60, "embedding": "hash-tfidf-2048"}

    # -- 检索 ---------------------------------------------------------------
    def search(self, query: str, mode: str = "hybrid", top_k: int = 5, rewrite: bool = False) -> dict:
        out = self.retriever.search(query, mode=mode, top_k=top_k, rewrite=rewrite)
        out["stats"] = {"blocks": len(self.corpus), "modes": ["bm25", "vector", "graph", "hybrid"]}
        return out

    # -- 图谱 / 路径 ---------------------------------------------------------
    def kg(self, uid: str) -> dict:
        nodes = [{"id": n["id"], "name": n["name"], "course": self.node_course.get(n["id"]),
                  "mastery": self.twin.get(uid, {}).get("mastery", {}).get(n["id"], 0.3)}
                 for n in self.knowledge.values()]
        edges = []
        for n in self.knowledge.values():
            for r in n.get("requires", []):
                if r in self.knowledge:
                    edges.append({"from": r, "to": n["id"]})
        return {"uid": uid, "nodes": nodes, "edges": edges}

    def learning_path(self, uid: str) -> list[dict]:
        """按依赖关系拓扑排序，掌握度低的排前面（薄弱点优先）。"""
        order, seen = [], set()

        def visit(nid):
            if nid in seen:
                return
            seen.add(nid)
            for r in self.knowledge.get(nid, {}).get("requires", []):
                if r in self.knowledge:
                    visit(r)
            order.append(nid)

        for nid in self.knowledge:
            visit(nid)
        mastery = self.twin.get(uid, {}).get("mastery", {})
        return [{"node_id": nid, "title": self.knowledge[nid]["name"],
                 "mastery": mastery.get(nid, 0.3), "order": i}
                for i, nid in enumerate(sorted(order, key=lambda x: (mastery.get(x, 0.3), x)))]

    # -- 对话（沿用实验一，但注入检索证据）-------------------------------------
    def chat(self, message: str, temperature: float = 0.7, history: list[dict] | None = None) -> dict:
        reply = self.llm.chat([{"role": "system", "content": "你是启思学习助手，回答简洁、准确。"}] +
                              (history or []) + [{"role": "user", "content": message}],
                              temperature=temperature, max_tokens=400)
        if reply:
            return {"reply": reply, "source": "llm", "model": self.llm.model,
                    "latency_ms": self.llm.last_latency_ms}
        self.fallback_count += 1
        return {"reply": self.rule.answer(message), "source": "rule", "model": self.rule.name,
                "fallback_reason": self.llm.last_error}

    def learn(self, node_id: str, message: str, temperature: float = 0.6, use_rag: bool = True) -> dict:
        node = self.knowledge.get(node_id)
        if not node:
            raise KeyError(node_id)
        sources = []
        if use_rag:
            sources = self.search(f"{node['name']} {message}", mode="hybrid", top_k=3)["sources"]
        ctx = (f"当前知识点：{node['name']}\n要点：{node['summary']}\n易错：{node.get('pitfall','')}")
        if sources:
            ctx += "\n参考材料：\n" + "\n".join(f"· {s['text']}" for s in sources)
        reply = self.llm.chat([{"role": "system", "content": "你是启思学习助手的知识点导师。"},
                               {"role": "system", "content": ctx},
                               {"role": "user", "content": message}],
                              temperature=temperature, max_tokens=500)
        refs = [{"node_id": s["node_id"], "title": self.knowledge.get(s["node_id"], {}).get("name", s["node_id"])}
                for s in sources]
        if reply:
            return {"reply": reply, "source": "llm", "model": self.llm.model, "references": refs}
        self.fallback_count += 1
        return {"reply": self.rule.answer(message, node), "source": "rule",
                "model": self.rule.name, "references": refs}


orchestrator = Orchestrator()
