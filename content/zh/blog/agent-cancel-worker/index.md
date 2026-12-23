---
title: "我点了停止，后台为什么又写了一次？"
summary: "让线程停在落笔前，依次试离开页面、取消 CompletableFuture 和主动检查停止标记。用两个独立的信号核对结果。"
tags: ["Agent 工程笔记", "Java 并发", "SSE", "灵犀写作"]
date: "2026-05-16"
authors: ["me"]
listing_image: "images/studio-a7ca99b7be352313b3b099e239e3410a.webp"
cover_alt: "红色电报线已经断开，月光下的印刷机还在吐出稿纸"
agent_chapter: architecture
agent_order: 70
agent_lab: stream
agent_project: ai-passage-creator
---

有两个按钮，我不想让它们共用一段代码。

一个叫“收起进度”。我想回列表看看上一份稿子，切回来时最好已经写完了。另一个叫“停止生成”。我发现选题填错了，希望现在就停，尤其别再拿旧选题覆盖我刚改好的标题。

读灵犀写作示例的 [closeSSE](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/frontend/src/utils/sse.ts#L53-L57)，它做的事很明确，关闭 `EventSource`。再看[后端控制器](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/controller/ArticleController.java#L72-L109)，创建任务和订阅进度有两个入口。关掉观察窗口之后，谁去通知正在写稿的线程？

## 我给写入前面上了一道闩

为了不靠 `sleep` 猜线程跑到了哪里，我给测试放了三只 `CountDownLatch`。`entered` 告诉主线程工作已经开始，`release` 把工作线程挡在写入前，`finished` 专门记录它何时退出。

实际写入用一个计数器代替。主线程等到 `entered`，做完取消动作，才打开 `release`。下面是工作线程里决定是否落笔的几行，完整测试还处理了中断、等待超时和退出通知。

```java
entered.countDown();
if (!release.await(10, TimeUnit.SECONDS)) {
    throw new TimeoutException();
}
if (!stop.get()) writes.incrementAndGet();
```

三组都走 `CompletableFuture.runAsync`，使用单线程执行器。第一组只模拟观察者离开，什么信号也不发。第二组调用 `future.cancel(true)`。第三组先 `stop.set(true)`，再调用同样的取消方法。表里的“已取消”取自 Future，“中断”记录线程是否捕获中断异常。

| 动作 | 已取消 | 中断 | 写入 |
|---|---|---|---:|
| 不再观察 | 否 | 否 | 1 |
| 仅取消 | 是 | 否 | 1 |
| 先设标记 | 是 | 否 | 0 |

## 第二行其实给了两个正确答案

站在调用者这边，`cancel(true)` 返回了真，接着 `join()` 抛出 `CancellationException`。要是测试写到这里就收工，停止按钮看上去已经做好了。

站在执行器这边，闩锁一放行，写入计数就到了 1。我专门等了 `finished` 才读这个计数。换成等 Future 结束，可能会在工作线程真正落笔之前就拿到一个很好看的零。

翻到 [JDK 21 的 CompletableFuture 文档](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html#cancel%28boolean%29)，这个实现里 `mayInterruptIfRunning` 并不控制处理线程的中断。这个结论也有范围，别把所有实现了 `Future` 的类都算进来。

## 给停止按钮留一个中间状态

实际做写作任务，我会让“收起”只断开订阅。“停止”要带着任务标识通知服务端，校验归属后记录停止请求。界面先显示“正在停止”，等执行端确认或读到终态再换文案。

本地标记只覆盖了这次安排好的时序。检查通过到真正落库之间还能插进一次取消，跨实例也看不到同一个内存变量。写数据库时我会把任务状态和稿件版本一起放进更新条件，影响行数为零就重新读状态。已经发出去的模型调用能否中止、会不会计费，还得分别核实。

补记时又对了一遍 [MCP 2026-07-28 的取消规则](https://modelcontextprotocol.io/specification/2026-07-28/basic/utilities/cancellation)。在它的 Streamable HTTP 里，断开对应请求的 SSE 响应流有明确的取消含义，stdio 则走带请求 ID 的通知。写作示例里的进度订阅有自己的业务语义，不能看到 SSE 三个字就照搬。

*2026 年 12 月 19 日补记复测。JDK 21、JUnit 5，真实线程和闩锁。离开页面由不再发信号模拟，没有建立浏览器连接或触发模型计费。*
