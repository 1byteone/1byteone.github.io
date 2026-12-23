---
title: "同一块田，一个 Agent 说在下雨，另一个说天晴"
summary: "交换两条天气记录的顺序，普通字典给出了相反结论。我在 LangGraph 汇总节点里保留来源，让冲突能被人看到。"
tags: ["Agent 工程笔记", "LangGraph", "多智能体", "CropWise"]
date: "2026-09-24"
authors: ["me"]
listing_image: "images/studio-5e56ecacb45cd84abeba692a33778960.webp"
cover_alt: "一枚夹子夹着同一座灯塔的两张照片，一张晴空日落，一张暴雨巨浪"
agent_chapter: agents
agent_order: 20
agent_lab: agents
agent_project: agricultural-qa-agent
---

如果我先看气象站，再看现场记录，七号地是晴天。把两个窗口换个顺序，七号地开始下雨了。

我一开始以为要讨论哪条消息更新。把样本缩到只剩两行，才发现时间标签完全相同，是我用的字典帮我做了选择。

## 合并的时候丢了一个人说的话

[CropWise 的问题路由](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/query_router.py)把天气查询当成一种工具意图。沿着这条路径，我试着给汇总节点接两路输入，一路代表站点，一路代表田间记录。下面的 `P7/14` 表示同一天七号地的 14 时观测窗口。

```python
a = ("P7/14", "station", "rain")
b = ("P7/14", "field", "clear")
last = {k: value for k, source, value in [a, b]}
```

写到第三行时我已经把来源扔掉了。把列表换成 `[b, a]`，结果就从晴变成雨。到这一步，后面的模型拿到的永远只有一个值，提示词再强调“有冲突时请指出”也没什么用。

## 让两条记录都进状态

[LangGraph 的状态合并规则](https://docs.langchain.com/oss/python/langgraph/graph-api)允许给字段指定 reducer。我的两个节点从同一个起点并行出发，各自返回一条三元组。合并时保留时间窗口、来源和读数，完全相同的三元组才合并成一条。

```python
def combine(left, right):
    return sorted(set(left) | set(right))

class Weather(TypedDict):
    readings: Annotated[list[tuple[str, str, str]], combine]
```

接下来按地块和时间窗口分组。同组出现两种值，就返回“待核对”。再补一条 C，代表同一地块 15 时的现场晴天。表里的“覆盖写”是单独写的字典对照，图运行的结果在最后一列。

| 输入 | 覆盖写，14 时 | 汇总判断 |
|---|---|---|
| A、B | 晴 | 待核对 |
| B、A | 雨 | 待核对 |
| A、A | 雨 | 雨 |
| A、C | 雨 | 两个时段 |

我把三条输入的六种排列也跑了一遍，对每一种都检查先合并前两条和先合并后两条是否一致。这个断言比盯着一次并行日志猜调度顺序省心。

## 下一句应该问什么

如果是我在用这个助手，我希望看到“站点报雨，田间记录为晴”，下面有两个时间和地点可点。站点离这块田多远？现场记录是 14 时观察的，还是 14 时才上传的？有了这些信息，才能判断两份记录讲的是不是同一件事。

这个小实现也有代价。同一来源同一时段主动更正读数，会被我留下两个不同的值。真实数据要补观测编号和修订关系，先处理同一条记录的更正，再比较不同来源。要是确实想统计两次独立上报，三元组去重也太粗了。

这次我给汇总节点留的验收题很短。交换两个分支的输入，用户看到的分歧还在不在？

*2026 年 12 月 19 日补记复测。LangGraph 1.1.6，实际运行双分支图。天气是构造输入，未接现场设备或调用模型。*
