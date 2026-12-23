---
title: "采样里一个错都没有，四次生成却失败了一次"
summary: "把唯一的失败从第三次挪到第一次。OpenTelemetry 导出的错误比例从零跳到百分之百，旁边的计数器一直没变。"
tags: ["Agent 工程笔记", "OpenTelemetry", "可观测性", "Python"]
date: "2026-04-23"
authors: ["me"]
listing_image: "images/studio-610506e4d5364823462d752c31e07b51.webp"
cover_alt: "橙色抄网捞起几条银鱼，大群鱼从网外游过"
agent_chapter: operations
agent_order: 40
agent_lab: trace
agent_project: ai-passage-creator
---

有一张我不太敢放在值班页上的图，分子是标记为错误的调用链数量，分母是搜到的全部调用链数量。图的名字却叫“写作失败率”。

这里至少有两处歧义。一条链路能不能代表一次写作？没被采到的调用，算到哪里去了？

## 四次里只留下第一条

[灵犀写作控制器](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/controller/ArticleController.java#L159-L218)里，标题确认后要生成大纲，大纲确认后才发起正文生成。为了先把采样这件事看清楚，我只取“生成正文”这一段。每次尝试单独开一条根 Span，省掉父子关系，四次里固定失败一次。

我给 OpenTelemetry Python SDK 写了一个刻意偏心的采样器。创建 Span 时就传入序号，只留第一条。这样每次复跑都知道哪条会入选。

```python
decision = (Decision.RECORD_AND_SAMPLE
            if attributes["slot"] == 1 else Decision.DROP)
return SamplingResult(decision)
```

接着让失败依次出现在第三次和第一次。错误状态在执行中才设置。计数器放在同一段逻辑里，成功失败都调用一次，不检查 Span 有没有在记录。

```python
with tracer.start_as_current_span("write", attributes={"slot": slot}) as span:
    error = slot == failed
    if error:
        span.set_status(Status(StatusCode.ERROR))
    counter.add(1, {"outcome": "fail" if error else "ok"})
```

## 同样四次调用，能画出两张极端的图

我直接读取内存导出器和指标读取器的结果。两个分数都按错误数除以各自看到的总数填。

| 失败位置 | 导出链路 | 尝试计数 |
|---|---:|---:|
| 第三次 | 0 / 1 | 1 / 4 |
| 第一次 | 1 / 1 | 1 / 4 |

第一组里查不到那条错误记录，第二组里能搜到的恰巧全是错误。两个画面都符合采样规则。把保留下来的记录乘四也没用，第一组的零乘四仍然是零。

读 [OpenTelemetry 的采样说明](https://opentelemetry.io/docs/concepts/sampling/)时，我更关心决策发生在哪一刻。头部采样做决定时，还不知道正文最终能不能写完。尾部采样可以等到更多信息到达后再保留异常链路，但优先留下错误后，直接拿样本算比例又会偏向错误。

## 值班时我想先点哪一项

我会先看按阶段和结果统计的尝试数，确认错误集中在哪个环节，再去链路里找一次具体失败。像任务号这样的值留给日志和链路，计数器上只挂有限的结果类别。

这里还有个很容易写错的判断。为了节省开销把计数器也塞进 `if span.is_recording()` 里面，两套数据就一起漏了。它们看起来更一致，反而失去了互相核对的价值。

最后才回到图名。假设四次里有一次是重试，四次尝试不一定对应四份稿子。编辑真正关心的“有多少份没交付”，我会按任务终态另算一遍。

*2026 年 12 月 19 日补记复测。OpenTelemetry SDK 1.41.0，使用内存导出器和固定采样器。没有连接采集集群，未模拟指标上报丢失。*
