---
title: "模型暂时不可用，为什么还要让编辑打开旧稿？"
summary: "给 Spring Boot 写作服务接上两种探针和两个业务接口。依次停掉模型入口、本机接单能力，再从四组 HTTP 状态码推演流量该往哪里去。"
tags: ["Agent 工程笔记", "Spring Boot", "Actuator", "部署运维"]
date: "2026-12-03"
authors: ["me"]
listing_image: "images/studio-ddb716b615fee09e08e112ff70bf8842.webp"
cover_alt: "雨夜报社里，编辑仍能在灯下读旧稿，隔壁印刷机前的挡杆已落下，红灯亮起"
agent_chapter: operations
agent_order: 90
agent_lab: inference
agent_project: ai-passage-creator
---

假设我正在改昨天写完的稿子。今天模型服务有点问题，点“再生成一版”失败，我能理解。可要是连昨天的草稿都打不开，我大概会先担心文章丢了。

写部署检查时，这两件事很容易被我压成一个问题，模型现在通不通？

## 先把能读和能写分开

灵犀写作的[公开控制器](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/controller/ArticleController.java#L63-L124)有单独的任务创建和详情查询入口。读一篇已经保存的稿件，按这条调用链看，没必要为了显示正文再请求一次模型。

我搭了一个小型 Spring Boot 服务，随机端口，只监听本机。`GET /draft` 返回已保存的状态，`POST /generate` 只检查当前能否接单。两个开关分别表示上游是否可用，以及这个实例是否还接新任务。

我把本机接单状态做成一个名为 `dispatch` 的健康指示器，放进就绪组。模型开关只在生成接口检查。下面是测试使用的关键配置。

```yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,dispatch
```

## 连发十六次 HTTP 请求

每切一次状态，顺序访问存活探针、就绪探针、草稿和生成接口。202 只表示接受请求，生成结果还没出来。

| 状态 | 存活 | 就绪 | 读稿 | 生成 |
|---|---:|---:|---:|---:|
| 正常 | 200 | 200 | 200 | 202 |
| 上游停 | 200 | 200 | 200 | 503 |
| 本机停接 | 200 | 503 | 200 | 503 |
| 恢复 | 200 | 200 | 200 | 202 |

第二行是我希望编辑看到的效果。已有内容可以继续读，生成入口明确提示稍后再试。所有实例共用一个上游时，挨个重启它们帮不上忙，反倒可能把原本还能用的功能也拖下去。

第三行读稿为什么还有 200？测试客户端直接连着这个端口。就绪探针可以提醒调度系统别往这里送新流量，它不会替应用关闭 HTTP 路由。还在直连的请求，业务自己得接得住。

## 第三行也暴露了一处设计代价

按 [Kubernetes 探针的语义](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)，实例不再就绪后，常规服务流量通常就不再分给它。如果读稿和生成共用一组实例，所有机器都因为写作队列满了而退出就绪，用户照样读不到旧稿。表里那个 200 没有覆盖负载均衡这一段。

所以，短暂排队过长，我更倾向于只在生成接口限流。实例确实要下线时，再切换整机就绪状态。等读写容量差得足够大，值得独立扩缩容，再把两类请求分开部署。

[Spring Boot 的 Actuator 文档](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html)把附加哪些外部依赖留给应用决定。现在要我填这张清单，我会先问产品同学，某个依赖停了，用户还有哪一步必须能做完？

*2026 年 12 月 18 日补测。Spring Boot 3.5.13、JDK 21，使用真实 HTTP 和 Actuator，草稿及模型可用性由测试替身提供。未运行 Kubernetes 集群。*
