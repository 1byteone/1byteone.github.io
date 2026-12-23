---
title: "两个编辑都打开第一页，缓存该认谁？"
summary: "把灵犀写作的稿件列表扩成两个工作区。换人、换工作区，再把一篇稿转交出去，三次操作需要三种不同的检查。"
tags: ["Agent 工程笔记", "多租户", "Spring Cache", "H2"]
date: "2026-03-13"
authors: ["me"]
listing_image: "images/studio-ecf34d10aa2e0baa0ef90ab34c0c3b0e.webp"
cover_alt: "两只档案抽屉的封面都有太阳形镂空，三角签下是麦田，圆签下是工厂"
agent_chapter: architecture
agent_order: 90
agent_lab: cache-scope
agent_project: ai-passage-creator
---

给写作助手加一个“看看我还有哪些稿子没审”的入口，第一次打开查数据库，第二次直接读缓存。做需求拆解时，我差点把验收条件写成“同样的问题第二次不查库”。

我漏写了主语。

## 同样的第一页

翻到灵犀写作的[分页查询](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/service/impl/ArticleServiceImpl.java#L108-L134)，我看到两个输入。页码、条数、稿件状态放在请求里，登录人单独传。普通用户查自己的文章，管理员有另外的筛选逻辑。站在页面上看，两位编辑提交的筛选表单可以完全一样。

我在本地加了一个假设。写作助手卖给两家编辑部，编辑部内部各自编号，两边都可以有一名 7 号编辑。为了让结果一眼能看懂，H2 里只放三份稿。甲部的 7 号写麦田，乙部的 7 号写工厂，甲部的 8 号写茶园。

先让甲部的 7 号查待审稿，再请乙部的 7 号查同一页。两次用的都是 `REVIEW`、第一页、每页十条。我特意给 Spring 的 `ConcurrentMapCache` 只传了这三个条件当键。

乙部读到了麦田。把查询单独拿出来跑，乙部读到的却是工厂。断点要是打在 SQL 前面，第二次压根不会停下来。

## 把读者也写进键里

[Spring 的缓存说明](https://docs.spring.io/spring-framework/reference/integration/cache/annotations.html)有一节讲怎样从方法参数里选键。我这次直接写了两个记录类型，让自己能看见到底选了什么。

```java
record Access(String desk, int viewer, long grantVersion) {}
record Key(Access access, Filter filter) {}
```

工作区和读者来自服务端确认过的身份。筛选条件里保留状态、页码和大小。实验只有一种排序。下面各行沿用同一份缓存，最后两行中间发生了一次权限版本更新。

| 读者 | 版本 | 待审稿 |
|---|---:|---|
| 甲 7 号 | 1 | 麦田 |
| 乙 7 号 | 1 | 工厂 |
| 甲 8 号 | 1 | 茶园 |
| 甲 7 号转出后 | 1 | 麦田 |
| 甲 7 号转出后 | 2 | 空 |

倒数第二行才是我后来补的测试。数据库已经把麦田交给 8 号，7 号拿着旧范围再查，照样能命中。给两边都换成版本 2，7 号的列表才空下来，8 号同时看到了麦田和茶园。

## 谁负责把 1 变成 2

这个数字在测试里是我手动传的。真要上线，转交操作得连同可见范围一起更新，读取时还要拿到当前版本。假如连版本号本身也缓存五分钟，刚才的问题就原样回来了。

现在我会先问编辑，稿子转出去以后，原作者还能看标题吗？如果答案是立刻不能看，而我又给不了足够可靠的版本读取，这一页先走带权限条件的查询。页码一样就省一次查询，听起来很划算。算上转交、撤权、管理员代查，我反倒想先量一量这张列表到底有多慢。

*2026 年 12 月 19 日补记复测。Spring Cache、Spring JDBC 和 H2 本机实验。工作区、缓存与转交规则均为扩展练习，没有改动原项目。*
