# 给 21 套主题发布一篇文章

主站的中文文章放在 `content/zh/blog/<slug>/index.md`，英文译文放在 `content/en/blog/<slug>/index.md`。同一篇文章的不同语言用相同的目录名，建议使用小写英文、数字和连字符。图片与正文放在同一目录下。各主题无需另建文章副本。

## 写作与发布

以 `content/zh/blog/rag-evaluation/index.md` 为例。以下是可先在本地预览的草稿。

```markdown
---
title: "怎样判断检索质量提高了"
date: 2026-12-16
summary: "用固定问题和证据集对比两次检索结果。"
tags: ["RAG", "评测"]
draft: true
---

## 评测问题

在这里写正文。
```

1. 用 `hugo server -D` 阅读草稿。已有文章可参考 `content/zh/blog/ai-engineering-blog-content-system/index.md` 的图集、终端和图表写法。
2. 准备发布时将 `draft` 改成 `false`。时间由 Hugo 的发布规则决定。未来时间的文章需要在日期到达后重新构建。需要精选时设置 `picked: true`。
3. 合并到 main 后，Pages 生成各主题的静态正文和索引。默认主题为个人档案。读者从正文打开主题菜单或主题中心，可以换主题继续阅读。只有主动设置默认才会改变浏览器偏好。
4. 同一篇译文需要独立撰写。修改已发布的 slug 时，保留旧 URL 的 Hugo aliases，并同步考虑独立站的旧链接。需要跨目录保持身份时在各语言 front matter 设置相同且唯一的 `translationKey`，路由仍以各语言的实际发布路径为准。

## Agent 工程专题

[专题页](https://1byteone.github.io/agent-roadmap/)只收录中文博客中以 `agent-` 开头的公开文章。目录名请与发布路径保持一致。新增笔记时，照常在内容工作室写一篇文章，发布后就能在专题的「新笔记」里找到它。标题、标签、封面和正文继续由文章本身提供。

要安排阅读顺序，把文章目录名加到 [data/agent_roadmap.yaml](../../data/agent_roadmap.yaml) 对应方向的 `notes` 列表。每篇只放一次。Hugo 会拒绝重复项，对未发布条目发出警告并跳过。各方向的引导问题、练习和顺序也在这份配置里。编辑这里的文字不需要重算检索向量。

七个方向都可以直接分享，例如 [工具调用](https://1byteone.github.io/agent-roadmap/#tools)。路线和检索条件留在网址片段里，换主题时一起带过去。英文目录链接到相同主题的中文专题。关闭脚本仍能用锚点阅读全部章节。

专题主图 `static/media/agent-roadmap/coastal-rail.webp` 于 2026-12-19 用内置 ImageGen 为本站生成。以海岸列车、道岔、信号站和灯塔表现学习路线，原始 PNG 经 FFmpeg 保留 1672 × 941 尺寸转换为 WebP。文章缩略图由 Hugo 根据每篇自己的封面生成。

## 跨主题阅读

- 打开[文章列表](https://1byteone.github.io/blog/)，用标题或标签检索，可以组合多个关键词。每页 7 篇。通过主题菜单或主题中心切换时，保留关键词、标签和页码。例如 [RAG 筛选的第二页](https://1byteone.github.io/blog/?tag=RAG&page=2#q=RAG)。超出结果范围的页码会显示最后一页。
- 在正文中阅读时，点右下角「换主题续读」，在主题中心选择目标主题。目标页面根据相同的二、三级标题顺序和章节内相对位置定位。找不到对应章节时按全文比例恢复。图片、字体和布局会影响位置，手动操作即停止自动校正。
- 进度放在链接片段 `#resume=章节序号.章节进度.全文进度`，两个进度值都用千分比。关键词放在 `#q=` 中。站点不长期保存阅读记录，分享时可删去片段。需启用 JavaScript 才能恢复阅读状态。浏览器默认主题仅在主动设置时更改。
- 完整构建后执行 `python scripts/validation/check-reading-matrix.py --report matrix.json`。加 `--origin https://1byteone.github.io` 可验收线上页面。脚本用 Chrome 按注册表逐个检查双语首页链接、RAG 筛选结果和续读章节。全量检查跳过图片与音视频，带图片的交互流程由 `check-journal.py` 覆盖。

## 如何保持同步

| 层 | 数据与职责 |
| --- | --- |
| 内容 | Markdown 页面包和同目录素材是编辑入口。正文不写主题路径。 |
| 发布清单 | 根站构建按语言输出 `/journal/zh.json` 与 `/journal/en.json`。每项含 Hugo 翻译键、语言内路径、标题、日期和标签。默认翻译键来自内容路径。 |
| 主题呈现 | 18 套 Hugo 主题读取同一内容树。14 套共用七篇一页的目录逻辑，保留自己的页头和导航。其余四套保留原有独立目录。 |
| 独立入口 | AI Lab 与 Matthew Trent 的中英文阅读页、Termfolio 英文阅读页由 Hugo 在 `reader-exports` 暂存。Pages 在镜像和 Next.js 构建后安装这些页面，复用根站的图片。Termfolio 中文仍用 Next.js 读取相同的 Markdown，按清单过滤。 |
| 切换 | `data/theme_registry.yaml` 负责语言首页。读取当前文章的语言内相对路径，如 `blog/rag-evaluation/`，附加至目标首页。主题中心只接受已发布路径，未知参数回到普通主题预览。中文 Termfolio 从正文经主题中心切换。 |
| 检查 | 完整 Pages 构建后运行 `python scripts/verify-theme-pages.py` 和 `python scripts/validation/check-journal.py`。前者比对清单、静态分页和主题标识，后者需要 Playwright 与 Chrome，实测筛选、历史、切换、触屏、目录、复制和图集。 |

主题中心链接示例为 [切换主题阅读 RAG 基础管道](https://1byteone.github.io/theme-center/?read=blog/rag-basic-pipeline/)。读者端只跳转到已生成的页面。独立阅读页的完整联调需使用 Pages 构建产物，单独运行 Hugo 开发服务器仅提供 Hugo 原生页面。

## 正式站验收

确认 Pages 已发布目标版本后，在 [GitHub Actions 正式站验收页](https://github.com/1byteone/1byteone.github.io/actions/workflows/check-published.yml)选择 main，点击 Run workflow。这个手动流程只读取公开页面，检查双语文章与目录、主题预览图、跨主题续读、移动端菜单和镜像入口。可从运行结果页下载 `published-reading` 中的截图与 JSON 报告，保留 14 天。验收不会重新发布站点。

## 范围

文章发布清单继续服务既有阅读页。[公共内容中心](content-hub.md)复用同一份文章元数据，并提供项目、实验、资源和个人资料的统一目录。新文章不会自动成为专题精选或离线评测样本。
