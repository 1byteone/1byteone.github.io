---
title: "同样六张配图，为什么一篇稿要等两倍时间？"
summary: "把灵犀写作的配图按来源重新排队。先算单篇的完成时间，再让三篇同时开工，看看哪条队伍先堵住。"
tags: ["Agent 工程笔记", "容量规划", "并行编排", "Python"]
date: "2026-07-29"
authors: ["me"]
listing_image: "images/studio-4aa70d2c9e2dd3d801d5f1f1321eb42a.webp"
cover_alt: "三条传送带合到装订台前，四幅风景挤在同一条带上，书还摊着"
agent_chapter: operations
agent_order: 70
agent_lab: image-capacity
agent_project: ai-passage-creator
---

我把六张配图画成一排，每张先估两秒。拿到三个并行位置，心算四秒能交稿。

再看一次代码，才发现自己给每幅图都画了一条单独的出发线。

## 六张图先分组

灵犀写作允许编辑在[创建请求](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/model/dto/article/ArticleCreateRequest.java#L20-L32)里指定可以使用的配图方式。真正分派到哪一路，还要看每一条配图需求的来源。

[ParallelImageGenerator](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/agent/parallel/ParallelImageGenerator.java#L67-L89)按 `imageSource` 归组。[组与组之间并行](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/agent/parallel/ParallelImageGenerator.java#L98-L157)，同组里用循环一张一张做，等各组结束后再把结果按正文位置排回来。

这就解释了封面上那台装订机为什么还在等。旁边两条传送带都能送图，可上面四张照片偏偏得走同一条。

我用 A、B、C 代替三种来源。假设每张恰好两秒，各组随时能开工，合并不花时间。先只看一篇稿。

```python
def finish(counts):
    return 2 * max(counts)
```

两张、两张、两张，四秒。四张、一张、一张，八秒。总共还是十二秒的制图工作量，后一个分法里有两条线从第二秒开始就空着了。

## 三篇稿一起进来

这时我差点写下“同一来源只有一个并发”。回头看，分组用的 Map 是一次调用里建的。另一篇稿也会建自己的 Map。就凭这段循环，推不出整个服务的并发上限。

我另写了一个小调度器，每两秒走一格。三篇稿都按 4、1、1 分图，都在零时刻进入。给 A 的公共队伍加一个名额限制，没做完的稿子回到队尾，下一格再领。B 和 C 各有三个位置。

| A 名额 | A 峰值 | 完成时刻（秒） |
|---|---|---|
| 3 | 3 | 8、8、8 |
| 2 | 2 | 10、12、12 |

第二行我拿铅笔又验了一遍。A 要做十二张，两个位置每格做两张，至少走六格。前五格依次轮到甲乙、丙甲、乙丙、甲乙、丙甲。甲在第十秒收齐第四张，另外两篇得再等一格。

## 先拿哪张图换时间

如果目标是八秒内让编辑开始校稿，我现在会先问，编辑看到正文、图位和一张主图，能不能开工？要是可以，剩下几张图的等待时间就不该全压在首次预览上。正式导出再逐个检查哪些位置仍然缺图。

这里还有一个容易误判的地方。原实现会记录单张生成失败，继续处理其他图。所以“所有组都结束”和“六张图全收齐”要分别验。否则最慢的那张直接失败了，耗时曲线反倒好看起来。

*2026 年 12 月 19 日补记复测。按源码结构做 Python 离散调度实验。两秒是假设值，公共名额是实验新增的约束，未测供应商吞吐。*
