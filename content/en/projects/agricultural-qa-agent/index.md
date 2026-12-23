---
title: "Agri-QA-Assistant"
date: 2026-03-20
summary: "CropWise routes field questions, combines ranked passages with RAG and recovers the context around a match."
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
    label: Source code
featured: true
article_form: case-study
listing_image: images/crop-diagnosis.webp
status: "Retrieval prototype"
role: "Solo Developer"
duration: "2 months"
team_size: 1
highlights:
  - "Query routing and rewriting"
  - "Rank fusion"
  - "Parent document recovery"
---

“How do I manage rice planthoppers?” and “Will it rain tomorrow?” can come from the same field. The first question needs crop references. The second needs current weather data. As the sole developer of CropWise, I separated **choosing a source of evidence** from writing the answer.

[Compare three routing decisions →](../../portfolio/#agricultural-qa-agent)

## Collect details that change the search

{{< rich-image src="images/crop-diagnosis.webp" alt="CropWise form for crop variety, location, growth stage, symptoms and recent weather" caption="The public Next.js frontend running locally, before submission. No model connection or grower data was used." >}}

The [diagnosis form](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/frontend/app/crop-diagnosis/page.tsx) separates location, growth stage and symptoms. Details such as “tillering” and “lower leaves” can narrow the search before retrieval begins.

## Three decisions that change the evidence

| Decision | Implementation | Trade-off |
|---|---|---|
| Search or call a tool? | The [router](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/query_router.py) distinguishes direct retrieval, decomposition, tools and general questions. | Mixed weather and pest queries need explicit precedence tests. |
| How should lists combine? | [RRF](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/rrf_fusion.py) weights ranks and prefers a content hash for deduplication. | Gaps between raw scores disappear. |
| How much context should the model see? | The [parent index](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/parent_child.py) locates a short match and restores its longer passage. | More context consumes more input space. |

With equal weights, a passage ranked first and second in two lists scores `0.5/61 + 0.5/62`. A passage ranking first in only one list gets `0.5/61`. These numbers describe ordering. They say nothing about the probability of a correct answer.

## Reproduce the retrieval tests

Check out revision `30b9d37` of the [public repository](https://github.com/1byteone/agri-qa-assistant) in a Python environment with pytest and the LangChain text splitting dependencies.

```bash
cd backend
python -m pytest -q retrieval
```

The local run passed **46 tests** covering routing, query rewriting, rank fusion and parent recovery. Start with the [mixed-intent cases](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/test_query_router.py). The suite does not call a generative model. Answer quality needs a separately annotated set of questions and citations.
