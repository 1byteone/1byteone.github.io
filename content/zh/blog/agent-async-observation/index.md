---
title: "标题生成进了线程池，调用链在这里断了一截"
summary: "同一个工作线程先跑 A 再跑 B，中间故意抛一次异常。用 Micrometer 检查任务执行时能看到谁，以及任务结束后还剩谁。"
tags: ["Agent 工程笔记", "Micrometer", "Spring", "可观测性"]
date: "2026-10-21"
authors: ["me"]
listing_image: "images/studio-d2be650e5d004748e459ff2ffdb7c5bf.webp"
cover_alt: "线轴与织梭交接处，红色追踪线断开，下面的白线仍然连通"
agent_chapter: operations
agent_order: 20
agent_lab: trace
agent_project: ai-passage-creator
---

排查写稿慢，我习惯先找任务号。搜得到一串日志，能看见创建时间，也能看见标题生成时间。麻烦的是中间那段。接口明明已经返回了，这次模型调用要算在哪个请求下面？

灵犀写作[教学示例的创建入口](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/controller/ArticleController.java#L72-L90)很适合拆开看。先扣配额、创建任务，接着把任务号、主题和风格交给异步服务，最后把任务号还给浏览器。业务参数都过去了。调用线程里正在记录的那次观察，也能跟过去吗？

## 只用一条工作线程

我建了一个独立的 Micrometer `ObservationRegistry`，注册一个最小的处理器，先把工作线程预热好。主线程打开名为 A 的观察作用域，直接往线程池提交一次查询。工作线程读到的当前观察是空。

下一次，把查询包在 Spring 的 `ContextPropagatingTaskDecorator` 里。我特意把装饰和提交拆成两步。装饰时 A 还在当前作用域，提交前已经退出作用域，等任务执行完才停止 A。

```java
Runnable captured;
try (var scope = parent.openScope()) {
    captured = decorator.decorate(job);
}
worker.submit(captured).get();
```

测试里的装饰器使用独立的 `ContextRegistry`，注册了指向同一观察注册表的 `ObservationThreadLocalAccessor`。这一步不能省略检查。要是读写各用一份注册表，代码看起来每行都对，工作线程依然可能读不到值。

## 最想看的其实是两个空格

让 A 在读到当前观察之后抛出异常。主线程接住异常，立刻提交一个不带装饰的探针。再用相同线程跑一次正常任务 B，最后再探一次。

| 时点 | 当前观察 |
|---|---|
| A 执行中 | A |
| A 抛错后 | 空 |
| B 执行中 | B |
| B 正常结束后 | 空 |

如果只测 A 和 B 两行，即使 B 覆盖了 A 的残留值，断言也有机会通过。中间那个空值才说明异常路径上恢复了工作线程原来的状态。

[Spring 对任务装饰器的说明](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html)还提醒了小任务的额外开销。写作服务里，我会在一次标题生成、一次配图这样的任务边界采集上下文。逐字推送 SSE 时没必要给每个字都包一次。

## 接口已经返回，父观察也结束了呢

上面的测试故意让父观察活到工作结束。实际请求可能早就结束，也可能隔几分钟才有人点“继续”。这时需要按阶段单独记录排队、执行和结果，靠稿件号和执行轮次把它们串起来。任务号可以放进追踪记录，日常看板按阶段和结果做聚合，别给每一篇稿件都生一条指标曲线。

这也是我愿意同时保留任务号和链路信息的原因。编辑拿着稿件号来问，最想知道的是还要等多久。查到具体卡住的阶段，才轮到我打开那一次调用去读细节。

*12 月 18 日补测。实验只检查 JVM 内观察上下文的捕获和恢复，没有连接追踪平台。配置可对照 [Micrometer 的跨线程示例](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html)。*
