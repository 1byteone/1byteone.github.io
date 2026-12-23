---
title: "Distributed Micro Cloud Mall"
date: 2026-05-15
summary: "Follow a flash-sale deduction from RocketMQ to MySQL. Duplicate and reordered messages expose the limits of Redis deduplication and conditional updates."
tags:
  - Java
  - Spring Boot
  - Microservices
  - Distributed
tech_stack:
  - Spring Boot 3.3.2
  - Spring Cloud Alibaba
  - Nacos
  - Gateway
  - Sentinel
  - MyBatis-Plus
  - Feign
  - Redis
  - MySQL
  - Elasticsearch
  - RocketMQ
  - Seata
links:
  - type: github
    url: https://github.com/1byteone/mall-micro-cloud
    label: Source code
featured: true
article_form: case-study
status: "Training project"
role: "Core Backend Lead"
duration: "4 months"
team_size: 4
highlights:
  - "Short-lived transaction keys"
  - "Conditional stock writes"
  - "Transactional audit records"
---

A product has ten units left. Two reservations reduce that number to nine and then eight. **What does the database show if the second message arrives first?** I led the flash-sale and consistency work on a four-person training project. This example explains why I look at both the message and the inventory log.

[Compare stock and ledger entries →](../../portfolio/#ecommerce-rag-search)

## Trace one deduction

The [RocketMQ consumer](https://github.com/1byteone/mall-micro-cloud/blob/d8f86e687bbaeeb010f239eddf1b4b06fcc5bec6/mall-services/mall-seckill-service/src/main/java/itcast/cloud/mall/services/seckill/consumer/StockDeductConsumer.java#L30-L49) parses the payload and builds a Redis key from its transaction ID. Only the first successful insert reaches the stock service. The key expires after 30 seconds.

The [stock service](https://github.com/1byteone/mall-micro-cloud/blob/d8f86e687bbaeeb010f239eddf1b4b06fcc5bec6/mall-services/mall-seckill-service/src/main/java/itcast/cloud/mall/services/seckill/service/impl/SeckillStockFlowServiceImpl.java#L33-L60) inserts a pending record, attempts an update and records the outcome in one database transaction. This pseudocode captures the MyBatis-Plus predicate.

```sql
UPDATE stock
SET quantity = :after
WHERE activity_id = :activity
  AND sku_id = :sku
  AND quantity = :before
```

## Reverse the delivery order

Let A represent 10 → 9 and B represent 9 → 8. Each trace starts at ten with no other writers. The table follows the published code.

| Delivery | Result | Stock |
|---|---|---|
| A, then B | Both predicates match. Both records get status 1. | 8 |
| A twice within 30 seconds | Redis rejects the duplicate key. | 9 |
| B, then A | B misses and gets status 2. A succeeds with status 1. | 9 |

The third trace illustrates the cost. **A valid event that arrives early can also fail the predicate.** Without reconciliation, this path leaves nine units in the database.

## Verify the failure path

In revision `d8f86e6` of the [training repository](https://github.com/1byteone/mall-micro-cloud), follow `stockDeductInput` to `recordStockFlow`. Use a single activity and SKU with two distinct transaction IDs. Replay the three orders and compare the final count with the log.

I would reconcile status 2 records and test a retry while the Redis key survives a database rollback. These are code traces. I did not run a complete messaging cluster or measure throughput for this study.
