---
title: "分布式微云商城"
date: 2026-05-15
summary: "一次秒杀扣库存，从 RocketMQ 消费到 MySQL 落库。用重复和乱序两种消息检查 Redis 去重与条件更新的边界。"
tags:
  - Java
  - Spring Boot
  - 微服务
  - 分布式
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
    label: 查看代码
featured: true
article_form: case-study
status: "微服务实训"
role: "核心后端负责人"
duration: "4个月"
team_size: 4
highlights:
  - "按事务编号短时去重"
  - "条件更新保护库存"
  - "事务内记录同步结果"
---

数据库里剩 10 件商品，两个请求先后把库存预扣到 9 和 8。**如果第二条消息先到，数据库最后会剩几件？** 在四人商城实训中，我负责秒杀链路和分布式一致性设计。这个问题最能解释为什么要同时看消息和库存流水。

[调换消息顺序，对照库存与流水 →](../../portfolio/#ecommerce-rag-search)

## 追踪一次扣减

[RocketMQ 消费者](https://github.com/1byteone/mall-micro-cloud/blob/d8f86e687bbaeeb010f239eddf1b4b06fcc5bec6/mall-services/mall-seckill-service/src/main/java/itcast/cloud/mall/services/seckill/consumer/StockDeductConsumer.java#L30-L49)解析消息，用事务编号构造 Redis 键。只有首次写入成功的消息会进入库存服务，键的有效期为 30 秒。

[库存流水服务](https://github.com/1byteone/mall-micro-cloud/blob/d8f86e687bbaeeb010f239eddf1b4b06fcc5bec6/mall-services/mall-seckill-service/src/main/java/itcast/cloud/mall/services/seckill/service/impl/SeckillStockFlowServiceImpl.java#L33-L60)在同一个数据库事务中插入待处理流水、尝试更新库存，再回写结果。下面是从 MyBatis-Plus 条件提炼出的等价伪 SQL。

```sql
UPDATE stock
SET quantity = :after
WHERE activity_id = :activity
  AND sku_id = :sku
  AND quantity = :before
```

## 把两条消息调换顺序

设 A 表示 10 → 9，B 表示 9 → 8。下表按公开代码推演，每行从库存 10 开始，假设没有其他写入。

| 投递顺序 | 流水结果 | 库存 |
|---|---|---|
| A，再 B | 两次条件都成立，均记为 1 | 8 |
| A，30 秒内重复 A | 第二次未取得 Redis 键，跳过写入 | 9 |
| B，再 A | B 的前值不匹配，记为 2。A 成功，记为 1 | 9 |

第三行解释了一个容易漏掉的代价。条件更新能拦住不匹配的写入，**它也可能跳过提前到达的有效消息**。如果没有后续补偿，单看这段代码，库存会停在 9。

## 如何复查和改进

在[实训仓库](https://github.com/1byteone/mall-micro-cloud)的 `d8f86e6` 版本中，沿 `stockDeductInput` 查到 `recordStockFlow`。用同一活动和 SKU、两个不同的事务编号，分别按表中顺序投递，核对库存值与流水状态。

下一步应对状态 2 做对账，再验证数据库回滚后 Redis 键仍在有效期内的重试行为。这是代码推演，未运行完整消息集群，也没有据此推算并发容量。
