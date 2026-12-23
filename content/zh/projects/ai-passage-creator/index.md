---
title: "灵犀智能写作"
date: 2026-08-24
summary: "从选标题到确认大纲，我用 Spring Boot 分阶段执行写作任务，让编辑在生成正文前就能调整方向。"
tags:
  - AI
  - Java
  - Spring Boot
  - 流式输出
tech_stack:
  - Spring Boot 3
  - Spring AI Alibaba
  - MyBatis Flex
  - Redis
  - SSE
  - ThreadPoolTaskExecutor
  - Pexels
links:
  - type: github
    url: https://github.com/1byteone/ai-passage-creator-demo
    label: 公开教学示例
  - type: demo
    url: https://github.com/1byteone/ai-passage-creator-ui-comparison
    label: 四套界面与录屏
featured: true
article_form: case-study
listing_image: images/comparison.webp
status: "公开示例"
role: "独立全栈开发"
duration: "16个月"
team_size: 1
highlights:
  - "标题和大纲分步确认"
  - "按任务订阅 SSE 进度"
  - "四套写作界面对照"
---

一篇稿件写完才发现选题偏了，编辑就得重来。我在灵犀负责全栈设计与开发，把写作拆成几个可以停下来做决定的阶段。**作者先选标题，再改大纲，确认之后才继续写正文。**

完整应用保留在私有仓库。下面用[编程导航的公开教学示例](https://github.com/1byteone/ai-passage-creator-demo)说明接口设计，用[独立的界面对照项目](https://github.com/1byteone/ai-passage-creator-ui-comparison)展示编辑操作。两份材料对应不同版本。

[重排回调顺序，复查 SSE 连接丢失 →](../../portfolio/#ai-passage-creator)

## 同一批稿件，四种审阅方式

{{< rich-image src="images/comparison.webp" alt="四栏并排展示相同文档在 Coss UI、Align UI、daisyUI 和 HeroUI 里的标题、状态和入口" caption="灵犀 UI 对照项目的浏览器原图。四个方案使用同一批示例稿件，可放大查看。" >}}

看第二篇稿件，先找出它处于哪个阶段，再找继续编辑的入口。表格便于横向扫过多篇文档，卡片给单篇稿件留出了更多上下文。[查看桌面和手机录屏](https://github.com/1byteone/ai-passage-creator-ui-comparison#readme)。

## 从任务创建到人工确认

1. **创建。** [文章控制器](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/controller/ArticleController.java#L62-L110)调用服务检查额度并创建任务，启动异步标题生成，把 `taskId` 返回浏览器。
2. **观察。** [前端订阅代码](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/frontend/src/utils/sse.ts)用 `EventSource` 打开进度连接。服务端先校验访问权限，再为该任务建立 SSE 通道。
3. **决定。** 编辑通过 [标题与大纲确认接口](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/controller/ArticleController.java#L159-L218)提交选择。进度由服务端推送，编辑意图由普通 HTTP 请求表达，两条路径可以单独排查。

## 刷新页面后能找回什么

[连接管理器](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/manager/SseEmitterManager.java#L26-L103)把连接保存在进程内，结束、超时或出错都会清理。重新连接能收到后续事件，之前的事件没有可供回放的队列。

复查版本 `9a7dbf1` 时，可以在浏览器网络面板记下任务编号，断开进度流，再对照同一任务的详情接口。恢复界面时应先读任务状态，避免因为连接断开而重新创建稿件。多实例下的事件转发和断点续传仍需单独验证。
