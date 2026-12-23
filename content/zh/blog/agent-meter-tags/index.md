---
title: "我把任务号放进监控标签，跑出了六千个计数器"
summary: "想从告警直接找到那一篇稿件。我拿两批任务在 Micrometer 里试了三种记法，最后给排障多留了一张小纸条。"
tags: ["Agent 工程笔记", "Micrometer", "可观测性", "指标基数"]
date: "2026-03-16"
authors: ["me"]
listing_image: "images/studio-8cdd3600763eaf95d61bf7ce20c47735.webp"
cover_alt: "海岸信号站的三只黄铜仪表后方，垂着密密麻麻的纸签"
agent_chapter: operations
agent_order: 30
agent_lab: monitor
agent_project: ai-passage-creator
---

假如编辑发来一句“刚才那篇卡住了”，我希望从监控图上点一下，就能看到是哪篇。

顺着这个想法，我在纸上给一个阶段结束计数器写了三个标签。阶段，执行结果，任务号。前两个用来画图，最后一个留着查单。写到这儿，值班页看起来已经很好用了。

## 先把图上的线数一遍

灵犀写作的[标题生成入口](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/service/ArticleAsyncService.java#L57-L66)会把任务号写进日志。到[生成正文和配图](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/service/ArticleAsyncService.java#L226-L250)时，还是这个号。我把它搬到 Micrometer 里做了个小实验，计数器是我另外加的。

每批造一千个新任务号。每个号各发三条观测记录，分别代表标题、大纲和正文。每个阶段都安排十条失败，其余成功。为了比较标签，三个阶段独立造数，前一步失败也照发后一步的记录。

给三个空的 `SimpleMeterRegistry` 喂完全相同的数据。第一本保留三个标签，第二本去掉任务号，第三本把任务号拼进指标名里。第一批结束后不清空，再换一批新号。

| 记法 | 第一批后 | 第二批后 |
|---|---:|---:|
| 带任务号 | 3000 | 6000 |
| 只留阶段、结果 | 6 | 6 |
| 任务号进名字 | 3000 | 6000 |

表里数的是进程里注册的计数器个数。第一行我起先算成了一万二。一个任务在某个阶段只报一次结果，成功和失败两个格子只会填一个。再来一次重试，结果变了，才可能占到另一个格子。

## 少掉的失败去哪了

我给第二本加了两个断言。把六个计数器全加起来，六千。只挑结果为失败的三个，六十。第一本按相同条件汇总，两个数字都对得上。

```java
registry.get("draft.phase.finished")
        .tag("result", "fail")
        .counters().stream()
        .mapToDouble(Counter::count).sum();
```

[Micrometer 对仪表身份的说明](https://docs.micrometer.io/micrometer/reference/concepts/meters.html)也解释了最后一行。名字和标签一起决定它是谁。把一个不断变化的值从右手倒到左手，照样会注册出一大堆仪表。

## 留一张能查单的纸条

翻完 [Prometheus 的标签建议](https://prometheus.io/docs/practices/naming/)，我又看了一眼最初那句“刚才那篇”。只给编辑看六个计数器，确实回答不了它。

我会在任务详情页保留一个能复制的任务号。告警跳转到日志查询时带上服务、时间段和出错阶段，手里有号就再缩小一次范围。日志里也用不着把整篇选题抄进来。要排查标题生成超时，先知道请求发给了谁、等了多久，往往比知道编辑在写什么更有用。

下次评审监控需求，我准备把“最近十分钟哪个阶段失败最多”和“帮我找这篇稿”写成两条验收用例。这次差点为了少跳一个页面，让每篇稿子都在注册表里占三个位置。

*2026 年 12 月 19 日补记复测。JDK 21，Micrometer 内存注册表。没有接入生产监控，表中数字不能直接换算成后端时序数量或内存开销。*
