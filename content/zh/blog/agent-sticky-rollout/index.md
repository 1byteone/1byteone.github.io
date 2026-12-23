---
title: "灰度从一成放到一半，写到一半的稿子归谁？"
summary: "固定同一批任务，分别放量、撤量和停用新版本。把首次分配与恢复时的决定拆开，看看哪些任务会跨版本。"
tags: ["Agent 工程笔记", "灰度发布", "Java", "长任务"]
date: "2026-11-26"
authors: ["me"]
listing_image: "images/studio-16ae3b8077ec25f62e99c6a085f97da9.webp"
cover_alt: "橙色列车的车厢都在海湾左侧高架桥上，岔道右侧的轨道仍然空着"
agent_chapter: delivery
agent_order: 70
agent_lab: dag
agent_project: ai-passage-creator
---

先看第 37 号桶。

上午新版本占 10%，它没选上，老版本给编辑写了一份大纲。下午比例调到 50%，编辑点下确认。分桶函数没换，任务号也没换，结果正文交给了新版本。

如果两个版本只是温度参数差一点，编辑或许察觉不到。要是新版把章节里的图片说明改成了单独的素材清单，接手那一刻就得决定怎么读旧稿了。

## 我把散列这一步先拿掉了

[OpenFeature 的求值上下文](https://openfeature.dev/specification/sections/evaluation-context/)里有一个标识求值对象的字段 `targeting key`。[百分比发布的分桶说明](https://launchdarkly.com/docs/home/releases/percentage-rollouts)则解释了对象怎样落进桶里。以前读到“确定性”三个字，我很容易把它理解成“以后永远走同一个版本”。

这次我直接准备 0 到 99 号桶，每桶放一份稿子。桶号永远不变，只改分界线。这样不用讨论某个散列算法到底均不均匀，也不会把一百份样本的结果当成实际流量预测。

```java
static Route pick(int bucket, int threshold) {
    if (bucket < 0 || bucket >= 100 || threshold < 0 || threshold > 100)
        throw new IllegalArgumentException();
    return bucket < threshold ? Route.V2 : Route.V1;
}
```

初次接单时，0 到 9 号走新版，其余走旧版。我给每份任务保存当时的选择，再分别用三个不同的比例恢复同一批任务。

## 每一行都和最初的一成比较

| 新比例 | 重算换版 | 固定后换版 |
|---|---:|---:|
| 10% | 0 | 0 |
| 50% | 40 | 0 |
| 0% | 10 | 0 |

中间一行，10 到 49 号桶一起换了版本，37 号正好在里面。最后一行把新流量收回到零，重新计算会把最初那十个新版任务送回旧版。它们已经写出来的内容却不会跟着变回去。

我又把阈值两边单独写成断言。比例为 10 时，9 号走新，10 号走旧。少一个等号，决定的是边界上那一整桶。

## 新版出了问题，原来的十份还继续吗

这是我写完上表才想到的麻烦。保存版本解决了跨版本交接，但它也会让正在执行的任务继续走有问题的版本。

所以我另加一个紧急停用开关。普通撤量只限制新任务，紧急停用时，让原本走新版的十份先进入 `HOLD`，等迁移或人工确认。测试里真的数了一次，暂停十份，另外九十份保留原路。

灵犀写作的[确认标题与确认大纲](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/controller/ArticleController.java#L159-L218)是两次独立请求。放在这个流程里，我愿意把工作流版本跟任务一起存。想让一名编辑在同一次体验里看到同一套界面，可以按用户分配界面实验。要判断一份已保存的大纲能交给哪个执行器，还是得读任务自己的版本。

*2026 年 12 月 19 日补记复测。JDK 21、JUnit 5，使用固定桶号和内存记录，未连接灰度平台，也未切换生产流量。*
