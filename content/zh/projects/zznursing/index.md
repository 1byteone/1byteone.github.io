---
title: "智颐养老护理系统"
date: 2026-08-24
summary: "我负责智颐的设备同步、健康评估和统一鉴权。沿两条数据路径追踪一条上报如何入库，以及模型输出如何成为评估记录。"
tags:
  - Java
  - Spring Boot
  - IoT
  - 团队项目
tech_stack:
  - Spring Boot 2.5.15
  - MyBatis-Plus
  - MySQL 8.0
  - Redis 7
  - 华为云IoTDA
  - 百度千帆大模型
  - Vue3 + Element Plus
links:
  - type: github
    url: https://github.com/1byteone/zznursing
    label: 查看代码
featured: true
article_form: case-study
listing_image: images/device-flow.png
status: "团队项目"
role: "后端开发"
duration: "5个月"
team_size: 6
highlights:
  - "设备属性批量入库"
  - "设备近况缓存"
  - "结构化评估结果"
---

护理人员查看设备记录时，需要知道数据是什么时候采集的。查看评估报告时，又要能追溯生成依据。在六人团队里，我负责设备同步、健康评估和统一鉴权。这里选取两条有公开实现的路径，区分**设备观测值和模型生成的字段**。

[回放三条上报，检查设备缓存 →](../../portfolio/#zznursing)

## 一次上报怎样变成多条记录

{{< rich-image src="images/device-flow.png" alt="智颐项目原始时序图，展示 IoT 平台、消息处理器、设备数据服务与数据库之间的调用" caption="公开仓库 docs/graph 中的设备数据流设计图。下文按当前服务实现说明写入和缓存顺序。" >}}

[设备数据服务](https://github.com/1byteone/zznursing/blob/141105adeb98827086fa6ef709247f47ba56ef55/zzyl-nursing-platform/src/main/java/com/zzyl/nursing/service/impl/DeviceDataServiceImpl.java#L162-L200)先用 IoT 设备编号查本地设备。找不到设备就记录错误并返回。对于有效的服务项，代码跳过空属性，把上报时间从 UTC 转为上海时间，再按属性拆成多条记录。

每个服务项先批量写库，再用设备编号更新 Redis 哈希。读取近况很方便，但同一设备的多个服务项共用一个缓存字段。**缓存里最后写入的一组属性，可能只覆盖一次上报中的一部分。**

## 评估报告从哪里来

[评估服务](https://github.com/1byteone/zznursing/blob/141105adeb98827086fa6ef709247f47ba56ef55/zzyl-nursing-platform/src/main/java/com/zzyl/nursing/service/impl/HealthAssessmentServiceImpl.java#L72-L150)读取缓存中的体检报告，构造提示词并调用千帆，再把返回结果解析成 `HealthReportVo`。模型返回的字段和服务端计算的字段有不同的来源。

| 字段 | 来源 | 复核重点 |
|---|---|---|
| 上报时间与属性值 | 设备消息 | 设备映射、时区和迟到消息 |
| 评分与风险描述 | 结构化模型响应 | 原始报告、缺失字段和输出格式 |
| 护理等级字段 | 服务端映射函数 | 边界值和人工复核流程 |

## 只用合成数据复查

在[公开仓库](https://github.com/1byteone/zznursing) `141105a` 的隔离环境中，可以构造一个虚拟设备，让两个服务项分别上报不同属性。检查两条历史记录，再比较缓存中剩下哪些字段。接着倒序重放时间戳，观察旧消息能否覆盖新值。

[父 POM](https://github.com/1byteone/zznursing/blob/141105adeb98827086fa6ef709247f47ba56ef55/pom.xml)指定 Spring Boot 2.5.15。本文仅分析软件实现，未使用真实住户资料或连接院内设备。模型结果需要由专业人员复核。
