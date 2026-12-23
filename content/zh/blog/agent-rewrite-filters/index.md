---
title: "南昌那份资料排第三，检索助手却说没找到"
summary: "两路检索，四份样本，只有一份符合年份和地区。把过滤挪到截取前面，看看 Agent 还需不需要重写问题。"
tags: ["Agent 工程笔记", "Agentic RAG", "查询改写", "CropWise"]
date: "2026-03-31"
authors: ["me"]
listing_image: "images/studio-22cb3cd03f7502e09c4d75d9de381af1.webp"
cover_alt: "排序器截取了前两张卡片，红书签标出的 2025 年江畔资料排在第三"
agent_chapter: rag
agent_order: 20
agent_lab: rag
agent_project: agricultural-qa-agent
---

“去年南昌的水稻田间记录，有没有原文？”

我把提问时间固定在 2026 年 3 月。这里的“去年”只有一个答案，2025 年。假如检索助手把问题改写成“江西 水稻 种植记录”，它大概更容易搜到东西。我担心的是，**搜到更多以后，它还记不记得用户要找哪一份？**

[CropWise 的作物诊断页](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/frontend/app/crop-diagnosis/page.tsx)提醒用户记录取样位置和时间。我借了这两个字段，给文档搜索出了道小题。下面四条目录都是模拟数据，字母只代表文档编号。

## 从第三名往回查

两路候选分别是 `A C B` 和 `C A D`。我直接调用项目的 [rrf_fusion](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/rrf_fusion.py)，沿用默认参数。两路各占一半权重，排第一的贡献是 0.5 除以 61，第二是 0.5 除以 62。

| 编号 | 目录标注 | 融合分 |
|---|---|---:|
| A | 南昌，2024 | 0.01626124 |
| C | 九江，2025 | 0.01626124 |
| B | 南昌，2025 | 0.00793651 |
| D | 南昌，年份缺失 | 0.00793651 |

A 和 C 都被找到了两次。B 只在第一路末尾出现一次。同分时，这次输入先遇到 B，再遇到 D。哪怕把最后两名调换，只要先取前两条，结果都一样。A 差一年，C 差一个城市，过滤完空了。

我原本想试三种改写，跑到这一步，先把改写关了。原来的候选里明明有 B。

```python
def matches(d):
    m = d["metadata"]
    return (m.get("place") == "南昌"
            and m.get("year") == 2025)

eligible = [
    [d for d in lane if matches(d)]
    for lane in lanes
]
answer = rrf_fusion(eligible)[:2]
```

同样两路输入，这回只剩 B。再把年份换成 2023，结果仍然为空。这个对照我很在意，否则“终于搜到一条”很容易掩盖条件被悄悄放宽的问题。

## 给改写器留一点自由

[LangGraph 的检索示例](https://docs.langchain.com/oss/python/langgraph/agentic-rag)会判断材料是否相关，再决定回答或改写。我会在进入改写之前多记两个数，原始候选数、满足明确条件的候选数。前者为零，可以试试“田间日志”这样的近义词。后者在截取时才归零，应该回头调查询顺序。

这里还有个容易忽视的上限。假如每一路只肯返回两条，B 进不了应用层，上面的 Python 也救不回来。能在检索端传结构化过滤条件时，我会把城市和年份一块传下去。做不到，就在有限预算内多取一页，并把结论写成“已查的材料里没有匹配记录”。

至于 D，我愿意把它列在“年份待核对”下面。用户找旧记录，有时候正是为了补这个日期。把它混进正文会误导人，直接扔掉也有点可惜。

*2026 年 12 月 18 日补测。排序用了 CropWise 原函数，两路候选由脚本给定，未调用向量库或大模型。*
