---
title: "信已经投出去了，回执还没存，重启后怎么办？"
summary: "在接收端提交后让 Python 子进程退出。用同一条 LangGraph 线程恢复两次实验，看看最终留下几封信。"
tags: ["Agent 工程笔记", "LangGraph", "SQLite", "故障恢复"]
date: "2026-06-03"
authors: ["me"]
listing_image: "images/studio-513a8d88d6361ed9a3316c7cb68f13ae.webp"
cover_alt: "风暴中带火漆的信封已穿过投递口，旁边的打孔机停在半截纸带上"
agent_chapter: architecture
agent_order: 30
agent_lab: recovery
agent_project: ai-passage-creator
---

我想给写作助手加一个小功能。编辑离开页面以后，大纲准备好了就提醒他回来确认。

第一反应是把发信做成一个节点。图有检查点，进程挂了可以接着走。可要是信已经发出去了，节点还没来得及返回呢？

## 让两个数据库各记各的

我从灵犀写作的[大纲确认入口](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/controller/ArticleController.java#L185-L218)往前推一步，假设稿件 T7 的第 4 版大纲已经备好，下一步是通知编辑。这个通知是我在本地加的实验。

一个 SQLite 文件给 LangGraph 的 `SqliteSaver`，另一个文件扮演接收端。接收端有两张表，`attempts` 记录每次请求，`mail` 记录实际接受的信。这样重启后还分得清“试了两次”和“收了两封”。

我没在节点里抛一个普通异常。第一次启动的是独立子进程，它把接收端事务提交、连接关闭，随即在返回回执前退出。父进程检查退出码是 23，再启动第二个进程。

```python
# 子进程内，接收端事务已经提交
db.close()
if crash:
    os._exit(23)
return {"receipt": receipt}
```

图按 `durability="sync"` 运行。第二个进程重新编译图，连接原来的文件，交回相同的 `thread_id`。我先断言 `app.get_state(cfg).next` 仍是 `("send",)`，才调用 `app.invoke(None, cfg)`。

## 第一次恢复，我收到了第二号回执

第一组给每次请求各编一个号。第二组把编号和业务动作绑在一起，两次都带 `T7/v4/notify`。收信方给 `ref` 加唯一约束，插入后按原编号查回执。

```sql
INSERT INTO mail(ref) VALUES (?)
ON CONFLICT(ref) DO NOTHING;

SELECT id FROM mail WHERE ref = ?;
```

| 编号跟着谁 | 尝试 | 收信 | 回执号 |
|---|---:|---:|---:|
| 本次请求 | 2 | 2 | 2 |
| 稿件版本 | 2 | 1 | 1 |

我最想保留的其实是第二行最后那个 1。重复请求得到原来的回执，调用方就能往下走。要是只告诉它“重复了”，它还得另外判断上次到底有没有成功。

[LangGraph 的执行说明](https://docs.langchain.com/oss/python/langgraph/graph-api)提到节点重新执行时的副作用。摆在这两个文件中间看就很清楚了。检查点知道下一步还要发信，收件箱知道刚才已经收过。两边各自的记录都没错。

## 编辑真想再发一遍呢

“网络断了，替我重试”和“对方没看到，请再提醒一次”在按钮上可能只差两个字。前者沿用旧编号。后者得产生一条新的提醒意图，让接收端知道这封信确实应该再收一次。

真接外部服务时，我会先查它是否接受业务编号、保留多久、能否按编号查状态。同一个编号也不能悄悄换收件人或正文。若服务连查询都没有，超时之后只能先标成待核实。给自己数据库加一个唯一索引，管不到对方已经投出去的邮件。

*2026 年 12 月 19 日补记复测。LangGraph 1.1.6、SQLite 检查点组件 3.2.0，实际启动并结束子进程。收信方为本机数据库，没有发送外部邮件。*
