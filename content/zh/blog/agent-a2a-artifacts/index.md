---
title: "大纲传完了，写作 Agent 还没交稿"
summary: "用 A2A 1.0 的产物更新事件拆解一次交稿。断线少收一段、重连多收一段，编辑器分别应该显示什么？"
tags: ["Agent 架构笔记", "A2A", "流式交付", "灵犀写作"]
date: "2026-09-09"
authors: ["me"]
listing_image: "images/studio-f480f0589fe80bba22c6863a80061dee.webp"
cover_alt: "大纲已经成束送达，摊开的正文还缺一块拼图"
agent_chapter: agents
agent_order: 30
agent_lab: agents
agent_project: ai-passage-creator
---

我给大纲起了个特别短的名字，叫“起因、复盘”。模拟断线重连时，编辑器里多了一个词。

> 起因、复盘、复盘

把相邻的重复词删掉，看起来就好了。可作者要是写了一段排比呢？客户端靠读文章来猜网络传了几次，总觉得哪里不对。

## 最后一块，谁的最后一块

在灵犀写作的[公开教学示例](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/service/impl/ArticleServiceImpl.java#L231-L273)里，确认标题之后进入大纲生成，大纲又有自己的编辑阶段。我想试的是一个延伸设计。假如把写稿委托给另一个 Agent，由对方交回大纲和正文，前端在哪一刻能把“写作中”改成“可交稿”？

我按 [A2A 1.0 规范](https://a2a-protocol.org/v1.0.0/specification/)里的 `TaskArtifactUpdateEvent` 写了个小接收器。`append` 说明这段内容要追加到同一份产物上，`lastChunk` 指向这份产物的尾块。任务还有自己的状态。三件事凑在一条时间线上，就容易看混。

| 到达顺序 | 内容 | 接收器动作 |
|---|---|---|
| T7 大纲 | 起因 | 新建预览 |
| T7 大纲尾 | 、复盘 | 拼好大纲 |
| T8 大纲尾 | 别的稿件 | 另开预览 |
| T7 正文尾 | 正文 | 核对状态 |

两个任务都把大纲叫作 `outline`。我用任务号和产物号一起定位缓存。这个实验只有一个上游服务，接多家服务还要加上来源。

## 断线以后别猜原文

单独送第二条，接收器找不到开头，返回“拉取快照”。把第二条送两遍，就得到了文章开头那句怪话。两种情况都能靠重新读取任务当前保存的完整产物来校正，前提是对方确实保留了它。

规范提醒客户端，掉线期间可能漏收状态更新。我会在重连后先通过 `Get Task` 核对当前状态。快照还不完整，编辑器就保留“同步中”。如果要继续拼接增量，还需要双方约定版本或序号，否则快照和新到的尾块也会重叠。

## 编辑器还欠作者一个判断

我给这次委托约定了两件必交物，写了四个断言。两份都在但任务仍在工作，继续等。任务失败，留草稿。任务完成却只有大纲，提示缺正文。任务完成且两份都有内容，才进入交稿检查。

```python
def accept(status, artifacts):
    return status == "TASK_STATE_COMPLETED" and all(
        artifacts.get(k, "").strip() for k in ("outline", "body")
    )
```

这只够点亮“送审”。如果作者断线期间改过标题，还要核对委托时的稿件版本。写到这里我才意识到，最该单独保留的是作者正在编辑的那一份，自动重同步决不能把它冲掉。

*12 月 18 日补测。固定参考 [2026 年 3 月发布的 A2A v1.0.0](https://github.com/a2aproject/A2A/releases/tag/v1.0.0)，本机只模拟了相关字段和事件顺序，公开示例没有接入这套协议。*
