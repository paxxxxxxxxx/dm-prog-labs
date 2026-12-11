#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""五大智能体与六步闭环（agents.py）

    Planner  → 依据学习者目标与画像，排出要学的知识点路径
    Curator  → 调 Retriever 取证据块（这一步决定后面回答有没有依据）
    Tutor    → 用证据组织讲解，并回传「参考」块（前端显示为引用徽标）
    Tester   → 从知识点题库抽题、判分
    Analyst  → 更新数字孪生：掌握度、薄弱点、下次计划
    报告      → 汇总成本次学习报告（第六步的产出）

没有大模型时，Tutor 走模板（但引用的是真实检索到的块），链路照样能跑通。
"""

from __future__ import annotations

import time
from typing import Any


class Agents:
    def __init__(self, orchestrator):
        self.o = orchestrator

    # 1 ---------------------------------------------------------------
    def planner(self, uid: str, goal: str) -> dict:
        path = self.o.learning_path(uid)
        # 目标里提到的知识点优先，其余按路径顺序补足
        hits = [n for n in path if n["title"] and n["title"] in goal]
        ordered = hits + [n for n in path if n not in hits]
        return {"agent": "Planner", "goal": goal,
                "plan": [{"node_id": n["node_id"], "title": n["title"]} for n in ordered[:3]],
                "reason": "目标命中优先，其次按图谱依赖顺序"}

    # 2 ---------------------------------------------------------------
    def curator(self, query: str, top_k: int = 3) -> dict:
        t0 = time.perf_counter()
        res = self.o.retriever.search(query, mode="hybrid", top_k=top_k)
        return {"agent": "Curator", "ms": round((time.perf_counter() - t0) * 1000, 1),
                "sources": res["sources"], "signals": res["signals"]}

    # 3 ---------------------------------------------------------------
    def tutor(self, node_id: str, question: str, sources: list[dict]) -> dict:
        node = self.o.knowledge.get(node_id) or {}
        evidence = "\n".join(f"· {s['text']}" for s in sources[:3])
        reply = self.o.llm.chat([
            {"role": "system", "content": "你是启思学习助手的导师，只依据给定证据回答。"},
            {"role": "user", "content": f"证据：\n{evidence}\n\n问题：{question}"},
        ], temperature=0.3, max_tokens=400)
        if not reply:
            # 模板兜底：仍然引用真实证据
            reply = (f"【{node.get('name', node_id)}】{node.get('summary', '')}\n"
                     f"你问的是「{question}」，依据检索到的 {len(sources)} 段材料：\n{evidence}\n"
                     f"注意：{node.get('pitfall', '')}")
        return {"agent": "Tutor", "reply": reply, "source": "llm" if self.o.llm.enabled else "rule",
                "references": [{"node_id": s["node_id"], "block": s["block"]} for s in sources[:3]]}

    # 4 ---------------------------------------------------------------
    def tester(self, node_id: str) -> dict:
        node = self.o.knowledge.get(node_id) or {}
        items = node.get("items", [])
        if not items:
            return {"agent": "Tester", "item": None}
        it = items[0]
        return {"agent": "Tester", "item": {"q": it["q"], "options": it["options"],
                                            "answer": it["answer"], "explain": it["explain"]}}

    # 5 ---------------------------------------------------------------
    def analyst(self, uid: str, node_id: str, correct: bool) -> dict:
        twin = self.o.twin.setdefault(uid, {"mastery": {}, "weak": []})
        cur = twin["mastery"].get(node_id, 0.4)
        twin["mastery"][node_id] = round(min(1.0, cur + (0.2 if correct else -0.15)), 2)
        if not correct and node_id not in twin["weak"]:
            twin["weak"].append(node_id)
        if correct and node_id in twin["weak"]:
            twin["weak"].remove(node_id)
        return {"agent": "Analyst", "node_id": node_id,
                "mastery": twin["mastery"][node_id], "weak": list(twin["weak"])}

    # 6 ---------------------------------------------------------------
    def run(self, uid: str, goal: str, answer_correct: bool = True) -> dict:
        """六步闭环：Planner → Curator → Tutor → Tester → Analyst → 报告。"""
        steps: list[dict] = []
        t_all = time.perf_counter()

        plan = self.planner(uid, goal)
        steps.append(plan)
        target = plan["plan"][0] if plan["plan"] else {"node_id": "series_convergence", "title": "级数收敛"}

        cur = self.curator(goal)
        steps.append(cur)

        tut = self.tutor(target["node_id"], goal, cur["sources"])
        steps.append(tut)

        test = self.tester(target["node_id"])
        steps.append(test)

        ana = self.analyst(uid, target["node_id"], answer_correct)
        steps.append(ana)

        report = {
            "agent": "Report",
            "summary": f"本次目标「{goal}」：先学 {target['title']}，掌握度更新为 {ana['mastery']}，"
                       f"薄弱点 {len(ana['weak'])} 个。",
            "total_ms": round((time.perf_counter() - t_all) * 1000, 1),
        }
        steps.append(report)
        return {"uid": uid, "goal": goal, "steps": steps}
