---
title: "两份手册都有「仅供示例」，引用应该指向哪一份？"
summary: "把两个只有三行的文档送进父子分块器。六个片段、五个哈希和一次冷启动，分别暴露出不同的问题。"
tags: ["Agent 工程笔记", "RAG", "引用溯源", "LangChain"]
date: "2026-04-28"
authors: ["me"]
listing_image: "images/studio-3a423d2b5ee618a4e5a902e60454d07e.webp"
cover_alt: "水稻和玉米两册手册各自拴着一张图案相同的叶片书签"
agent_chapter: rag
agent_order: 40
agent_lab: rag
agent_project: agricultural-qa-agent
---

我造了两本短得不能再短的手册。甲本写着“华东版、仅供示例、附表甲”，乙本写着“华南版、仅供示例、附表乙”。每句话各占一行。它们没有任何专业知识，正好用来检查引用。

同一句“仅供示例”出现在两个地方。读者点开脚注时，到底看到哪个附表？

## 为什么切出六段，只数到五段

我用 [ParentChildIndexer](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/parent_child.py) 切了这两份文档。为了稳定切在换行处，把父块长度设为 80 个字符，子块设为 5，重叠设为 0。这是实验参数，实际长文不适合照抄。

```python
from retrieval.parent_child import ParentChildIndexer, Document

docs = [
    Document(page_content="华东版\n仅供示例\n附表甲"),
    Document(page_content="华南版\n仅供示例\n附表乙"),
]
idx = ParentChildIndexer(
    parent_chunk_size=80, parent_chunk_overlap=0,
    child_chunk_size=5, child_chunk_overlap=0,
)
pairs = idx.add_documents(docs)
print(sum(len(kids) for kids, _ in pairs), idx.child_count)
# 6 5
```

两个父块各有三段，返回列表里确实有六个对象。`child_count` 数的是以子块内容哈希为键的映射项。中间那句话的两个哈希都是 `20c2395c1140f899`，所以映射只有五项。

这里很容易把问题诊断得太重。直接拿两个子块各自的元数据去找，父块仍然能分别恢复。因为元数据还带着不同的 `parent_id`，六个对象没有凭空少一个。

## 来源在哪一步变少了

我把两个相同的句子各放进一路候选，再交给 [融合函数](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/rrf_fusion.py)。这次只返回一条，来源是先放进去的华东版。两条原始相关度都缺省，后来的记录没有替换第一条。

| 操作 | 实际能看到什么 |
|---|---|
| 分别读两份元数据 | 两个父块 |
| 对两路同文候选做融合 | 一个代表条目 |
| 用空索引读旧父块 | 取不到正文 |

最后一行跟去重无关。父块正文放在实例内存中。我在同一个 Python 进程里另建一个空对象，把旧元数据传过去，得到 `None`。这只模拟了映射不在的情况，不能据此推断整个服务重启后一定丢引用，启动流程可能会重建索引。

## 我想给脚注保留两个地址

检索排序里，重复的正文可以只占一个位置。展示给读者时，我想额外留一组来源，包含文档版本、章节和原文位置。先按地区及版本筛掉不适用的来源，展示代表段落时再从剩下的地址中选择。假如只剩一句共用的免责声明，干脆别拿它支撑结论。

还有个我会专门留给发布前的检查。建好索引之后，换一个进程，随机打开几个旧脚注，核对跳转落点和原文。搜索框能返回十条结果，很容易让我觉得迁移完成了。**读者点开的那一页，才是我真正要交付的引用。**

*12 月 18 日补测时，我把子块按原顺序给去重函数，后面的块即便分数更高也没被选中。调用前还要明确由哪一步完成排序。*
