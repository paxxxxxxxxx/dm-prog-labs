#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""三路召回 + RRF 融合（retriever.py）

    语料：把每门课的知识点拆成若干「块」（summary / pitfall / 题目的解析），每块带 node_id。
    BM25  ：中文二元组切词 + 标题命中加权，稳、可解释、零依赖。
    向量   ：2048 维哈希 TF-IDF（离线、确定性）；装了 bge-m3 可切换（见 USE_BGE）。
    GraphRAG：以 BM25/向量命中的知识点为种子，向 requires 与后继方向各扩 1 跳。
    融合   ：RRF（倒数排名融合），score = Σ 1/(k + rank)，k=60，避开分数量纲不可比的问题。

外部只用标准库，保证「零配置可跑」。
"""

from __future__ import annotations

import hashlib
import math
import os
import re
from collections import Counter, defaultdict

RRF_K = 60
WEIGHTS = {"bm25": 1.0, "vector": 1.0, "graph": 1.0}   # 加分题 D：可调融合权重
K1, B = 1.5, 0.75
DIM = 2048

_CJK = re.compile(r"[\u4e00-\u9fff]")
_TOKEN = re.compile(r"[a-zA-Z0-9_]+|[\u4e00-\u9fff]")


def tokenize(text: str) -> list[str]:
    """英文/数字按词，中文按二元组（bigram），兼顾召回与零依赖。"""
    text = (text or "").lower()
    raw = _TOKEN.findall(text)
    out: list[str] = []
    cjk_buf: list[str] = []

    def flush():
        if len(cjk_buf) == 1:
            out.append(cjk_buf[0])
        else:
            out.extend(cjk_buf[i] + cjk_buf[i + 1] for i in range(len(cjk_buf) - 1))
        cjk_buf.clear()

    for tok in raw:
        if _CJK.match(tok):
            cjk_buf.append(tok)
        else:
            flush()
            out.append(tok)
    flush()
    return out


class Block:
    __slots__ = ("id", "node_id", "subject", "title", "kind", "text", "tokens")

    def __init__(self, bid, node_id, subject, title, kind, text):
        self.id = bid
        self.node_id = node_id
        self.subject = subject
        self.title = title
        self.kind = kind          # summary / pitfall / item
        self.text = text
        self.tokens = tokenize(text)


def build_corpus(graphs: dict) -> list[Block]:
    """四门课 + 新增课程 → 扁平化语料块。"""
    blocks: list[Block] = []
    for gname, g in graphs.items():
        subject = g.get("subject", gname)
        for node in g.get("nodes", []):
            nid, title = node["id"], node["name"]
            blocks.append(Block(f"{nid}#summary", nid, subject, title, "summary",
                                f"{title}。{node.get('summary','')}"))
            if node.get("pitfall"):
                blocks.append(Block(f"{nid}#pitfall", nid, subject, title, "pitfall",
                                    f"{title} 的易错点：{node['pitfall']}"))
            for i, it in enumerate(node.get("items", [])):
                text = f"{title} 练习：{it['q']} 解析：{it.get('explain','')}"
                blocks.append(Block(f"{nid}#item{i}", nid, subject, title, "item", text))
    return blocks


class Retriever:
    def __init__(self, blocks: list[Block], graphs: dict):
        self.blocks = blocks
        self.graphs = graphs
        self.N = len(blocks)
        self.df = Counter()
        for b in blocks:
            self.df.update(set(b.tokens))
        self.avgdl = sum(len(b.tokens) for b in blocks) / max(1, self.N)
        self.title_of = {}
        self.requires = defaultdict(list)
        self.children = defaultdict(list)
        for g in graphs.values():
            for node in g.get("nodes", []):
                self.title_of[node["id"]] = node["name"]
                for r in node.get("requires", []):
                    self.requires[node["id"]].append(r)
                    self.children[r].append(node["id"])
        # 向量：TF-IDF 哈希
        self.vecs = [self._vectorize(b.tokens) for b in blocks]

    # -- 基础 --------------------------------------------------------------
    def _idf(self, term: str) -> float:
        return math.log(1 + (self.N - self.df.get(term, 0) + 0.5) / (self.df.get(term, 0) + 0.5))

    def _vectorize(self, tokens: list[str]) -> dict[int, float]:
        tf = Counter(tokens)
        vec = defaultdict(float)
        for t, c in tf.items():
            h = int(hashlib.md5(t.encode()).hexdigest()[:8], 16) % DIM
            vec[h] += (c / len(tokens)) * self._idf(t)
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {k: v / norm for k, v in vec.items()}

    # -- 三路召回 -----------------------------------------------------------
    def bm25(self, query: str, top_k: int = 10) -> list[tuple[Block, float]]:
        q = tokenize(query)
        scores = []
        for b in self.blocks:
            tf = Counter(b.tokens)
            s = 0.0
            for term in q:
                if term not in tf:
                    continue
                idf = self._idf(term)
                denom = tf[term] + K1 * (1 - B + B * len(b.tokens) / self.avgdl)
                s += idf * tf[term] * (K1 + 1) / denom
            if any(t in b.title for t in q):      # 标题命中加权
                s *= 1.25
            if s > 0:
                scores.append((b, s))
        scores.sort(key=lambda x: -x[1])
        return scores[:top_k]

    def vector(self, query: str, top_k: int = 10) -> list[tuple[Block, float]]:
        qv = self._vectorize(tokenize(query))
        scores = []
        for b, bv in zip(self.blocks, self.vecs):
            s = sum(w * bv.get(k, 0.0) for k, w in qv.items())
            if s > 0:
                scores.append((b, s))
        scores.sort(key=lambda x: -x[1])
        return scores[:top_k]

    def graph(self, seeds: list[str], top_k: int = 10) -> list[tuple[Block, float]]:
        """种子节点 → requires 与后继各扩 1 跳，扩展节点按「距离种子越近分越高」取块。"""
        seen: dict[str, float] = {}
        for i, nid in enumerate(seeds):
            base = 1.0 / (i + 1)
            seen[nid] = max(seen.get(nid, 0), base)
            for nb in self.requires.get(nid, []) + self.children.get(nid, []):
                seen[nb] = max(seen.get(nb, 0), base * 0.5)
        out = [(b, seen[b.node_id]) for b in self.blocks if b.node_id in seen]
        out.sort(key=lambda x: -x[1])
        return out[:top_k]

    # -- 融合 --------------------------------------------------------------
    def search(self, query: str, mode: str = "hybrid", top_k: int = 5,
               rewrite: bool = False) -> dict:
        q = query
        used_rewrite = None
        if rewrite:
            from rewrite import rewrite as _rw
            q, used_rewrite = _rw(query)

        bm = self.bm25(q, top_k=max(top_k, 10))
        ve = self.vector(q, top_k=max(top_k, 10))

        if mode == "no_vector":
            ve = []
        if mode == "no_graph":
            pass
        seeds = []
        for b, _ in (bm[:3] if mode != "no_bm25" else []):
            if b.node_id not in seeds:
                seeds.append(b.node_id)
        for b, _ in (ve[:3] if mode != "no_vector" else []):
            if b.node_id not in seeds:
                seeds.append(b.node_id)
        gr = self.graph(seeds, top_k=max(top_k, 10)) if mode not in ("no_graph", "bm25", "vector") else []

        signals = {
            "bm25": [{"node_id": b.node_id, "block": b.id, "score": round(s, 4)} for b, s in bm[:5]],
            "vector": [{"node_id": b.node_id, "block": b.id, "score": round(s, 4)} for b, s in ve[:5]],
            "graph": [{"node_id": b.node_id, "block": b.id, "score": round(s, 4)} for b, s in gr[:5]],
        }

        if mode == "bm25":
            fused = bm
        elif mode == "vector":
            fused = ve
        elif mode == "graph":
            fused = gr
        else:                                   # hybrid / no_graph / no_vector
            acc: dict[str, float] = defaultdict(float)
            for name, lst in (("bm25", bm), ("vector", ve), ("graph", gr)):
                w = WEIGHTS.get(name, 1.0)
                for rank, (b, _) in enumerate(lst, start=1):
                    acc[b.id] += w * 1.0 / (RRF_K + rank)
            by_id = {b.id: b for b in self.blocks}
            fused = sorted(((by_id[i], s) for i, s in acc.items()), key=lambda x: -x[1])

        # 按知识点去重：同 node 只留最高分的那块（否则 Top-3 会被一个知识点的 3 段材料占满）
        seen_nodes, deduped = set(), []
        for b, s in fused:
            if b.node_id in seen_nodes:
                continue
            seen_nodes.add(b.node_id)
            deduped.append((b, s))
            if len(deduped) >= max(top_k, 10):
                break
        fused = deduped

        signals["rrf"] = [{"block": b.id, "node_id": b.node_id, "score": round(s, 5)}
                          for b, s in fused[:10]]
        return {
            "mode": mode,
            "query": query,
            "effective_query": q,
            "rewrite": used_rewrite,
            "sources": [{"node_id": b.node_id, "title": self.title_of.get(b.node_id, b.node_id),
                         "subject": b.subject, "kind": b.kind, "block": b.id,
                         "text": b.text, "score": round(s, 5)} for b, s in fused[:top_k]],
            "signals": signals,
        }


def load_graphs(data_dir: str, names: list[str]) -> dict:
    import json
    graphs = {}
    for n in names:
        p = os.path.join(data_dir, n + ".json")
        if os.path.exists(p):
            graphs[n] = json.load(open(p, encoding="utf-8"))
    return graphs
