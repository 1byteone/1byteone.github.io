---
title: "第 111 个标题任务，跑回了提交它的线程"
summary: "照着灵犀写作的配置占满线程池。我给最后一份任务换了个动作，专门记下执行它的线程。"
tags: ["Agent 工程笔记", "Java", "线程池", "Spring Boot"]
date: "2026-06-11"
authors: ["me"]
listing_image: "images/studio-e5cec9f01d0404dc2ec05f362691ca49.webp"
cover_alt: "工坊里的印刷工都在忙，柜台前的红衣接待员也动手压印稿纸"
agent_chapter: operations
agent_order: 50
agent_lab: monitor
agent_project: ai-passage-creator
---

假如我负责给灵犀写作的创建接口做压测，有一件事得提前说清楚。我们测的是拿到任务号有多快，还是拿到三条标题有多快？

我本来会把这两件事画在两条线上。读完线程池配置，又把两条线连了起来。

## 从控制器追到一行拒绝策略

[创建接口](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/controller/ArticleController.java#L74-L91)先调用带额度检查的建稿方法，随后调用 `executePhase1`，再往下才轮到返回任务号。[第一阶段](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/service/ArticleAsyncService.java#L57-L83)标了 `@Async("articleExecutor")`。

我抄下了[这个执行器](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/config/AsyncConfig.java#L23-L51)的四个参数。核心线程 5，最大线程 10，队列 100，满了用 `CallerRunsPolicy`。刚开始算的时候，我把第 6 份到第 10 份也分给了新线程。

翻了一遍 [JDK 线程池的排队规则](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html)，才把草稿纸上的那五个位置擦掉。达到核心数量后先尝试入队，队列放不进去时，才会考虑继续建线程。

## 先让前面的人都别下班

我用同样的参数新建了一个 `ThreadPoolTaskExecutor`。前 110 个任务一旦开工，就在同一个门闩前等。再拿一个计数器，确认确实有十个工作线程进来了。这样不会碰巧有个短任务提前结束，把想看的位置腾出来。

| 已提交 | 池中线程 | 排队 |
|---:|---:|---:|
| 105 | 5 | 100 |
| 110 | 10 | 100 |

第 111 份我换了一个动作。它只干一件事，把当前线程记下来。要是它也跟着等门闩，而开闩的代码又在提交语句后面，测试就得靠超时解围了。

```java
var runner = new AtomicReference<Thread>();
exec.execute(() -> runner.set(Thread.currentThread()));
assertSame(Thread.currentThread(), runner.get());
assertEquals(0, done.get());
```

两个断言都过了。提交者自己把第 111 份做完了，前面一百多份竟然还没有一份完成。到这里我才意识到，除了接口可能变慢，连我想当然的先来先做也保不住。

## 要不要换成直接拒绝

我把策略替换成 `AbortPolicy` 再跑一次，Spring 抛出 `TaskRejectedException`，探针没有执行。两组最后都释放门闩，逐一数满 110 份。

直接拒绝听起来很干脆，放回这段业务里却有个麻烦。[额度和建稿](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/service/impl/ArticleServiceImpl.java#L80-L89)在前面已经处理过。编辑看到报错又点一次，第一份稿怎么办？

我会先让接口能用原任务号说清楚它在等待派发，后台能补派，超过约定时间也能查到退回额度的结果。监控上把排队数、提交线程代跑次数和返回任务号的耗时摆在一起。只看队列长度，满格以后多出来的那份工作很容易看漏。

*2026 年 12 月 19 日补记复测。JDK 21、Spring 线程池和 JUnit 5。提交者是测试线程，未启动 Web 容器，未向业务系统发压测流量。*
