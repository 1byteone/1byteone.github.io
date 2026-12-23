---
title: "给 Agent 的小脚本 500 格 fuel，够算几行？"
summary: "在 Wasmtime 里跑一段只会加二的计算。用同一份输入对比预算耗尽和正常返回，顺便把工具出错时该显示什么想清楚。"
tags: ["Agent 工程笔记", "Wasmtime", "执行沙箱", "资源预算"]
date: "2026-07-16"
authors: ["me"]
listing_image: "images/studio-915d5537deac7c72d604dddb4d667827.webp"
cover_alt: "计量表指针落入红区，41 号票已打勾出机，42 号票停在红色挡杆旁"
agent_chapter: tools
agent_order: 70
agent_lab: wasm-fuel
agent_project: ecommerce-rag-search
---

八行库存流水，每行两件，一共十六件。要是换成八十行，助手回一句“没有记录”，我会先去查筛选条件。

这次倒是不用查。八十行在那里好好的，是负责计算的程序被停了。

## 我只让它算一个整数

在[微云商城的流水服务](https://github.com/1byteone/mall-micro-cloud/blob/d8f86e687bbaeeb010f239eddf1b4b06fcc5bec6/mall-services/mall-seckill-service/src/main/java/itcast/cloud/mall/services/seckill/service/impl/SeckillStockFlowServiceImpl.java#L33-L60)里，数量、变更前后库存和同步状态分别落在不同字段上。真要核对一场活动，得先区分哪些流水已经生效。这次我把业务判断提前做完，假定每一行都有效、数量都是二，只传行数给计算模块。

四月份读到 [Anthropic 拆分托管 Agent 执行环境的文章](https://www.anthropic.com/research/managed-agents)，我记住的是会话可以留在执行环境之外。为了看清失败后还能保留什么，我让 Python 管输入和结果，每次计算单独创建一个 Wasmtime Store。

模块是自己写死的 WebAssembly 循环。没有导入宿主函数，不读文件，也不连数据库。循环每走一行，累计值加二。这个算法很笨，直接乘二就行。特意绕这一圈，是想让工作量跟着行数增长。

## 一次把预算用光

```python
config = wasm.Config()
config.consume_fuel = True
engine = wasm.Engine(config)
store = wasm.Store(engine)
store.set_fuel(500)
```

| 行数 | 初始 fuel | 返回值 | 剩余 |
|---:|---:|---|---:|
| 8 | 500 | 16 | 399 |
| 80 | 500 | 中断 | 0 |
| 80 | 2000 | 160 | 1035 |
| 8 | 500 | 16 | 399 |

拿两次成功结果算一下。输入多了 72 行，消耗从 101 增加到 965，差 864。平均每多一行，多用 12 格。就这段循环而言，按固定开销 5 格估算，500 格能容下 41 行。我又补了两个输入。**41 行返回 82，余 3 格。42 行中断，余 0 格。**

[Wasmtime 的中断说明](https://docs.wasmtime.dev/examples-interrupting-wasm.html)区分了按执行消耗计数和按时间打断。这里的 fuel 不能换算成毫秒，更不能拿 12 格做别的脚本的报价。编译、宿主侧准备输入、保存结果都另有开销。

## 停下来以后，表格里该填什么

对账表上，合计为零、没查到流水、计算没完成，是三种不同的情况。我会给数量留空，在旁边标“本次计算超出预算”，保留筛选条件和输入批次号。重试时先问能不能按活动拆小批，再决定要不要加预算。

最后又跑一次八行，是想确认上一份任务把预算耗尽后，下一份仍有自己的 500 格。把预算跟着任务走，排查时也能说清是哪一批没有算完。

*12 月 18 日补测，Wasmtime 38.0.0。只验证固定模块的计算预算。运行外部代码还需要单独处理内存、时限和宿主资源访问。*
