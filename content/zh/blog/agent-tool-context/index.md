---
title: "查稿件进度，为什么工具参数里只有 taskId？"
summary: "同一段 JSON 查同一篇稿件，换个登录人，返回值就变了。用 Spring AI 的真实工具回调，查清身份信息从哪里进来。"
tags: ["Agent 工程笔记", "Spring AI", "ToolContext", "灵犀写作"]
date: "2026-09-16"
authors: ["me"]
listing_image: "images/studio-a7719bdd57b6b1e202aa62d30bc11af2.webp"
cover_alt: "稿件抽屉的正面读入 T7 任务卡，侧面的锁孔接收带人像的身份钥匙"
agent_chapter: tools
agent_order: 40
agent_lab: tools
agent_project: ai-passage-creator
---

给灵犀写作加一个“帮我看看大纲写完没”的入口，我在草稿纸上列了两个参数。

- 稿件任务号，由用户指明。
- 用户编号，查稿件归谁。

第二个参数写到一半，想起原来的进度页根本没让我填过用户编号。怎么换成聊天入口，反而要多报一次身份？

![灵犀写作界面对照项目，同一批稿件在四种布局下的进度和操作入口](images/studio-ee582f76a35732b24512c64ddb32b30a.webp)

*界面来自独立的[对照项目](https://github.com/1byteone/ai-passage-creator-ui-comparison)。下面追的是公开教学示例的 Java 调用链，两者版本不同。*

## 从原来的进度接口往回走

在 [ArticleController](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/controller/ArticleController.java#L96-L110) 里，任务号走路径参数，当前用户从 HTTP 请求里取。控制器先查一次稿件详情，通过后才建 SSE 连接。

顺着 [getArticleDetail](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/service/impl/ArticleServiceImpl.java#L98-L106) 往下，服务层还要判断稿件归属和管理员角色。这个先后顺序给我省了不少设计工作。加一个查进度的工具，沿用服务层判断，换掉接收任务号的入口就够了。

## 给两个调用者同一段 JSON

我用 Spring AI 1.1.0 写了个小工具。实验里只留普通作者，T7 属于编号 7，正停在大纲编辑阶段。工具返回一个只有 `phase` 字段的 DTO，不用把文章正文交给模型。

```java
public Progress lookup(
        String taskId, ToolContext ctx) {
    var actor = (Actor) ctx.getContext()
        .get("actor");
    return service.read(taskId, actor);
}
```

方法上加好工具注解，再用 `ToolCallbacks.from` 取出真实回调。测试先解析它生成的 JSON Schema，`properties` 里确实只有一个 `taskId`。然后固定请求体为 `{"taskId":"T7"}`，只改调用侧传入的上下文。

| 调用侧 | 测试结果 |
|---|---|
| 作者 7 | 大纲编辑中 |
| 另一位作者 8 | 不可用 |
| 省略上下文 | 参数异常 |

第二行是我给这个原型定的返回值。第三行由[这个版本的回调实现](https://github.com/spring-projects/spring-ai/blob/v1.1.0/spring-ai-model/src/main/java/org/springframework/ai/tool/method/MethodToolCallback.java)提前拦下，业务方法还没执行。这两行如果在日志里都写成“查无此文”，接入时漏传上下文的问题就很难找了。

## 哪一步知道「我」是谁

[ToolContext 的用法](https://docs.spring.io/spring-ai/reference/1.1/api/tools.html)解决了多传一份上下文的需求。至于塞进去的作者编号是否可信，得看应用从哪里拿到它。我会在请求进入时从已验证的登录信息创建调用者对象，查询仍交给服务层。缺了身份就停止查询，提示用户检查登录状态。

还有一件事我会坚持保留。作者点开原稿、点进度按钮、在聊天框里问进度，三条路径应该引用同一套权限判断。将来增加协作编辑，谁能读某一篇稿件，就只改一个地方。

*2026 年 12 月 18 日补测。JUnit 直接调用工具回调，用内存数据代替稿件表，未调用模型或改动公开示例。*
