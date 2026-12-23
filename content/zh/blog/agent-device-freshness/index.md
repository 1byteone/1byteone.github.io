---
title: "设备的「最新状态」，拼起来可能差了一分钟"
summary: "在智颐的设备数据链路里放进三条合成消息，用 Java 跑完六种顺序。即使每个字段都取对了，也不能给整张卡片盖一个时间戳。"
tags: ["Agent 架构笔记", "Java", "事件时间", "智颐护理"]
date: "2026-10-08"
authors: ["me"]
listing_image: "images/studio-dd67c1b7d2ea4b9135039187b4410fdb.webp"
cover_alt: "同一台设备的两张记录单分别显示信号采于 10:01、电量采于 10:02"
agent_chapter: tools
agent_order: 50
agent_lab: device-freshness
agent_project: zznursing
---

如果设备查询助手回答“10 点 02 分，电量 70，信号 9”，你会觉得这两个数是在同一刻读到的吗？

我会。所以我给自己出了一道反过来的题。让助手拿到的两个数字都正确，看看它还能把哪件事说错。

## 同一个设备，两个服务项

在智颐做设备同步时，上报消息落库是我关心的主线。后来把这条链路当作 Agent 的查询来源再读一遍，我先去找了缓存那一行。

![智颐设备接入时序图，展示消息进入线程池后如何遍历服务和属性并批量入库](images/studio-8c304c853c8bbfe12c7aa8f2bd791028.png)

*项目原有的设备接入设计图。重点看第三段的两层遍历。缓存写入顺序以服务实现为准。*

[DeviceDataServiceImpl](https://github.com/1byteone/zznursing/blob/141105adeb98827086fa6ef709247f47ba56ef55/zzyl-nursing-platform/src/main/java/com/zzyl/nursing/service/impl/DeviceDataServiceImpl.java#L162-L200) 遍历服务项，每个服务项的属性各生成一行历史记录。批量保存之后，代码把这一组属性写入 Redis 哈希，字段名用设备编号。下个服务项还用这个编号，前一组就可能被盖掉。

我把情况缩小到虚拟设备 D7。电量和信号两个服务都把自己的属性叫 `value`，这样还能顺手检查键里有没有漏掉服务名。

- 10 点整，电量 71。
- 10 点 01 分，信号 9。
- 10 点 02 分，电量 70。

## 六种到达顺序，一次跑完

我用 Java 的 `record` 表示事件，把三条消息全排列。验收条件是两个服务的值都在，电量等于 70，信号等于 9。只看集合大小，会把旧电量也算进去。

| 缓存写法 | 通过 |
|---|---:|
| 按设备整组覆盖 | 0 / 6 |
| 分属性，后到覆盖 | 3 / 6 |
| 分属性，按采集时间 | 6 / 6 |

表中的“分属性”用设备、服务、属性三项一起做键。第二行刚好对了一半。信号消息插在哪里都没关系，只要旧电量晚到，新值就被改回 71。第三行用 `Map.merge` 选择采集时间较晚的事件。同一时刻出现两个不同值时，我让测试抛出冲突，留给上游序列号或人工排查。

```java
record Key(String device,
           String service,
           String property) {}
record Event(Key key, Instant time,
             int value) {}

byEvent.merge(event.key(), event,
              DeviceCheck::latest);
```

## 六次都对，我还是改了回答

[Anthropic 的工具执行案例](https://www.anthropic.com/engineering/code-execution-with-mcp)提到，结果可以先在代码里筛选，再交给模型。我愿意让查询工具先挑出两行，但要把各自的采集时刻带回来。比较新旧时用统一时间，展示时再换到当地时区。

于是第一句话可以改成“电量 70，采于 10 点 02 分。信号 9，采于 10 点 01 分”。如果用户问的是“同一时刻的两个数”，现有三条消息根本凑不出答案。

最后还有一个落地细节。Java 单线程里比较完就写很省心，多个消费者同时更新 Redis 时，比较和写入得放在同一个原子操作里。否则表格里最后那行数字会给人虚假的把握。

*2026 年 12 月 18 日用 JDK 21.0.6 复跑。实验只模拟缓存更新语义，没有连接设备、Redis 或使用住户数据。*
