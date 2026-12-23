# 公共内容维护指南

在[中文目录](https://1byteone.github.io/library/)或[英文目录](https://1byteone.github.io/en/library/)浏览已发布内容。个人档案首页可点「内容目录」，带主题切换菜单的页面也提供同名入口。目录搜索在浏览器本地完成，可组合多个词，例如输入 `FastAPI LangGraph`。禁用脚本后分区和正文链接仍可用。

## 编辑入口

运行 `npm run studio` 打开[本机内容工作室](content-studio.md)。中文区还可维护 Agent 专题与实战实验。文章、项目和实验按语言编写，资源、Demo、个人资料和导航用双语表单。下表列出工作室会更新的源文件，方便检查 Git 变更。

| 要更新的内容 | 唯一编辑入口 | 发布行为 |
| --- | --- | --- |
| 文章 | `content/{zh,en}/blog/<slug>/index.md` | 进入目录与主题文章列表。见[写作说明](shared-journal.md)。 |
| Agent 笔记编排 | `content/zh/blog/agent-*/index.md` | 学习路线、实验与案例关联随文章发布，检索语料取自公开正文。 |
| 学习路线 | `data/agent_roadmap.yaml` | 调整章节顺序、问题和练习。 |
| 实战实验 | `data/agent_lab.yaml` | 调整已注册实验的展示内容和所属章节。 |
| 项目 | `content/{zh,en}/projects/<slug>/index.md` | 进入项目目录和个人档案首页。各主题的项目详情可直接切换。 |
| 实验、研究、评测 | `content/{zh,en}/ai-lab/{experiments,research,benchmarks}/` | 目录指向同语言的 AI Lab 正文。实验状态与是否发布分别管理。 |
| 交互 Demo | `data/demos.yaml` | 主题注册 ID 加站内相对目标，按语言生成入口，例如 `?mode=agent#lab`。 |
| 工具与资源 | `data/resources.yaml` | 共用双语资源条目，目录、Alxian 和 BlogGPT 资源页同步更新。 |
| 公开资料 | `data/site.yaml` 的 `site.identity` | 姓名、职业、简介、所在地、技能、GitHub 和公开邮箱。目录仅导出指定字段。 |
| 导航 | `data/site.yaml` 的 `site.navigation` | 调整公共目录的五个分区顺序和双语名称。键保持不变，避免破坏已有锚点。 |

Markdown 用相同目录名关联两种语言。翻译键默认来自路径，必要时在两个文件中设置相同的唯一 `translationKey`。更改已发布路径时须考虑旧链接和独立站路由。Hugo 按构建时间过滤草稿、未来发布和过期页面。定时稿到期后仍需触发构建。资源和 Demo 使用稳定的英文 ID，可用 `draft: true` 暂不发布。

## 写一次，各主题怎样显示

1. 在对应语言的目录新增文章或项目，提交到主线并等待 Pages 构建。文章使用发布日期排序。项目设置 `featured: true` 后会进入精选候选，未标记任何精选项目时展示近期项目。
2. 大多数首页可从主题菜单查看最近 3 篇文章和最多 2 个精选项目。Emil 使用「更新」按钮，Matthew Trent 放在「博客与写作」内，Termfolio 直接展示在首页。中文 Termfolio 还保留第 4 张近期文章卡片。主题原有的专题和作品编排仍可单独维护。
3. 仅发布中文文章或项目时，英文目录底部出现「Available in Chinese only」并链接到当前主题的中文原文，英文内容清单的数量保持不变。仅发布英文时同理。补齐译文并重新构建后，条目自动移入对应语言的正常列表。站点不会自动生成译文。
4. 目录搜索后可点击分区，再通过主题菜单或主题中心切换。关键词和分区写在链接的 `#` 后面，例如 [在项目区查找 FastAPI 和 LangGraph](https://1byteone.github.io/library/#q=FastAPI+LangGraph&section=projects)。分享链接时对方也能看到关键词。

## 新增项目

例如新建 `content/zh/projects/agent-memory/index.md`，素材放在同一目录。用真实数据替换示例，准备好后把草稿改为公开。

```markdown
---
title: "Agent 记忆系统"
date: 2026-12-16
draft: true
summary: "记录对话记忆的读写流程和过期策略。"
tech_stack: [Python, FastAPI, Redis]
tags: [Agent, Redis]
status: "原型"
role: "独立开发"
links: []
---

## 问题与验证

说明设计取舍、验证条件和已知限制。
```

公开源码与演示链接使用 `links` 下的 `type`、`url`、`label`，类型为 `github` 或 `demo`。只填写允许公开的地址。默认档案先显示 `data/lzw_archive.yaml` 指定的项目，再按日期列出新增项目。首页无需重复填写标题、摘要或技术栈。专题场景导语和排序可选。

## 新增实验和工具

实验可放在 `content/zh/ai-lab/experiments/memory-evaluation.md`。以下是一个尚未执行的实验计划，公开后仍显示「计划中」。

```markdown
---
title: "对话记忆评测计划"
date: 2026-12-16
draft: true
lab_category: experiments
status: planned
summary: "固定一组多轮问题，观察历史信息的召回情况。"
---

## 方法

记录数据来源、对照条件和评测指标。
```

`lab_category` 与目录名一致，必填。工程手记和专题仍在 AI Lab 自有栏目中。新内容不会自动入选各主题首页精选，也不会重算 Pixel Lab 离线语义评测。

资源在 `data/resources.yaml` 的 `items` 下追加，示例沿用现有 Hugo 条目的字段。实际添加时使用新的唯一 ID，避免重复。

```yaml
  - id: hugo
    title: Hugo
    title_en: Hugo
    type: 静态生成
    type_en: Static generator
    description: 生成静态网站。
    description_en: Build static websites.
    url: https://gohugo.io/
    category: tool
```

## 发布与校验

- 在主站执行 `hugo server -D` 可预览草稿和目录。合并到 main 后 Pages 构建中英文页面，独立预览需整套构建。
- 在仓库根目录执行 `python scripts/validation/check-content-publication.py`，需要 Hugo Extended 和 Python 的 `beautifulsoup4`。脚本复制内容与配置到临时目录，添加单语、跨路径译文、草稿、定时和过期样本，验证主站、像素世界和独立目录的原文入口。样本不会写入正式内容目录。
- Hugo 通过 `layouts/partials/hub/model.html` 生成静态目录和 [zh.json](https://1byteone.github.io/catalog/zh.json)、[en.json](https://1byteone.github.io/catalog/en.json)。清单版本为 1。项目和文章的 `path` 相对于当前主题的语言首页。实验与资源的 `url` 已指向对应的实际入口。旧 `/journal/` 清单继续供 Termfolio 使用。
- 18 个 Hugo 预览直接渲染。AI Lab、Matthew Trent、Termfolio 从 `reader-exports` 安装目录和项目详情。Termfolio 静态构建用 `TERMFOLIO_CATALOG` 读取公开资料，独立开发保留本地默认值。独立首页、专属导航和历史镜像文案仍由各自模板维护。
- 主题中心只接受当前语言已发布的文章、项目详情和目录路径。可用[同一项目换主题](https://1byteone.github.io/theme-center/?read=projects/agricultural-qa-agent/)测试。阅读位置和筛选参数见[跨主题阅读](shared-journal.md#跨主题阅读)。
- 完整构建后运行 `python scripts/verify-theme-pages.py` 和 `python scripts/validation/check-journal.py`。前者检查清单、主题路由与资源链接，后者使用 Chrome 测试搜索、键盘、触屏、项目切换与像素实验。外部资源站点的可用性不由构建保证。
