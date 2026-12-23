---
title: "Spring AI 还记得「七号」，可它忘了我问的是哪块田"
summary: "把连续两组问答送进四条消息的窗口。先看哪句被挤掉，再决定地块编号该存在哪里。"
tags: ["Agent 工程笔记", "Spring AI", "对话记忆", "CropWise"]
date: "2026-04-12"
authors: ["me"]
listing_image: "images/studio-966dfeb35bfbc733e8f888752d849eed.webp"
cover_alt: "四格记忆窗里还留着数字 7 和日历，带问号的稻田照片已从窗口滑落"
agent_chapter: basics
agent_order: 70
agent_lab: inference
agent_project: agricultural-qa-agent
---

七号。哪一天？周三。

乍一看，挺像在约时间。要是把上一句“几号田？”放回来，七号才有了单位。

我在给 [CropWise 的田间记录](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/frontend/app/crop-diagnosis/page.tsx)想一个 Java 版对话入口。页面能提醒人记录取样位置，聊天时却很自然会把位置省掉。既然前面说过，助手应该知道“那块田”指哪块吧？

我决定先看看下一轮究竟能读到什么。

## 给四个位置塞五条消息

在 JUnit 里建一个 `MessageWindowChatMemory`，把窗口压到四条。每次往同一个会话加一条，先加系统说明，再放两组问答。

```java
var memory = MessageWindowChatMemory
    .builder().maxMessages(4).build();
memory.add("dialog",
    new SystemMessage("保留地块编号"));
```

| 输入顺序 | 加完以后 |
|---|---|
| 系统说保留地块编号 | 在 |
| 用户问几号田 | 移出 |
| 助手答七号 | 在 |
| 用户问哪一天 | 在 |
| 助手答周三 | 在 |

我原先在纸上划掉的是第一行。打开 [Spring AI 1.1.0 的窗口实现](https://github.com/spring-projects/spring-ai/blob/v1.1.0/spring-ai-model/src/main/java/org/springframework/ai/chat/memory/MessageWindowChatMemory.java)再对一遍，超出上限时，裁剪循环会保留系统消息，跳过需要移除的普通消息。它按消息走，问答可以从中间断开。

再追加一条内容不同的系统说明“保留日期”，老说明消失了。留下的顺序是“七号。”“哪一天？”“周三。”“保留日期”。往系统消息里一条条追加业务字段，也会丢东西。

## 一条消息到底有多长

第二个测试把窗口改成两条。第一条是重复一万两千次的“甲”，第二条只回一个“好”。两条都留着，Java 的 `String.length()` 加起来是 12001。

这个数字不能拿去算模型账单。它只回答一个问题，限制消息条数能不能顺便限制文本量？至少在这里，两条消息已经比我手上不少完整会话长。

## 我想让用户在输入框上方看见地块

如果把这一版做进产品，我会在输入框上方显示“当前地块 · 七号田”，旁边放一个切换入口。服务端保存确认过的地块标识和本次采样日期，聊天窗口负责接住“后来呢”“还有吗”这类承接语。

还有一种容易写错的情况。用户说“隔壁八号田也有”，这句话里出现了新编号，却未必想切换当前地块。把八号记成对照对象，等用户明确切换再动查询条件，我觉得比自动覆盖更符合记录习惯。

**12 月 18 日补记**　以上用 Spring AI 1.1.0 独立复测，没改动 CropWise 的 Python 服务。查阅[新版迁移说明](https://docs.spring.io/spring-ai/reference/2.1/api/chat-memory.html)时看到，Spring AI 从 2.1.0 起已将这套 ChatMemory API 标为弃用，推荐 Session Memory。升级时我会带走这组问答，重新核对保留顺序。
