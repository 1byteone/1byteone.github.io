---
title: "额度扣了，第一份标题任务谁来接？"
summary: "在灵犀写作的两次调用之间模拟派单被拒。关掉 Spring 容器，换一个读取者，看看数据库还记不记得下一步该做什么。"
tags: ["Agent 工程笔记", "Spring 事务", "Outbox", "故障恢复"]
date: "2026-07-07"
authors: ["me"]
listing_image: "images/studio-81b97a5682e6c4c9197c591fcb160391.webp"
cover_alt: "打勾的信封已锁进档案柜，投递管道仍空着，抽屉里露出红色派单票"
agent_chapter: architecture
agent_order: 20
agent_lab: recovery
agent_project: ai-passage-creator
---

这次读代码，我把光标停在了两次方法调用之间。

灵犀写作的[创建接口](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/controller/ArticleController.java#L72-L90)先调用 `createArticleTaskWithQuotaCheck`，拿到任务号以后，再调用 `executePhase1` 开始生成标题。点进[服务实现](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/service/impl/ArticleServiceImpl.java#L80-L89)，配额扣减和任务创建放在同一个事务里。

我给自己出的题是，第一步已经成功，第二步提交给执行器时被拒绝。用户刷新页面，还能不能继续刚才那一次？如果只能让他重新提交选题，刚扣的那份额度怎么算？

## 先把故障固定在同一个位置

我用 H2 建了三张小表。账户只有一个额度，任务表用 T1 做主键，还有一张待发记录表 `outbox`。把“执行器拒绝接单”做成一个固定抛出 `RejectedExecutionException` 的方法，省掉把线程池真的挤满的过程。

第一组提交后直接调用它。第二组在事务里发布事件，由 Spring 的 `AFTER_COMMIT` 监听器接单，记录一次拒绝后结束。第三组把任务号和待发记录一起提交，随后第一次派发照样失败。最后一组写完三张表就主动回滚。

```java
tx.executeWithoutResult(status -> {
    if (db.update("update account set quota=quota-1 where quota>0") != 1)
        throw new IllegalStateException("quota");
    db.update("insert into jobs values(?, 'PENDING')", "T1");
    db.update("insert into outbox(id) values(?)", "T1");
});
```

这是第三组的事务部分。每组执行完我都关闭 Spring 上下文，保留一条 H2 连接让内存库继续存在，再新建一个读取者。它只认识待发记录，不去猜哪些任务应该重新启动。

| 实验 | 余额 | 任务 | 待发 |
|---|---:|---:|---:|
| 直接派发 | 0 | 1 | 0 |
| 事务监听 | 0 | 1 | 0 |
| 写待发表 | 0 | 1 | 1 |
| 主动回滚 | 1 | 0 | 0 |

## 监听器确实运行了

第二组的拒绝计数是 1。我特意断言了这个值，否则连监听器没注册都可能得到相同的表格。

[Spring 的事务事件](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)能选在事务的哪个阶段触发。这里我只注册了普通监听器，失败后没有再落一条记录。新读取者打开待发表，自然什么都看不到。若在项目里用 [Spring Modulith 的事件发布登记机制](https://docs.spring.io/spring-modulith/reference/events.html)，就得把它随业务事务写下的发布记录也算进去。

第一组和第二组的任务其实都还在。对只有一个固定起点的小服务，我会优先考虑扫描超时未领取的任务。前提是能区分“还没发出去”和“已经在跑，只是没回报”。做不到这点，巡检程序可能跟慢任务抢活。

## 再故意丢一次回执

第三组找到了 T1。我让接收端先接下它，暂时不把待发记录标成已送达。下一轮就会再次读到同一个任务。

```sql
UPDATE jobs SET state='ACCEPTED'
WHERE id='T1' AND state='PENDING';
```

第一次更新了 1 行，重投更新 0 行。补记回执后，待发数回到 0，剩余额度仍是 0。这条更新只能保证样本里的状态转换一次。后面如果还要发起付费调用，远端已经接收、本地还没记结果的间隙依然存在。

给这个功能写需求，很容易只留一句“失败后可重试”。做完这轮，想把它换成一句编辑能验收的话。派单失败后，从原任务继续，沿用原任务号，不再扣第二份额度。至于用任务表巡检还是单独的待发表，取决于一份稿件后面还有多少种消息要分别追踪。

*2026 年 12 月 19 日补记复测。Spring Boot 3.5.13 依赖管理、Spring JDBC、JUnit 5、H2 内存库。使用真实事务和事件监听，模拟执行器拒绝与回执丢失。没有重启 JVM、接入消息中间件或复现线上事故。*
