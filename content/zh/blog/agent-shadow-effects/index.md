---
title: "新编排器只来旁听，怎么也给编辑发了消息？"
summary: "灵犀写作有两条生成标题的路径。我想让同一份选题走两遍，先请 Mockito 数一数，数据库和浏览器分别会收到几次结果。"
tags: ["Agent 工程笔记", "影子流量", "Spring AI", "Mockito"]
date: "2026-04-20"
authors: ["me"]
listing_image: "images/studio-f01fca3eb69189e5e234ad5b224cb096.webp"
cover_alt: "红色渔船向码头交付一只木箱，水里的倒影也吊着一只透明的箱子"
agent_chapter: delivery
agent_order: 50
agent_lab: mcp
agent_project: ai-passage-creator
---

编辑只交一次选题，我想收两份答卷。

一份走原来的标题生成服务，一份走新编排器。编辑照旧看第一份，第二份留给我下班前慢慢比。这个需求我在草稿里只写了五个字，“忽略新响应”。

## 浏览器还有一条路能收到结果

在灵犀写作里，[配置开关](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/agent/config/AgentConfig.java#L20-L27)原本只选一路。翻到[第一阶段后半段](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/service/ArticleAsyncService.java#L74-L96)，我才发现自己的草稿少画了两根箭头。标题出来以后，服务会保存候选项，还会通过 SSE 告诉编辑可以选了。

即使把第二路的返回值扔掉，这两件事也可能早就发生了。以前看 [Istio 流量镜像示例](https://istio.io/latest/docs/tasks/traffic-management/mirroring/)，我记住了镜像请求的响应会被丢弃。现在想想，那句话说的是代理会怎样处理响应，根本没有替应用决定哪些操作可以执行。

我没把镜像流量打到写作服务上。先在 JUnit 里拆出一个很小的接口，只有 `save` 和 `push`，让 Mockito 记账。

## 让两个引擎各交三张纸

两边都拿到同一份不可变的选题和风格。原版给出 A、B、C，候选版给出 B、C、D。第一次我让它们共用一个交付函数。第二次只换候选版的出口。

```java
run(input, primary, deliver);
run(input, shadow, recorded::add);
```

每次运行前都从空白的调用记录开始。表里只数最终保存和完成通知，中间的流式片段没算进去。

| 出口 | 保存 | 推送 | 留样 |
|---|---:|---:|---:|
| 共用 | 2 | 2 | 0 |
| 分开 | 1 | 1 | 1 |

第二轮我还专门检查了送给编辑的内容。只断言“发了一次”有个漏洞，万一发出去的是 B、C、D，次数也对。测试要认出 A、B、C，还得在留样里找到 D。否则直接关掉候选版，也能交出一份很漂亮的零干扰报告。

## 旁听的座位放在哪儿

这套小接口有个讨巧的地方。引擎只会交回列表，自己碰不到消息通道。原项目却在生成过程中就传进了消息回调。要是直接包一层，把最后的保存关了，中间消息照样可能串到编辑那边。

所以第一版我愿意做得慢一点。拿一小批允许回放的脱敏选题，单独建状态，回调写入实验记录，候选进程也不给线上写入权限。先让自己能回答“它到底动了哪些东西”。等需要比较真实等待时间，再考虑怎样隔开线程池和模型额度。

还有一行账没法省。第二轮两边的引擎各跑了一次。编辑只收到一份结果，换成真的模型，两边都可能计费。

*2026 年 12 月 19 日补记复测。Mockito 模拟两个引擎和交付接口，按源码提取操作顺序。没有部署镜像规则，也没有让真实用户流量进入实验。*
