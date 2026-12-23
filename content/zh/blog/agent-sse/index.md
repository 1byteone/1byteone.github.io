---
title: "新 SSE 连上了，旧连接却把它删了"
summary: "用三次 Map 操作重现一个容易漏看的清理顺序，再拆开连接恢复、状态恢复和事件回放。"
tags: ["Agent 工程笔记", "Java", "SSE", "断线恢复"]
date: "2026-09-12"
authors: ["me"]
listing_image: "images/studio-d8c2d92d8743854bdaaefde2096a7e34.webp"
cover_alt: "旧红线已经拔下，收线钩却伸向了仍在亮灯的新连接"
agent_chapter: architecture
agent_order: 60
agent_lab: trace
agent_project: ai-passage-creator
---

我把写作进度推送的代码缩到只剩三次操作。先不用浏览器，连网络也不需要。

```java
import java.util.concurrent.ConcurrentHashMap;

var slots = new ConcurrentHashMap<String, Object>();
var a = new Object();
var b = new Object();
slots.put("task", a);
slots.put("task", b);
slots.remove("task");  // A 到这时才结束
```

这时再取 `slots.get("task")`，拿到的是空值。B 刚刚注册成功，却被 A 的收尾动作一起带走了。

## 回调里少了一个名字

灵犀的[公开教学示例](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/manager/SseEmitterManager.java#L26-L103)按任务号保存 `SseEmitter`。新连接会替换同一任务的旧值。超时、完成、错误回调都会按任务号移除映射。发送失败和主动结束也有清理路径。

我想验证的是一个具体顺序，A 建立，B 接管，A 的回调迟到。JDK 21 下用两个不同对象代替连接，保持顺序不动，只换最后那行。

| 清理写法 | B 仍在表里吗 |
|---|---|
| `remove(key)` | 否 |
| `remove(key, a)` | 是 |

线程安全的 Map 也忠实执行了第一种写法。它不知道是谁在请求退出。对于每个任务只保留一条当前连接的设计，我会让所有清理分支带上自己持有的 emitter，一并核对。上面的程序验证了容器行为，没复现完整 Spring 请求生命周期。

## 新窗口该不该挤掉旧窗口

如果编辑希望电脑和手机都能看进度，只改删除方式还不够。第二次 `put` 仍然会覆盖第一条记录。需求如果允许多端同时订阅，我会按任务号分组，组内用连接号区分，每个连接自己清理。慢连接还需要有界缓冲，避免它拖住整组。

单端也有另一个坑。[前端订阅函数](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/frontend/src/utils/sse.ts)在连接出错时会关掉事件源。看到服务端写了重连间隔，很容易以为后续恢复已经处理完了。沿着前端的 `onError` 往外找，确认究竟由谁重新订阅，才好判断少了哪一步。

## 恢复页面时，我会先保住用户的选择

[控制器](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/controller/ArticleController.java#L95-L123)同时提供了进度订阅和详情查询。如果只要求最新状态，我会先订阅并暂存到达的通知，再拉详情快照，合并时只接受更高版本。这个方案需要后端为两条路径补上一致的版本字段。

本机程序从第 6 版开始，依次收到第 8 版运行中、第 7 版待选择和重复的第 8 版，最后仍停在运行中。快照足够完整时，直接跳过第 7 版是合理的。换成逐段追加的正文，少一段就少一段字，同样的处理会悄悄丢内容。

我会在接口旁边写清楚这一点。能重新连上，能看到当前阶段，能找回每一段正文，是三项分别需要验收的能力。

*12 月 18 日复跑。示例只用 Java 对象复现连接替换的顺序，没有测量真实浏览器重连时间。*
