#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""编排层（orchestrator.py）

系统里只有这里持有网关与规则引擎的实例：
    有模型    → 走 llm.chat()
    没模型 / 失败 → 走 rule.answer()，并把失败原因留在 llm.last_error 里

业务代码（main.py 的路由）不直接碰供应商，只调 orchestrator。
"""

from __future__ import annotations

import knowledge
from llm_gateway import LLMGateway
from rule_engine import RuleEngine

SYSTEM_PROMPT = "你是启思学习助手，回答简洁、准确。"
LEARN_SYSTEM = (
    "你是启思学习助手的知识点导师。只围绕当前知识点回答，必要时举一个生活例子；"
    "不知道就说不知道，不要编造。"
)


class Orchestrator:
    def __init__(self, env_file: str | None = None):
        self.llm = LLMGateway(env_file)
        self.rule = RuleEngine()
        self.fallback_count = 0

    def chat(self, message: str, temperature: float = 0.7, max_tokens: int = 400,
             history: list[dict] | None = None) -> dict:
        """自由问答：有模型就用模型，否则降级到规则引擎。"""
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        if history:
            messages += history
        messages.append({"role": "user", "content": message})

        reply = self.llm.chat(messages, temperature=temperature, max_tokens=max_tokens)
        if reply:
            return {"reply": reply, "source": "llm", "model": self.llm.model,
                    "latency_ms": self.llm.last_latency_ms}
        self.fallback_count += 1
        return {"reply": self.rule.answer(message), "source": "rule", "model": self.rule.name,
                "latency_ms": None, "fallback_reason": self.llm.last_error}

    def learn(self, node_id: str, message: str, temperature: float = 0.6) -> dict:
        """导师对话：必须带知识点，注入该知识点的上下文。"""
        item = knowledge.get(node_id)
        if not item:
            raise KeyError(node_id)
        ctx = (f"当前知识点：{item['title']}\n要点：{item['summary']}\n"
               f"关联：{'、'.join(item['related']) or '无'}")
        messages = [
            {"role": "system", "content": LEARN_SYSTEM},
            {"role": "system", "content": ctx},
            {"role": "user", "content": message},
        ]
        reply = self.llm.chat(messages, temperature=temperature, max_tokens=500)
        if reply:
            return {"reply": reply, "source": "llm", "model": self.llm.model,
                    "references": [{"node_id": node_id, "title": item["title"]}]}
        self.fallback_count += 1
        return {"reply": self.rule.answer(message, item), "source": "rule",
                "model": self.rule.name, "references": [{"node_id": node_id, "title": item["title"]}]}


orchestrator = Orchestrator()
