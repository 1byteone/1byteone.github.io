---
title: "扣库存的请求超时了，Agent 能再试一次吗？"
summary: "拿商城库存的前值更新做一轮乱序推演。五次到达、两个业务动作，分清重放、冲突和等待补偿。"
tags: ["Agent 工程笔记", "幂等", "MyBatis-Plus", "消息队列"]
date: "2026-09-04"
authors: ["me"]
listing_image: "images/studio-b47adcf9389ae700a30712239b7433e1.webp"
cover_alt: "两张 A 订单进入出货闸机，重复票据被拦住，库存显示 9，出口只有一个包裹"
agent_chapter: tools
agent_order: 80
agent_lab: recovery
agent_project: ecommerce-rag-search
---

我愿意给只读的天气查询一次重试机会。把工具换成“扣一件库存”，看到超时，我想先知道上一次执行到了哪里。

调用方能确定的是没有及时收到结果。可能消息还没送达，也可能库存已经扣完，只有回执丢了。这时候让模型根据错误描述再生成一份请求，它很可能连请求编号都换掉。

## 商城代码里有两个值得借的判断

在微云商城实训的[库存消费者](https://github.com/1byteone/mall-micro-cloud/blob/d8f86e687bbaeeb010f239eddf1b4b06fcc5bec6/mall-services/mall-seckill-service/src/main/java/itcast/cloud/mall/services/seckill/consumer/StockDeductConsumer.java#L30-L49)里，Redis 用交易号做 30 秒的短期去重。到了[库存流水服务](https://github.com/1byteone/mall-micro-cloud/blob/d8f86e687bbaeeb010f239eddf1b4b06fcc5bec6/mall-services/mall-seckill-service/src/main/java/itcast/cloud/mall/services/seckill/service/impl/SeckillStockFlowServiceImpl.java#L33-L60)，程序先插入流水，再用活动、商品和原库存三个条件更新，最后写回处理状态。更新命中记 1，未命中记 2。

把原库存放在条件里，能阻止一些过期消息覆盖新值。可一条消息没有命中，也可能只是它**来早了**。

## 我把第二条消息挪到了最前面

初始库存 10。业务动作 a 把 10 改成 9，b 接着把 9 改成 8。用一个 Python 字典保存已经执行成功的动作，把“同一编号却换了参数”也塞进来。

| 到达顺序 | 请求 | 结果 | 库存 |
|---:|---|---|---:|
| 1 | b，9 → 8 | 缺前序 | 10 |
| 2 | a，10 → 9 | 执行 | 9 |
| 3 | a，10 → 9 | 重放结果 | 9 |
| 4 | a，10 → 7 | 参数冲突 | 9 |
| 5 | b，9 → 8 | 执行 | 8 |

第一行如果直接标记成“已处理”，第五行就再也等不到执行机会。反过来，遇到所有未命中都反复重试，一个真正过期的动作可能永远出不了队列。

这张表是给 Agent 写工具做的顺序实验。它没启动 Redis、RocketMQ 或 MySQL，也没模拟 30 秒窗口。尤其是第五行，实验明确重新投递了 b，商城消费者在窗口内可能直接跳过这次投递。

## 把编号放到用户确认那一刻

我会在用户确认动作时，由业务服务创建操作号，绑定操作者、目标商品、数量和动作版本。模型可以换措辞，执行器也可以重连，操作号都跟着同一次确认走。用户明确要再买一件，哪怕参数相同，也应创建新操作号。

落库时给业务范围内的操作号加唯一约束，同时存规范化参数和已有结果。同号同参返回历史收据，同号异参明确拒绝。前序未到则留下待核对记录，附上下一次核对时间和最大等待期。超出期限仍查不明白，就把操作号交给人工查账。

还有个反例得记下来。库存从 10 扣到 9，后来补货又回到 10。只比较数量，一条很早的旧消息也可能再次匹配。要识别它，还得看流水身份或单调递增的业务版本。

所以工具超时后，我最想让界面多出一个“查询这次操作”的入口。把“再扣一次”放成默认按钮，等于让用户替系统猜结果。

*12 月 18 日补记。给恢复执行的工作流接入扣减工具，我会参照[持久化执行的副作用处理](https://docs.langchain.com/oss/python/langgraph/durable-execution)，把操作号和执行结果一起保留，恢复时先检查已完成的动作。*
