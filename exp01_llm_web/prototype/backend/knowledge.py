#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""知识图谱的极简替身（knowledge.py）

真实系统里这里是图谱 + 检索；本实验的重点是网关与降级，
所以这里只保留「知识点 → 摘要 / 关联」这一层，够导师对话注入上下文即可。
"""

KNOWLEDGE = {
    "k_limit": {
        "title": "极限",
        "summary": "极限描述「无限靠近」：当自变量趋近某值时，函数值趋近的那个数。它是导数与积分的地基。",
        "related": ["k_convergence", "k_derivative"],
        "example": "把 1 分成越来越小的份：1/2、1/4、1/8……分得越多，单份越接近 0，但永远不是 0。",
    },
    "k_convergence": {
        "title": "收敛",
        "summary": "数列或级数的项随着项数增大而越来越接近某个固定值，就叫收敛；否则发散。",
        "related": ["k_limit"],
        "example": "往杯子里每次倒进剩余空间的一半，水量趋于 1 杯而不会超过 1 杯。",
    },
    "k_derivative": {
        "title": "导数",
        "summary": "函数在某点处的变化率，几何上是切线斜率；用来判断增减、求极值。",
        "related": ["k_limit"],
        "example": "汽车仪表盘的瞬时速度，就是里程对时间的导数。",
    },
}


def get(node_id: str) -> dict | None:
    item = KNOWLEDGE.get(node_id)
    if not item:
        return None
    return {"node_id": node_id, **item}


def list_nodes() -> list[dict]:
    return [{"node_id": k, "title": v["title"]} for k, v in KNOWLEDGE.items()]
