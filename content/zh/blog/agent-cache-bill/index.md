---
title: "命中了九千个 Token，怎么还比原来贵？"
summary: "用一份灵犀写作大纲的两次生成算账。把缓存读取、写入和普通输入分开，再看这一份交付到底花了多少。"
tags: ["Agent 工程笔记", "成本核算", "提示缓存", "Java"]
date: "2026-10-31"
authors: ["me"]
listing_image: "images/studio-9325f0a9b2089096dab2e3847251c512.webp"
cover_alt: "橙色游标卡尺夹住长胶片里两帧相同的山景，重复部分仍在整条底片之内"
agent_chapter: operations
agent_order: 100
agent_lab: cost
agent_project: ai-passage-creator
---

我在纸上算出来 15.30 点。把缓存关掉重算，14.40 点。

两次都送了 12,000 个输入 Token，拿回 600 个输出。第二次还读到了 9,000 个缓存 Token。要是这张表交给我做选型，我大概会建议先把缓存关掉。

好在写测试之前，我多画了一条线。

## 在底片上圈出重复的那一段

灵犀写作示例把[选题、确认标题和确认大纲](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/controller/ArticleController.java#L159-L218)分成几个步骤。假如编辑看完大纲，想把第二节写得更具体，第二轮可以沿用前面的写作规范和资料，只改最后的要求。

我翻了 [Prompt Caching 的用量示例](https://developers.openai.com/api/docs/guides/prompt-caching)。在这个接口里，`input_tokens` 给出总输入，`input_tokens_details` 下面才是命中等明细。把它画成封面上的胶片就很直观。卡尺量到的两格已经在整条底片里了。

这次用一套自定的测试单价，每千个普通输入 1 点，读取缓存 0.1 点，写入缓存 1.25 点，输出 4 点。约定普通、读取、写入三部分互斥。换供应商前得先对它的用量字段做映射，写入是否单列、保留多久都可能改变这套算式。

```java
long fresh = input - cached - written;
if (fresh < 0) throw new IllegalArgumentException();
```

实际测试先用 Bean Validation 检查非负和分区边界，再用 `BigDecimal` 逐项相加。特地放了一条总数 12,000、读 9,000、写 4,000 的矛盾记录。遇到这样的数据我希望暂停结算，保留原明细，别把负数抹成零。

## 第一轮贵，第二轮便宜

| 场景 | 读入 | 写入 | 合计点数 |
|---|---:|---:|---:|
| 不缓存 | 0 | 0 | 14.40 |
| 首次写 | 0 | 9,000 | 16.65 |
| 再次用 | 9,000 | 0 | 6.30 |

开头的 15.30 是我用 12 点普通输入，加 0.9 点缓存读取，再加 2.4 点输出算的。里面整整多收了 9 点。第二轮实际只有 3,000 个普通输入。

更值得算的是两轮合起来的 22.95 点。和两次都不用缓存的 28.80 点比，省下 5.85 点。可是编辑要是第一轮就满意，写完缓存再也没读过，反而多花 2.25 点。

## 每份过稿成本怎么算

如果第二轮纯粹是因为第一轮漏了要求，最后只交付了一份大纲，那份大纲的成本还是 22.95 点。单拎最后一轮的 6.30 去汇报，连返工都能变成优化。

我会给账单留下任务号、尝试号、输入明细、输出和计价版本，再把交付结果接上。排查缓存看单次请求，评估写作功能看同一批任务总花费除以验收份数，没通过的尝试也要算进去。零份过稿就把这批花费单独列出来。

至于[创建任务时扣的用户额度](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/service/impl/ArticleServiceImpl.java#L80-L89)，我会另记一笔。编辑点了一次生成，后台为了修正格式多请求了一次模型，产品是否允许再扣一次，是另一条需要先谈清楚的规则。

*2026 年 12 月 19 日补记复测。JDK 21、JUnit 5，使用构造用量与虚拟点数。没有发送模型请求，表格不代表厂商报价或实付金额。*
