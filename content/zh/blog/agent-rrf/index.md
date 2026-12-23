---
title: "一次失败的断言，帮我读懂了 RRF 的重复计分"
summary: "我以为两路都找到了 B，它总该排在第一。只往第一路多塞了一次 A，测试就红了。"
tags: ["Agent 工程笔记", "RAG", "检索排序", "Python"]
date: "2026-04-17"
authors: ["me"]
listing_image: "images/studio-a016aa1b3d7ab8432c19333b1c961b6f.webp"
cover_alt: "放大镜下第一列卡片依次为 A、A、B，右侧另一路也找到了 B"
agent_chapter: rag
agent_order: 30
agent_lab: rag
agent_project: agricultural-qa-agent
---

这次最有用的输出只有一行。

```text
AssertionError
```

我给两路召回造了一个很小的数据集。第一路依次返回 A 和 B，第二路只返回 B。随后，往第一路开头逐次多放一个 A。我的预期写成了 `["B", "B", "A"]`，也就是重复一次还不至于翻盘，重复两次才有可能。

跑出来的第一名依次是 **B、A、A**。我把每个名次的贡献展开重新算了一遍，才看清自己漏掉了哪一项。

## 少算了往后挪的那个位置

这里用的是 CropWise 的 [RRF 融合函数](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/rrf_fusion.py)，两路等权，常数取默认值 60。排在第 1 位得到 `0.5 / 61`，第 2 位得到 `0.5 / 62`，再把同一段的贡献加起来。下面是函数实际返回的八位小数。

| 两路输入 | A | B |
|---|---:|---:|
| AB 和 B | 0.00819672 | 0.01626124 |
| AAB 和 B | 0.01626124 | 0.01613323 |
| AAAB 和 B | 0.02419775 | 0.01600922 |

第二行最有意思。A 在第一路拿了第 1 和第 2 位，B 在两路分别拿到第 3 和第 1 位。先把两边都有的第 1 位抵掉，剩下的比较就是 `1/62` 和 `1/63`。

**重复项给 A 加了一次分，还把 B 往后挤了一格。** 我之前只想到了前半句。输出列表里 A 确实只出现一次，很容易让人误以为它也只计过一次分。

想复现这次换位，在仓库的 `backend` 目录里跑下面几行就够了。

```python
from retrieval.rrf_fusion import rrf_fusion

for left in ["AB", "AAB", "AAAB"]:
    rows = [[{"content": c} for c in path] for path in (left, "B")]
    print([(d["content"], d["rrf_score"]) for d in rrf_fusion(rows)])
```

## 这个现象有多大影响

假设最后只准送一个段落给模型，第二行已经换了证据。假如两个都能放下，而且后面还有重排，最终回答也许根本没变。只看这张表，我没法说线上质量下降了多少，甚至还不知道真实召回列表里有没有这么多重复项。

我想先给每一路加一项统计，分别记下截断前的候选数和独立段落数。两者长期相等，这个优化就可以往后放。经常一页里出现好几次同一段，再去看是分块重叠、索引重复，还是多个子查询共用了一张列表。

## 我会把去重放在调用前

如果约定同一路里的同一段最多投一票，可以保留首次出现的次序，再把列表交还给原来的函数。下面只处理已经有可靠标识的候选。

```python
def distinct(rows):
    seen = set()
    for row in rows:
        key = row["metadata"]["content_hash"]
        if key in seen:
            continue
        seen.add(key)
        yield row
```

每一路单独调用一次，这样 B 在另一条路的贡献仍然有效。也别急着把上面的函数复制到所有地方。来自两份不同版本手册的同一句话，应当合并展示，还是保留两个引用？要回答它，得先知道这个哈希到底标识了什么。

*12 月 18 日复跑。这里重现的是候选列表的计分差异。若要继续评估回答质量，还得把两组证据分别送入相同的生成流程。*
