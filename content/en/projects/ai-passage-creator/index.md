---
title: "LingXi AI Writing Platform"
date: 2026-08-24
summary: "I split drafting into Spring Boot tasks so an editor can change the title and outline before the system writes a full article."
tags:
  - AI
  - Java
  - Spring Boot
  - Streaming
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
    label: Public teaching demo
  - type: demo
    url: https://github.com/1byteone/ai-passage-creator-ui-comparison
    label: UI comparison and videos
featured: true
article_form: case-study
listing_image: images/comparison.webp
status: "Public demo"
role: "Independent Full-Stack Developer"
duration: "16 months"
team_size: 1
highlights:
  - "Title and outline approval"
  - "Task-scoped SSE updates"
  - "Four UI variants"
---

A writer who discovers a bad angle after the first draft has to start over. I designed the full-stack workflow around two decisions. **Choose a title, then edit and approve the outline before drafting begins.**

The complete application is private. The [public teaching example from Code Navigation](https://github.com/1byteone/ai-passage-creator-demo) illustrates the API. A [separate UI comparison](https://github.com/1byteone/ai-passage-creator-ui-comparison) records the editing experience. The two projects represent different versions.

[Replay the SSE callback order →](../../portfolio/#ai-passage-creator)

## Reviewing the same documents four ways

{{< rich-image src="images/comparison.webp" alt="Coss UI, Align UI, daisyUI and HeroUI show the same document titles, statuses and actions side by side" caption="Original browser capture from the UI comparison repository. Each column uses the same sample documents. Open the image for detail." >}}

Find the second document, identify its stage and locate the action to resume editing. Tables make it easy to scan several statuses. Cards leave room for more context about one draft. [Watch the desktop and mobile recordings](https://github.com/1byteone/ai-passage-creator-ui-comparison#readme).

## From task creation to approval

1. **Create.** The [article controller](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/controller/ArticleController.java#L62-L110) checks quota and creates a task through a service. It starts title generation asynchronously and returns a `taskId`.
2. **Observe.** The [browser client](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/frontend/src/utils/sse.ts) opens an `EventSource` connection. The server checks access before opening a stream for that task.
3. **Decide.** The editor submits a choice through the [title and outline endpoints](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/controller/ArticleController.java#L159-L218). This separates progress events from editorial commands, so each path can be investigated independently.

## What survives a refresh?

The [emitter manager](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/manager/SseEmitterManager.java#L26-L103) keeps connections in process and removes them on completion, timeout or error. A new connection can receive future events. There is no queue for replaying missed events.

To inspect revision `9a7dbf1`, note the task ID in the browser network panel, close the stream and compare the task detail response for the same ID. A recovering client should read the saved state before starting another draft. Cross-instance delivery and event replay still need separate verification.
