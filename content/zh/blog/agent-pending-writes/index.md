---
title: "天气查询超时了，查手册的 Agent 要再跑一遍吗？"
summary: "两个分支一起出发，只有一个交卷。关掉 SQLite 连接、重新编译 LangGraph，再看恢复时到底调用了谁。"
tags: ["Agent 架构笔记", "LangGraph", "并行恢复", "CropWise"]
date: "2026-05-21"
authors: ["me"]
listing_image: "images/studio-7d537fb6204bd87e2b3a133715f33598.webp"
cover_alt: "两条传送带通向同一只空托盘，水稻手册在玻璃罩里，只有雨云被重试箭头环绕"
agent_chapter: agents
agent_order: 40
agent_lab: agents
agent_project: agricultural-qa-agent
---

给一个查资料的助手加上天气查询，我最不愿意看到的情况，是天气接口慢了一次，读过的手册也要重新付费读一遍。

在 CropWise 的 [QueryRouter](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/query_router.py) 里，时间词和具体作物都影响路由。之前我一直盯着谁先跑。这次换个条件，地点已经选好，手册和天气互不依赖，干脆让它们一起出发。

我想知道的只有一件事。**恢复以后，手册查询的累计次数是 1 还是 2？**

## 让第二条路只失败一次

我用两个普通函数代替两个执行单元。查手册的函数返回版本 M3，天气函数第一次抛出超时，第二次返回地点和预报编号。汇总节点得等两边齐了才能动。函数里没有模型，便于把重试次数数清楚。

```python
graph.add_edge(START, "manual")
graph.add_edge(START, "weather")
graph.add_edge(
    ["manual", "weather"], "merge"
)
```

第一次调用报错后，汇总计数是零。读运行快照，`next` 里只列着 `weather`。我还是有点担心，可能只是内存里正好留着刚才的结果。于是把 SQLite 连接关掉，用同一个文件再开一个保存器，重新编译整张图。

```python
cfg = {"configurable": {"thread_id": "P7"}}
finished = app.invoke(None, cfg)
```

| 累计调用 | 手册 | 天气 | 汇总 |
|---|---:|---:|---:|
| 首次报错 | 1 | 1 | 0 |
| 恢复 P7 | 1 | 2 | 1 |
| 另开 P8 | 2 | 3 | 2 |

第二行返回 `M3/NC-W2`。最后一行是对照，我换成 P8，重新传入同一地点，三个节点各跑了一次。计数器放在图外面，整组实验共用，读表时要看相邻两行的差。

## 半步也能存下来

我以前把检查点想成一张合照，得等所有人到齐才拍。读了 [LangGraph 的 pending writes 说明](https://docs.langchain.com/oss/python/langgraph/checkpointers)才发现，还能单独保存同一步里已经完成的节点输出。整步还没成功，手册结果已经可以被恢复流程利用。

这里有个限制。假设天气函数已经向外部服务发了请求，回包之前超时，它仍然会再进一次。图里没拿到结果，外面那次调用也许已经计费。查账得留服务商请求编号。

## 值得重查的反倒可能是成功那条路

如果隔了三天才恢复，M3 已经被撤回，直接沿用它会给出过期引用。我会先把手册版本和生效状态交给汇总前的校验步骤。手册更新了就重新查，没变才复用。天气单独按预报有效期判断。

原本我拿“少跑一次”当验收条件。现在想补一句，读者点开那条引用时，它还应该有效。

*12 月 18 日复跑。LangGraph 1.1.6、SQLite 保存器 3.2.0。在一个 Python 进程里重建图和连接，没有请求真实天气或模拟整机故障。*
