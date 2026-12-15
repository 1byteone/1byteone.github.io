---
title: "专业能力矩阵"
summary: "从商城库存同步与农业知识检索出发，说明 Java 后端与 AI 应用开发中的工程取舍和验证方法。"
date: 2026-01-05
type: docs
---

# 专业能力矩阵

## 🎯 岗位目标：Java后端 / AI应用开发工程师

### 核心能力对标

<table>
  <thead>
    <tr>
      <th>能力层级</th>
      <th>核心能力</th>
      <th>项目实践</th>
      <th>掌握程度</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>P0 核心</strong></td>
      <td>Java微服务架构</td>
      <td>分布式微云商城</td>
      <td>⭐⭐⭐⭐⭐</td>
    </tr>
    <tr>
      <td><strong>P0 核心</strong></td>
      <td>AI应用开发（RAG/Agent）</td>
      <td>Agri-QA-Assistant</td>
      <td>⭐⭐⭐⭐⭐</td>
    </tr>
    <tr>
      <td><strong>P1 重要</strong></td>
      <td>数据库设计与优化</td>
      <td>MySQL + Elasticsearch</td>
      <td>⭐⭐⭐⭐</td>
    </tr>
    <tr>
      <td><strong>P1 重要</strong></td>
      <td>分布式系统设计</td>
      <td>Seata + RocketMQ</td>
      <td>⭐⭐⭐⭐</td>
    </tr>
    <tr>
      <td><strong>P2 加分</strong></td>
      <td>前端开发</td>
      <td>Next.js + React</td>
      <td>⭐⭐⭐</td>
    </tr>
    <tr>
      <td><strong>P2 加分</strong></td>
      <td>DevOps与部署</td>
      <td>Docker + Nacos</td>
      <td>⭐⭐⭐⭐</td>
    </tr>
  </tbody>
</table>

---

## 🏗️ 技术能力图谱

### 1. Java微服务技术栈

```
Spring Boot 3.3.2
    ↓
Spring Cloud Alibaba
    ↓
┌─────────────────────────────────────┐
│  Nacos (服务发现/配置中心)           │
│  Gateway (统一网关/鉴权/限流)        │
│  Sentinel (熔断/降级/限流)           │
│  Seata (分布式事务)                  │
│  OpenFeign (远程调用)               │
└─────────────────────────────────────┘
    ↓
MyBatis-Plus (ORM)
    ↓
MySQL + Redis + Elasticsearch
```

### 2. AI应用开发技术栈

```
Python 3.10+
    ↓
┌─────────────────────────────────────┐
│  LangChain (智能体编排)              │
│  LangGraph (目标导向型路由)          │
│  FastAPI (异步Web框架)               │
│  ChromaDB (向量存储)                 │
└─────────────────────────────────────┘
    ↓
RAG Pipeline
    ↓
┌─────────────────────────────────────┤
│  文档预处理 → 向量化 → 检索 → 生成  │
│  多轮记忆 → 证据溯源 → 幻觉控制     │
└─────────────────────────────────────┘
```

---

## 📊 项目与能力映射

### 分布式微云商城

用两条扣减消息复查[秒杀库存同步](/projects/ecommerce-rag-search/)。当后发的消息先到，条件更新会跳过它。检查库存流水才能发现这次扣减仍待处理。

| 能力域 | 具体实现 | 复核方法 |
|---|---|---|
| 消息去重 | Redis 按事务编号设置短期键 | 在有效期内重复投递同一条消息，核对流水数 |
| 库存同步 | RocketMQ 消费与 MySQL 条件更新 | 调换两条消息的顺序，比较库存前值和流水状态 |
| 异常恢复 | 缓存与数据库的写入时序 | 模拟事务回滚，检查重试会不会被旧键挡住 |

### Agri-QA-Assistant

[农业知识问答案例](/projects/agricultural-qa-agent/)从一张作物诊断表单开始。检索测试可以验证哪些段落被选中，回答质量还需要单独评估。

| 能力域 | 具体实现 | 复核方法 |
|---|---|---|
| 问题路由 | 识别作物、症状和地区线索 | 比较单一和混合意图的用例 |
| 检索融合 | 按排名融合候选段落 | 调整权重，观察同一段落在两个列表中的得分 |
| 上下文恢复 | 从子块回到父文档 | 核对命中段落前后的条件和限制 |

---

## 🚀 职业发展路径

### 短期目标（0-1年）
- ✅ 完成Java微服务项目
- ✅ 完成AI应用开发项目
- 🎯 进入Java后端/AI应用开发岗位

### 中期目标（1-3年）
- 深入分布式系统设计
- 掌握云原生架构
- 成为技术骨干

### 长期目标（3-5年）
- 架构师/技术专家
- 技术团队管理
- 行业解决方案

---

## 💼 求职优势

### 1. 技术深度
- Java微服务全栈能力
- AI应用开发实战经验
- 分布式系统设计能力

### 2. 项目质量
- 企业级项目架构
- 完整技术文档
- 可复核的源码和检索测试

### 3. 学习能力
- 快速掌握新技术
- 主动解决技术难题
- 持续输出技术文章

---

## 📞 联系方式

- **GitHub**: [1byteone](https://github.com/1byteone)
- **邮箱**: yjs_0831@qq.com
- **求职意向**: Java后端 / AI应用开发工程师
- **到岗时间**: 2026年9月可实习，2027年6月全职

---

**专业能力矩阵已建立，欢迎交流合作！** 🎉

## 🧭 16 技术栈专业 Goal 总览

> **总 Goal：** 在 2026 年内完成一条“Java 后端 + AI 应用 + 分布式工程”的可验收能力链：每项技术都要做到 **能解释架构、能写最小实现、能处理故障、能用项目验收**，而不是只停留在 API 记忆。

主页的 16 张技术栈卡片已经接入学习详情页： [进入 16 项学习路线](/tech-stack/)。每个详情页都包含配套架构图、教程入口、学习速览、路线大纲、练习与完成定义。

### 学习优先级与顺序

| 阶段 | 技术栈 | 阶段性 Goal | 验收标准 |
|---|---|---|---|
| **P0 核心路线** | [Java](/tech-stack/java/)、[Spring Boot](/tech-stack/spring-boot/)、[Python](/tech-stack/python/)、[LangChain](/tech-stack/langchain/)、[RAG](/tech-stack/rag/)、[OpenAI](/tech-stack/openai/) | 打通后端服务与 AI 应用闭环 | 完成一个带测试、日志、错误处理、证据引用的 AI 服务，并能解释关键架构取舍 |
| **P1 工程深化** | [MySQL](/tech-stack/mysql/)、[Redis](/tech-stack/redis/)、[FastAPI](/tech-stack/fastapi/)、[Elasticsearch](/tech-stack/elasticsearch/)、[RocketMQ](/tech-stack/rocketmq/) | 把 Demo 提升为可承压、可检索、最终一致的工程系统 | 用执行计划、压测、消息重放和故障演练证明性能、一致性与可恢复性 |
| **P2 交付工具** | [Docker](/tech-stack/docker/)、[Git](/tech-stack/git/)、[Linux](/tech-stack/linux/)、[Conda](/tech-stack/conda/)、[Jupyter](/tech-stack/jupyter/) | 让开发、实验、部署和协作可复现 | 新环境一条命令启动；提交可审计；服务可监控；实验可重跑 |

### 16 项完成定义

- **Java / Spring Boot：** 能从领域建模到 REST 服务、测试与健康检查，说明并发、事务和配置边界。
- **Python / FastAPI：** 能实现类型安全的异步 API，处理取消、超时、上游失败与流式断连。
- **LangChain / OpenAI：** 能用结构化输出和工具调用构建可替换、可评测的模型链路，并控制密钥、成本和重试。
- **RAG / Elasticsearch：** 能完成索引、召回、重排、引用与拒答，拥有 Recall@K、命中率、延迟等基线。
- **MySQL / Redis：** 能解释索引、MVCC、锁、缓存一致性和热点保护，并通过并发测试验证。
- **RocketMQ：** 能实现幂等消费、重试、死信、积压告警与业务补偿，支持安全重放。
- **Docker / Linux：** 能以最小权限和健康检查部署服务，使用进程、网络、日志、资源四层定位故障。
- **Git / Conda / Jupyter：** 能让代码、依赖和实验可审计、可复现、可交接。

### 阶段性验收节奏

1. **每周：** 选一个技术栈详情页，读懂配套图，完成一个最小 Demo，并记录一个失败案例。
2. **每两周：** 将两个以上技术栈连成可运行链路，例如 Spring Boot + MySQL + Redis，或 FastAPI + RAG + OpenAI。
3. **每月：** 进行一次故障演练和复盘：超时、限流、空结果、重复消息、缓存失效、容器重启至少覆盖一项。
4. **阶段完成：** 输出代码、README、架构图、测试报告和指标对比；只有满足“能解释、能实现、能验证、能恢复”才标记完成。

### 推荐项目验收路线

- **阶段一：** Java / Spring Boot + MySQL + Redis，完成分布式微云商城的订单、库存与搜索基础链路。
- **阶段二：** Python / FastAPI + OpenAI + LangChain + RAG，完成 Agri-QA-Assistant 的知识库问答闭环。
- **阶段三：** RocketMQ + Elasticsearch + Docker + Linux，把两个项目补齐异步解耦、混合检索、容器部署与故障恢复。
- **阶段四：** Git + Conda + Jupyter 固化交付、依赖和实验规范，形成可展示的作品集与技术文章。
