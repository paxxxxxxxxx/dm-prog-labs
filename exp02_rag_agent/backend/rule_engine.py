#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线规则引擎（rule_engine.py）

作用：没有 API Key、网络不通、模型 429/超时时，系统仍然要「能用」——
由这里按关键词与知识点给出结构化回复，保证功能完整（但不具备开放生成能力）。

这是「零配置可用」降级策略的落点：网关返回 None，orchestrator 落到这里。
"""

from __future__ import annotations

import re
from typing import Iterable

RULES: list[tuple[str, str, str]] = [
    # (正则, 主题, 回复模板)
    (r"收敛|极限|趋近|趋于", "收敛",
     "【规则引擎·收敛】\n"
     "定义：如果一个数列的项随着项数增大，越来越接近某个固定的数，就说它收敛到这个数。\n"
     "生活例子：往杯子里倒水，每次都倒进剩余空间的一半——1/2、3/4、7/8……水量一直在增加，"
     "但永远不会超过 1 杯，而是越来越接近 1 杯。这里的 1 就是它的极限。\n"
     "判断方法：看「剩余量」是否趋于 0；剩余量趋于 0，就说明原数列收敛。\n"
     "（本段由规则模板生成，未经过大模型推理）"),
    (r"导数|斜率|变化率|切线", "导数",
     "【规则引擎·导数】\n"
     "定义：导数描述函数在某一点的变化快慢，几何上就是切线的斜率。\n"
     "生活例子：开车时仪表盘上的「瞬时速度」就是位置对时间的导数。\n"
     "（本段由规则模板生成）"),
    (r"积分|面积|累积", "积分",
     "【规则引擎·积分】\n"
     "定义：积分是把无限多个小量累加起来，几何上可以理解为曲线下的面积。\n"
     "生活例子：把每一秒的用水量加起来就是总用水量，这就是积分。\n"
     "（本段由规则模板生成）"),
    (r"规划|计划|怎么学|学习路线|安排", "学习规划",
     "【规则引擎·学习规划】\n"
     "建议按「概念 → 例题 → 变式 → 复述」四步走：\n"
     "1) 先用一句话说清这个知识点的定义；\n"
     "2) 做 2 道课本例题，只关注思路；\n"
     "3) 换一个条件做变式，检验是否真懂；\n"
     "4) 合上书用自己的话讲一遍，讲不通的地方就是没懂的地方。\n"
     "（本段由规则模板生成）"),
    (r"怎么用|使用方法|怎么玩|功能", "使用说明",
     "【规则引擎·使用说明】\n"
     "这个页面是「启思学习助手」：左侧选一个知识点进入导师对话，右下角「自由问答」可以问任何问题。\n"
     "当前处于离线规则模式，回答来自内置模板；配置大模型 Key 后会自动切换为真实生成。\n"
     "（本段由规则模板生成）"),
]


class RuleEngine:
    """关键词 + 模板；故意做得简单，用来对照大模型的能力差距。"""

    name = "rule-engine"

    def __init__(self):
        self.hits = 0

    def answer(self, message: str, knowledge: dict | None = None) -> str:
        self.hits += 1
        text = (message or "").strip()

        for pattern, _topic, template in RULES:
            if re.search(pattern, text):
                return template

        if knowledge:
            return (f"【规则引擎·{knowledge['title']}】\n"
                    f"{knowledge['summary']}\n"
                    f"建议先看要点再看例题；有不懂的地方可以继续问。\n"
                    f"（本段由规则模板生成）")

        return ("【规则引擎】当前处于离线规则模式，我只能回答与知识点相关的固定问题。\n"
                "试试问：什么是收敛？怎么规划学习？这个页面怎么用？\n"
                "配置大模型 Key 后，这里会变成真正的自由对话。\n"
                "（本段由规则模板生成）")

    def answer_messages(self, messages: Iterable[dict]) -> str:
        """给网关同构的入口：取最后一条 user 消息。"""
        last = ""
        for m in messages:
            if m.get("role") == "user":
                last = m.get("content", "")
        return self.answer(last)
