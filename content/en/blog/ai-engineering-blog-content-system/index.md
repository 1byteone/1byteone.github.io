---
title: "A rich media publishing system for an AI engineering blog"
date: 2026-11-05
summary: "Keep engineering evidence in Markdown and reuse code, diagrams, tables, terminal transcripts and image galleries across Hugo themes."
tags:
  - AI Engineering
  - Technical Writing
  - Rich Media
  - Hugo
  - RAG
authors:
  - me
featured: false
article_form: architecture
content_features:
  - code
  - diagram
  - table
  - gallery
  - terminal
render_profile: rich
---

A retrieval pipeline needs an architecture diagram. An agent trace needs a sequence of calls. A model evaluation needs data readers can compare, and a deployment incident needs the commands and logs that explained it. Even an interactive demo should make sense to someone reading a static copy of the article.

The publishing system follows one rule. **Keep the facts in one place, let each theme handle presentation, and provide a static version of every complex interaction.**

## Choose the evidence an article needs

An engineering post can combine eight kinds of material.

| Material | What it explains | Static presentation |
|---|---|---|
| Code | Implementation, key calls and refactoring | Syntax highlighting, line numbers, copy controls and change notes |
| Charts | Latency, recall and model comparisons | An image or a table readers can inspect |
| Tables | Parameters, alternatives and limits | GitHub Flavored Markdown with horizontal scrolling on narrow screens |
| Architecture diagrams | Retrieval, agents and service boundaries | Mermaid source and a PNG or SVG fallback |
| Galleries | Interfaces, experiment screenshots and references | A page bundle, captions and a lightbox |
| Interactive components | Adjustable parameters and workflows | A separate demo with a screenshot |
| Terminal transcripts | Deployment, testing and diagnosis | Commands, output and exit status |
| Video | A complete workflow or screen recording | A poster, source and accessible text description |

The article declares its capabilities through `article_form`, `content_features` and `render_profile`. A theme can use those fields to choose a layout. A short Markdown note can omit them.

## Separate content, rendering and themes

1. **Content** includes Markdown, front matter, code and data files. This is where the engineering facts live.
2. **Rendering** uses Markdown render hooks, shortcodes and optional browser enhancements to turn semantic blocks into HTML.
3. **Themes** set typography, color, density and motion for terminal, editorial, paper, research or cyberpunk layouts.

Keep theme-specific CSS out of the article. An `architecture` post can look like a log in a terminal theme, a long illustrated feature in an editorial theme or an annotated figure in a research theme. All three share the evidence, sources and fallback for readers who disable JavaScript.

{{< diagram src="images/content-architecture.svg" alt="Markdown and source data become semantic blocks. Terminal and editorial layouts render the same static page with optional interactions." caption="The original diagram uses Chinese labels. Content supplies the facts, the renderer builds semantic blocks and each theme arranges them for reading." >}}
flowchart LR
  A[Markdown + Front Matter] --> B[Semantic blocks]
  B --> C[Code / Charts / Tables / Images / Terminal]
  C --> D[Theme]
  D --> E[Static page]
  C --> F[Optional interactions]
  F --> E
{{< /diagram >}}

## Match the structure to the engineering question

| Article type | Suggested sequence | Useful blocks |
|---|---|---|
| Explanation | Context → principle → architecture → code → conclusion | `diagram`, `code`, `table` |
| Hands-on tutorial | Need → tool choice → steps → verification → troubleshooting | `code`, `terminal`, `table` |
| Architecture | Boundaries → components → data flow → failure paths → trade-offs | `diagram`, `code-diff`, `table` |
| Source walkthrough | Project → call chain → key implementation → adaptation | `code`, `code-diff` |
| Performance analysis | Dataset → metrics → experiment → comparison → limits | `chart`, `table` |
| Retrospective | Context → goal → approach → results → lessons | `gallery`, `diagram`, `table` |
| Runbook | Environment → commands → logs → rollback → prevention | `terminal`, `code` |
| AI experiment | Hypothesis → variables → method → results → reproduction | `chart`, `table`, `demo` |

For a RAG walkthrough, draw ingestion, embedding, retrieval and generation. Show the retrieval interface in code and place the evaluation command in a terminal block. Three themes can present that same article without maintaining three copies.

The Python fragment expects a vector store with a `similarity_search` method. The transcript uses synthetic data.

```python {title="retrieval.py"}
def retrieve(query: str, vector_store, top_k: int = 5):
    """Return candidate passages. Production also needs access and source checks."""
    return vector_store.similarity_search(query, k=top_k)
```

{{< terminal title="Retrieval evaluation with synthetic data" shell="bash" status="0" >}}
$ python evaluate_retrieval.py --top-k 5
queries=20
retrieved_chunks=100
citation_coverage=0.90
{{< /terminal >}}

## Introduce components in stages

| Stage | Priority | Tools | Fallback |
|---|---|---|---|
| P0 | Code, images, tables, diagrams and transcripts | Hugo render hooks, Mermaid and semantic shortcodes | Markdown, images and fenced code |
| P1 | Charts, diffs, galleries and optional demos | ECharts, a diff viewer and a lightbox | Static plots, paired snippets and written steps |
| P2 | In-browser runtimes and scroll-driven explanations | Sandpack, React Flow and GSAP | Screenshots, source code and data tables |

Fumadocs, Nextra, Docusaurus, Astro Starlight and VitePress offer useful ideas for organizing documentation. In this Hugo repository, defining reusable blocks, asset paths and fallbacks first keeps migration costs down and lets authors keep publishing ordinary articles.

## Reference material and local images

The images below live in the original page bundle’s `images/` directory. Themes with a lightbox can open them at full size. The [source manifest](/blog/ai-engineering-blog-content-system/images/source-manifest.yaml) records the original pages, proxy URLs and capture results. The repository also contains notes in `images/SOURCES.md`.

### Code, charts and interactive tools

{{< rich-image src="images/code-hike.jpg" alt="Code Hike example with an annotated source listing" caption="Code Hike pairs a scrolling explanation with code." >}}

{{< rich-image src="images/sandpack.jpg" alt="Sandpack code editor running in a browser" caption="Sandpack lets readers edit and preview code in the browser." >}}

{{< rich-image src="images/shiki.jpg" alt="A syntax highlighting example from Shiki" caption="Shiki provides syntax highlighting familiar to VS Code users." >}}

{{< rich-image src="images/mermaid.jpg" alt="Example architecture diagram from Mermaid" caption="Mermaid describes flowcharts, sequence diagrams and architecture." >}}

{{< rich-image src="images/react-flow.jpg" alt="Connected workflow nodes in React Flow" caption="React Flow can represent an agent workflow as interactive nodes." >}}

{{< rich-image src="images/observable-plot.jpg" alt="Data visualization from Observable Plot" caption="Observable Plot can show model evaluations and explain data." >}}

### Editorial references

{{< rich-image src="images/refero.jpg" alt="Product interface examples from Refero" caption="Refero provides examples of interface composition and layout." >}}

{{< rich-image src="images/anthropic.jpg" alt="Research article layout from Anthropic" caption="Anthropic Research pairs long articles with editorial illustrations." >}}

{{< rich-image src="images/rag-use-cases.jpg" alt="Retrieval-augmented generation pipeline" caption="A RAG pipeline from ingestion through retrieval to generation." >}}

The proxies for Vercel Blog and Linear Blog returned HTTP 400 or timed out during capture. Both entries remain in the manifest. The gallery can include them once a stable original or a traceable replacement is available.

## Checks before publication

- Match `article_form` to the structure of the article.
- List the actual semantic blocks in `content_features`.
- Record alternative text, a caption, a source and the license status of each image.
- Document the version, source and static fallback of every external demo.
- State the language and dependencies of each code example and whether it runs as written.
- Read the article as ordinary Markdown with theme enhancements disabled.
- Remove tokens, cookies, unknown scripts, inline event handlers and temporary internal links.

These conventions let several themes present the same engineering evidence while preserving the reading rhythm of each design.

> Verify links, maintenance status and licenses before integrating a project. These screenshots document technical and layout research. They imply no endorsement.
