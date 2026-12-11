#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""查询改写 / 同义词（rewrite.py）—— 加分题 A

规则很土但有效：命中关键词就补上「同义表述」，把口语化问题拉到语料用词上，
专门解决「语义鸿沟」类失败（用户说「一个一个找」，语料里写的是「哈希表 / 查找」）。

只在 hybrid 检索前调用，原查询保持不变（便于对照）。
"""

from __future__ import annotations

import re

# (正则, 要补的词, 说明)
RULES: list[tuple[str, list[str], str]] = [
    (r"二分之一|三分之一|一直加|无限加", ["调和级数", "发散", "部分和"], "口语「1+1/2+1/3」→ 调和级数"),
    (r"查表|一个一个找|挨个找|查找快", ["哈希表", "哈希", "查找", "平均复杂度"], "口语「查表」→ 哈希表"),
    (r"顺不顺手|好不好用|界面.*顺", ["可用性", "满意度", "效率"], "口语「顺手」→ 可用性"),
    (r"交错|条件收敛|绝对收敛", ["交错级数", "绝对收敛", "条件收敛"], "补：绝对/条件收敛"),
    (r"p\s*级数|收敛半径", ["p 级数", "幂级数", "收敛半径"], "补：p 级数 / 幂级数"),
    (r"比值|判别法", ["比值判别法"], "补：比值判别法"),
    (r"复合函数|内层|里面那层", ["复合函数", "链式法则", "内层"], "补：复合函数 / 链式法则"),
    (r"矩阵.*顺序|交换", ["矩阵乘法", "交换律"], "补：矩阵乘法 / 交换律"),
    (r"最坏|退化", ["快速排序", "最坏情况"], "补：快速排序的最坏情况"),
    (r"出声|一边操作|说出想法", ["出声思考", "自然表达"], "补：出声思考法"),
]


def rewrite(query: str) -> tuple[str, str | None]:
    """返回 (改写后的查询, 命中的规则说明列表或 None)。"""
    extra: list[str] = []
    hits: list[str] = []
    for pattern, words, desc in RULES:
        if re.search(pattern, query):
            added = [w for w in words if w not in query and w not in extra]
            if added:
                extra.extend(added)
                hits.append(desc)
    if not extra:
        return query, None
    return query + " " + " ".join(extra), "；".join(hits)
