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

## 范围

本次统一的是 blog 文章。AI Lab 自有研究条目、首页精选、项目案例、语义检索离线评测集仍有各自的数据和筛选规则。新文章进入普通文章目录时不会自动成为专题精选或评测样本。后续接入项目案例可以使用同样的目录、身份和发布校验规则，并保留技术栈、证据链接、角色和周期字段。
