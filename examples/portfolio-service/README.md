# 工程作品集 2.1 · Local replay

这是一组独立编写的最小复现。固定版本源码见 [作品集](https://1byteone.github.io/portfolio/)。
Synthetic records only. This standalone Spring Boot 3 service illustrates four decisions from the
[portfolio](https://1byteone.github.io/en/portfolio/). It contains no project runtime, private
application code, models, broker, Redis or resident records. Keep it on loopback.

## 本机运行 / Run

JDK 21 (set JAVA_HOME), Maven 3.9+, first build needs Maven Central or a populated local repository.
From the folder containing pom.xml run

```sh
mvn clean verify
java -jar target/portfolio-service-2.1.jar
```

浏览器打开 http://127.0.0.1:18211/ ，选择案例并运行。Ctrl+C 停止服务。每次请求单独回放，无需账户、数据库配置或 API Key。
Open the address above and choose a case. Each run starts fresh. Stop with Ctrl+C.

| POST · JSON | Input | What to inspect |
| --- | --- | --- |
| /api/rank | {"k":60} | Equal-weight RRF, A ranks 1/10, B ranks 3/4. Try k=1. No text retrieval or generation. |
| /api/stock | {"order":"BA"} | A requires 10, B requires 9. Each takes one. 1 applied, 2 conflict, skip duplicate. Up to eight A/B deliveries inside one logical window. |
| /api/device | {"order":"321"} | Permute 123. D7 battery 71 at 10:00, signal 9 at 10:01, battery 70 at 10:02. Compare last batch to the proposed per-property maximum event time. |

库存用 H2 条件更新和流水记录。本例在一个事务中执行整次回放，返回前清理该次隔离数据。原项目按单条消息开启事务。去重仅限本次请求，无法模拟跨请求的 Redis 过期。
H2 uses a single transaction per replay instead of one per delivery. A local set models
in-window deduplication. Each run owns one SKU and removes its fixture before commit.

写作案例在同一 UUID 下打开两条真实 SSE 连接。新连接注册后关闭旧连接，完成、超时和异常只清理匹配的实例。单击运行会在第二条连接收到 outline。没有生成文章或恢复私有任务。
Open GET /api/stream/{uuid} twice with the same UUID. Each emits ready. The old connection
closes after replacement. POST /api/notify/{uuid} once with an empty body. The new stream
receives progress and closes. With no subscriber the response is 409. Streams expire in
30 seconds. This demonstrates guarded removal, without persisting editorial state.

## 复测 / Measure

After a successful build run `python measure.py` with Python 3.10+ and the same JDK.
The script starts its own process on an ephemeral loopback port, then stops it. It reads
only test names and runtime metadata from Surefire. See target/evidence.json.

每组先预热 20 次，再串行执行 100 次。计时从客户端发起操作到读取并校验结果，含 JSON 解析。
Three JSON cases reuse an HTTP connection per series. The SSE case opens two fresh
connections per sample and reuses a separate control connection. It includes waiting
for both ready events, first EOF, POST and receipt validation on the replacement.
The client records milliseconds to four decimal places. Percentiles use nearest rank
over valid samples. A failed sample is null and makes the run fail. CPU load, JVM
warmup and loopback networking affect the results. These timings cannot predict live
capacity or model latency.
