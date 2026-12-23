---
title: "ZhiYi Elderly Care Nursing System"
date: 2026-08-24
summary: "I worked on device ingestion, assessment reports and authentication. Two paths show how telemetry and generated fields enter the care platform."
tags:
  - Java
  - Spring Boot
  - IoT
  - Team Project
tech_stack:
  - Spring Boot 2.5.15
  - MyBatis-Plus
  - MySQL 8.0
  - Redis 7
  - Huawei Cloud IoTDA
  - Baidu Qianfan LLM
  - Vue3 + Element Plus
links:
  - type: github
    url: https://github.com/1byteone/zznursing
    label: Source code
featured: true
article_form: case-study
listing_image: images/device-flow.png
status: "Team project"
role: "Backend Developer"
duration: "5 months"
team_size: 6
highlights:
  - "Batch ingestion"
  - "Latest device cache"
  - "Structured assessment records"
---

Staff reviewing a sensor reading need its observation time. Staff reviewing a report need to trace its inputs. In a team of six, I worked on device ingestion, assessments and authentication. The two paths below distinguish **observations from generated fields**.

[Replay the device updates →](../../portfolio/#zznursing)

## How one message becomes several records

{{< rich-image src="images/device-flow.png" alt="Original project sequence diagram from IoT platform through message handler and device service to database" caption="Device ingestion design from the public repository’s docs/graph directory. The explanation below follows the current service implementation." >}}

The [device service](https://github.com/1byteone/zznursing/blob/141105adeb98827086fa6ef709247f47ba56ef55/zzyl-nursing-platform/src/main/java/com/zzyl/nursing/service/impl/DeviceDataServiceImpl.java#L162-L200) looks up the local device by its IoT ID. An unknown ID produces a log entry and an early return. For each valid service entry, it skips empty properties, converts UTC to Shanghai time and creates one record per property.

The service writes a batch to the database and then updates a Redis hash keyed by device ID. This makes recent values easy to read. Multiple services on one device share that field, so **the last cached batch may cover only part of a report**.

## Where the report fields come from

The [assessment service](https://github.com/1byteone/zznursing/blob/141105adeb98827086fa6ef709247f47ba56ef55/zzyl-nursing-platform/src/main/java/com/zzyl/nursing/service/impl/HealthAssessmentServiceImpl.java#L72-L150) builds a prompt from a cached report, calls Qianfan and parses the response into `HealthReportVo`. Some fields come from the model and others from application logic.

| Field | Source | Review |
|---|---|---|
| Observation time and value | Device message | Device mapping, time zone and late arrivals |
| Score and risk description | Structured model output | Input report, missing fields and format |
| Care category field | Server-side mapping | Boundary values and human review |

## Reproduce with synthetic data

In an isolated checkout of [revision `141105a`](https://github.com/1byteone/zznursing), create one fictitious device with two service entries reporting different properties. Compare the two stored rows with the fields left in the cache. Then reverse the timestamps to see whether a late message can replace a newer value.

The [parent POM](https://github.com/1byteone/zznursing/blob/141105adeb98827086fa6ef709247f47ba56ef55/pom.xml) specifies Spring Boot 2.5.15. This review used no resident records or live care devices. Qualified staff must review model outputs.
