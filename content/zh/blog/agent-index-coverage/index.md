---
title: "搜索能找到我的笔记，为什么检索对照里连名次都没有？"
summary: "拿博客里 82 份中文文档做一次 BGE-M3 重建。旧文档的分数一分没动，十道题里却有三道换了第一名。"
tags: ["Agent 工程笔记", "Pixel Lab", "BGE-M3", "检索评测"]
date: "2026-12-18"
authors: ["me"]
listing_image: "images/studio-4c325e9d101053c62d27c6716ed84446.webp"
cover_alt: "档案抽屉里排列着海图卡片，台灯只照亮了前几张，后面的卡片仍在阴影里"
agent_chapter: rag
agent_order: 10
agent_lab: knowledge
---

我拿自己写过的 SSE 连接清理笔记，试了试博客里的检索对照。按标题能搜到文章。切到第五题“客户端断开后如何释放资源”，语义检索的前三条里没有它。

起初我想改问题，把“断开”换成“重连”。后来发现，哪怕把展示条数加到一百也找不到它。

## 先数一数有资格参与排名的文章

这篇用[第四辑刚发布时的站点](https://github.com/1byteone/1byteone.github.io/blob/15dec44670ff4bd80c4fab4118f0d7908dc641f3/data/pixel_similarity.json)做底稿。中文有 78 篇文章，加上 4 个项目，普通检索可以读到 82 份材料。构建像素主题时，Hugo 留下了这样一行提示。

```text
Pixel Lab zh uses 40 of 82 documents in fixed examples.
```

我翻到[生成语料的模板](https://github.com/1byteone/1byteone.github.io/blob/15dec44670ff4bd80c4fab4118f0d7908dc641f3/layouts/partials/themes/ai-pixel-world/desk.html#L32-L40)，才看清普通检索和固定题的区别。每份材料都能进入网页，能否参与对照还要看它有没有匹配的预计算记录。

模板取标题、一个空格和摘要，算出文本摘要值，再按路径末段去找原记录。新文章没有记录，改过摘要的老文章也可能匹配不上。为了让三列比较同一批候选，固定题的关键词列同样会排除这些材料。

我查的那篇属于前一种情况。排在最后一名和从来没进过考场，调参的方向完全不同。

## 保持十个问题原样，重新算一遍

我用本地的 BGE-M3 ONNX 导出跑[仓库生成器](https://github.com/1byteone/1byteone.github.io/blob/15dec44670ff4bd80c4fab4118f0d7908dc641f3/scripts/build-pixel-similarity.py)。模型、分词器和原来记录的校验值一致。输入只取标题和摘要，最长 256 个 Token。向量归一化后点积，结果保留五位小数。

重跑后我先对照旧记录。四十份中文文档乘十道题，原来的 400 个分数全部相同。再把新文档放进排序，语义列有三道题换了第一名。

| 题目 | 原第一名 | 新第一名 |
|---|---:|---:|
| 02 库存乱序 | 0.65236 | 0.69387 |
| 03 续写任务 | 0.56043 | 0.61678 |
| 05 断开连接 | 0.60628 | 0.64945 |

第五题里，原先那篇 FastAPI 流式接口还拿着 0.60628，只是退到了第二名。新排第一的[连接清理笔记](https://1byteone.github.io/blog/agent-sse/)写的是旧连接退出时误删新连接。这个例子正好解释了我想查的清理时序。

第三题让我犹豫。新第一名讲[产物交接](https://1byteone.github.io/blog/agent-a2a-artifacts/)，能解释少收了一段大纲怎么办。编辑问“刷新后怎么恢复”，可能只想知道从哪里重新打开任务。相似度更高，还得有人点开核对。

## 发布前我会加两行检查

```python
assert before["hashes"].items() <= after["hashes"].items()
for old, new in zip(before["examples"], after["examples"], strict=True):
    assert old["scores"].items() <= new["scores"].items()
```

这两行适合这次只加候选的对照实验。以后真改了标题、摘要或模型，旧分数就不该强求相等。日常发布更值得检查的是候选清单和每道题的计分清单能否对上，再留几道题让人复核来源。

还有一件小事。这篇文章本身也会进入候选集。要是用今天打开的页面反推当时的前三名，连这次复盘都可能改变实验结果。所以我保留了补进第五辑之前的两份分数快照。

*按 12 月 18 日的整理主题归档，2026 年 12 月 19 日补记并实测。表中比较同一站点快照下的 40 份与 82 份候选，仅统计语义列。后续发布还会扩充在线语料。*
