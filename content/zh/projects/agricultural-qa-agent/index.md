---
title: "农业知识问答系统"
date: 2026-03-20
summary: "CropWise 用 LangGraph 和 RAG 处理田间问题，从作物线索判断检索路径，再把命中的段落放回原文。"
tags:
  - AI
  - RAG
  - Python
  - LangGraph
  - Next.js
tech_stack:
  - Python 3.10+
  - Next.js 14
  - FastAPI
  - LangGraph
  - ChromaDB
  - SQLite
  - Tailwind CSS
links:
  - type: github
    url: https://github.com/1byteone/agri-qa-assistant
    label: 查看代码
featured: true
article_form: case-study
listing_image: images/crop-diagnosis.webp
status: "检索原型"
role: "独立开发者"
duration: "2个月"
team_size: 1
highlights:
  - "问题路由与查询改写"
  - "按名次融合候选段落"
  - "父文档上下文恢复"
---

“水稻稻飞虱怎么防治”和“明天会下雨吗”都可能来自同一块稻田。前者需要查专业资料，后者需要当天的天气数据。我独立开发 CropWise 时，先把**选择证据来源**从生成回答的步骤里拆了出来。

[换三种问法，看路由走向哪里 →](../../portfolio/#agricultural-qa-agent)

## 先收集能改变检索结果的线索

{{< rich-image src="images/crop-diagnosis.webp" alt="CropWise 作物诊断表单，输入作物、地区、生育期、症状部位和近期天气" caption="本机运行公开版 Next.js 前端的作物诊断页。画面为提交前的表单，未连接模型或提交农户数据。" >}}

[表单源码](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/frontend/app/crop-diagnosis/page.tsx)把地点、生育期和症状分开。用户可以先补上“分蘖期”“下部叶片”等信息，检索时就有更具体的限定条件。

## 三处会改变候选证据的决定

| 决定 | 实现 | 代价 |
|---|---|---|
| 先查资料还是调工具 | [查询路由](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/query_router.py)区分直接检索、拆分检索、工具优先和通用问题 | 同时提及天气和病虫害时，要用回归用例固定优先级 |
| 多个列表如何合并 | [RRF](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/rrf_fusion.py)按名次加权，优先用内容哈希去重 | 原始分数的差距不会直接体现在排名里 |
| 给模型多大范围的原文 | [父子分块](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/parent_child.py)用小段定位，再取回较长上下文 | 上下文更完整，也会占用更多输入空间 |

假设两个列表等权，同一段分别排第一、第二，融合得分是 `0.5/61 + 0.5/62`。只在一路排第一的段落得到 `0.5/61`。这是排序示例，分数不能表示答案正确的概率。

## 复现检索测试

取[公开仓库](https://github.com/1byteone/agri-qa-assistant)的 `30b9d37` 版本，在装有 pytest 和 LangChain 文档分块依赖的 Python 环境里运行以下命令。

```bash
cd backend
python -m pytest -q retrieval
```

本地运行通过 **46 项测试**，覆盖路由、查询改写、排序融合和父子分块。可以先读[混合意图用例](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/test_query_router.py)。这组测试没有调用生成模型，回答质量还要用独立标注的问题和引用逐条评估。
