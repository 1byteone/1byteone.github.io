---
title: "两个人同时确认标题，应该生成几份大纲？"
summary: "从灵犀写作教学示例读到一次先查再改。用两个 SQLite 连接重放旧版本提交，再在写出任务前中断事务。"
tags: ["Agent 工程笔记", "Spring Boot", "人工确认", "事务"]
date: "2026-08-28"
authors: ["me"]
listing_image: "images/studio-f51c74891d954af32e5af7317857b57c.webp"
cover_alt: "连杆把两枚印章联在一起，一枚落下后另一枚抬起，纸上只留下一个确认记号"
agent_chapter: architecture
agent_order: 10
agent_lab: dag
agent_project: ai-passage-creator
---

打开两张标签页，一张选标题 A，另一张选标题 B。两个按钮按下去的时候，页面都写着“等待选择”。哪张标题会出现在最后的稿件里？后台又会发出几次生成请求？

这两个问题得分开查。只看最后保存的标题，很可能漏掉一份已经发出去的大纲任务。

![同一批灵犀文档在四种界面中并列展示，第二篇均处于编辑中](images/studio-ee582f76a35732b24512c64ddb32b30a.webp)

*这是灵犀的独立界面对照稿，用来说明用户看到的文档状态。下文读的是编程导航公开教学示例，两者版本不同。*

## 顺着一次点击往下读

[控制器](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/controller/ArticleController.java#L159-L218)接收标题，调用服务保存选择，接着启动第二阶段。[服务实现](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/service/impl/ArticleServiceImpl.java#L231-L273)先找任务、检查权限，再确认阶段为 `TITLE_SELECTING`，最后填入标题并调用 `updateById`。大纲确认也有自己的阶段限制。

读到这里，我能确认已有阶段检查。仅凭这段代码，还无法断言实际数据库环境中两个并发请求都会成功。于是我把想验证的情形单独抽出来，去掉模型调用，也不假设教学项目采用了某种锁配置。

## 两个连接都先读到第 7 版

实验使用 SQLite 文件和两个独立连接。让 A、B 都完成读取，依次提交写入，固定这种交错顺序。每次成功更新就在同一事务内插入一条待发送任务，方便数清副作用。表里的 A、B 两列是各自更新的行数。“待发”表示提交后留在表里的任务数。

| 条件 | A | B | 标题 / 版 | 待发 |
|---|---:|---:|---|---:|
| 仅 ID | 1 | 1 | B / 9 | 2 |
| 加版本 | 1 | 0 | A / 8 | 1 |
| A 中断 | 回滚 | 1 | B / 8 | 1 |

```sql
UPDATE task
SET phase = 'RUN', title = :title,
    version = version + 1
WHERE id = :id AND phase = 'PICK'
  AND version = :seen
```

第二、三行都在任务 ID 之外校验了阶段和版本。第二行里 B 匹配不到旧状态，更新行数是 0。我会把当前标题连同新版本返回给页面，让第二个编辑者决定要不要重新发起修改。自动带上第 8 版再试，会绕开人刚做的选择。

## 第三行比第二行更让我放心

故意让 A 在更新标题之后、插入待发送任务之前抛出异常，两处改动一起回滚，B 还能接着做。放进 Spring 服务时，我想把条件更新和写入 outbox 记录放在同一个事务方法里。只有更新成功才写任务，模型调用留给提交后的独立消费者。

这样也有代价。后台得有人捡起待发送任务，处理发送成功却没来得及标记的情况。消费者仍需按任务、阶段和版本去重。单机原型如果暂时用不上独立队列，我至少会存一个能被定时扫描出来的待处理状态。

这次验证覆盖的是一种指定写入顺序。换成 MySQL，我还会用两个真实事务，在读完第 7 版时用同步屏障放行，断言只有一条生成记录。用户看见一份稿件，只完成了验收的一半。

*12 月 18 日补记。这个实验只覆盖提交顺序。接入可恢复的审批流程时，我还会验证[中断恢复时可能再次执行的节点代码](https://docs.langchain.com/oss/python/langgraph/interrupts)，特别是提醒和扣额度。*
