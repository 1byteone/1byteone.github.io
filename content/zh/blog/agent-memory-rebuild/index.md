---
title: "用户只说过一次，记忆库里怎么有三条？"
summary: "把原话、会话摘要和跨天整理放进同一张事件表。撤回一条确认以后，再去看写作助手还会不会自动替人选短标题。"
tags: ["Agent 架构笔记", "长期记忆", "SQLite", "灵犀写作"]
date: "2026-11-12"
authors: ["me"]
listing_image: "images/studio-10f3d2de330df5529ecdeabc04468e70.webp"
cover_alt: "三张羽毛卡片的红线汇在同一枚图钉上，另一张卡片的连线已被剪断"
agent_chapter: architecture
agent_order: 80
agent_lab: knowledge
agent_project: ai-passage-creator
---

我给写作助手设计过一个很诱人的小功能。用户老是把长标题改短，下次就直接给他短一点的。

拿纸笔画数据表的时候，我发现这个“老是”特别容易做出来。周一，用户在稿件 T1 里确认喜欢短标题。对话收尾时，助手总结了一次。晚上整理笔记，又把这条偏好抄进作者画像。第二天一查，三条记录齐齐整整。

只发生过一次的事，经过两轮整理，看起来像一种习惯。

## 给每句话找个出处

灵犀写作的[公开服务实现](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/service/impl/ArticleServiceImpl.java#L231-L251)保存用户选中的标题和补充描述。选中了一个短标题，可能只是因为另两个候选写得不好。要做长期偏好，我宁愿等用户明确表达。

11 月读 [Anthropic 写的 Agent 记忆整理实验](https://www.anthropic.com/research/components-of-agent-memory)，我对离线整理最感兴趣的地方是纠错。于是我给自己的小实验加了个条件，整理器能合并记录，也得能解释一条结论为什么消失。

我在 SQLite 里设了一条故意偏保守的产品规则。两篇不同稿件里出现明确确认，才把“偏好短标题”放进下一篇的默认选项。这个门槛是为了方便试验。用户直接在设置里选的默认值应当立即生效。

| 序号 | 来源 | 事件 |
|---:|---|---|
| 1 | T1 | 确认短标题 |
| 2 | T1 | 会话摘要 |
| 3 | T1 | 整理摘要 |
| 4 | T2 | 再次确认 |
| 5 | T2 | 撤回第 4 条 |

前四行落库后，最终偏好引用了 1 和 4。两条摘要都可以用来阅读，计数时跳过。

## 最容易漏掉的是撤回后的第一次读取

第 5 条已经写进事件表，单查“短标题”仍有四条记录。更糟糕的是，我直接读取上一次整理好的偏好表，`short` 也还在。用户刚点过撤回，下一篇又收到三个短标题，刚才那次点击有什么用？

```sql
SELECT e.preference
FROM event e
WHERE e.kind = 'confirmed'
  AND NOT EXISTS (
    SELECT 1 FROM event r
    WHERE r.kind = 'withdraw'
      AND r.target = e.seq
  )
GROUP BY e.preference
HAVING count(DISTINCT e.source) >= 2
```

按这条规则重算，偏好表空了。再跑一次，依旧为空。随后加上第 6 条，T3 明确确认，“短标题”重新出现。最后一步用来排除另一种过头的做法，撤回某次确认以后，把这个偏好永远拉进黑名单。

## 这几秒钟我不想等夜间任务

如果放到实际服务里，我会让撤回和偏好失效一起提交。读请求看见旧版本，就暂时用普通选项。等后台重算结束，发布新结果前还要核对事件版本，防止一个跑得慢的旧任务把失效的偏好写回来。

还有个界面上的小决定。与其显示“系统认为你喜欢短标题”，我更愿意显示“根据两篇稿件的选择”，点开能看到原来的两次确认。用户看到哪篇不合适，可以只撤那一条。

*12 月 18 日补测，单作者合成数据。实验验证了撤回和重建，保留了原事件。彻底删除个人资料需要另外处理原文、摘要和备份。*
