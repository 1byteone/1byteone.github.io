# 1byteone 个人主页

这是 1byteone 的个人主页与 AI 工程作品集，基于 Hugo 构建，内容覆盖 AI 应用、RAG、智能体、Java 后端和技术学习记录。

## 主题开发和发布

GitHub Pages 只允许 `main` 部署。中英文首页默认展示个人档案。主题注册表位于 `data/theme_registry.yaml`，主题中心与切换器共享入口配置。AI 实验室使用 `/ai-lab/` 和 `/en/ai-lab/`，AI 产品工作室使用 `/themes/ai-product-studio/` 和对应的 `en/` 子目录。

从最新的 `main` 创建短期开发分支，在同一仓库维护主题，共享内容和资源。合并前验证中英文入口、主题切换、资源裁剪和已有偏好。旧分支按提交和文件树核对后归档。有未提交改动或独有工作的工作区继续保留。

## 公共内容管理

**[打开本机内容工作室](docs/delivery/content-studio.md)**。安装依赖后在仓库根目录运行 `npm run studio`，在浏览器里管理文章、项目、实验、资源、Demo、个人资料和公共目录导航。中文区还可调整 Agent 学习路线、阅读顺序、实战实验和关联项目。通过素材中心查找图片、设置封面或插入 GIF，通过发布历史比较版本并恢复为本机草稿。预览双语目录与正文，核对变更后按条目发布。

[维护指南](docs/delivery/content-hub.md)说明各类内容的数据源和主题同步范围。查看[内容目录](https://1byteone.github.io/library/)或[英文目录](https://1byteone.github.io/en/library/)。项目和文章详情可保留语言切换主题。

[Agent 实战实验室 5.0](https://1byteone.github.io/agent-lab/) 收录 23 个交互实验，关联 63 篇笔记。[笔记知识库](https://1byteone.github.io/agent-lab/#knowledge)支持 BM25、向量检索、RRF 融合和段落重排，可逐篇核对原文并评测 16 道题。固定题使用离线 BGE-M3 向量，自定义提问在浏览器中根据命中词估算向量。可选本机助手支持 Ollama 双模型评测与只读 MCP 调试。[维护说明](docs/delivery/agent-lab.md)包含索引重建、评测和连接步骤。

[工程作品集 2.1](https://1byteone.github.io/portfolio/) · [English](https://1byteone.github.io/en/portfolio/)。四个案例提供架构图、固定版本源码、情景和参数对照、测试与关联实验。[本机演示](examples/portfolio-service/README.md)包含 HTTP、SSE 和 H2 复现步骤。[设计与复测](docs/design/portfolio-21-reference-contract.md)记录了证据范围与更新方式。

## 文章发布

[一份 Markdown 发布到 21 套主题](docs/delivery/shared-journal.md) 包含草稿模板、双语目录和验收命令。发布后各主题首页同步近期文章与精选项目。读者可以带着搜索条件换主题，也可以在正文中点击「换主题续读」回到相同章节。仅发布一种语言的文章或项目在另一语言目录底部提供原文链接。

## 主要内容

- AI 与后端工程项目展示
- RAG、LangChain、OpenAI 和智能体实践
- Java、Spring Boot、Python、MySQL 等技术路线
- 中英文双语页面
- 响应式布局、深色模式和 GitHub Pages 部署

## 目录结构

```text
content/             中文与英文发布内容
data/                个人资料、主题注册表和共享数据
config/              Hugo 默认配置与主题构建覆盖
layouts/             Hugo 页面模板和主题局部模板
assets/              Hugo 处理前的源媒体
static/              公共图片、下载文件、CSS 和 JavaScript
docs/                架构、设计、交付、运维与历史文档
scripts/             内容生成与资源校验脚本
.github/workflows/   GitHub Pages 构建与发布流程
```

`public/`、`resources/`、`node_modules/`、`.hugo-standalone/` 是本地或 CI 生成目录，已加入 `.gitignore`，不会进入远程仓库。

## 本地开发

Windows：

```powershell
choco install hugo-extended
npm ci
hugo server --disableFastRender
```

本地构建 Hugo 主站

```powershell
hugo --gc --minify
```

根路径默认使用「杨劲松个人档案」(`lzw-archive`)，中文版位于 `/`，英文版位于 `/en/`。已设置浏览器默认主题的访客会保留自己的选择。`config/_default/params.yaml` 中的 `site_theme` 控制默认主题，Minimal 的 `minimal_variant` 仅在 Minimal 主题下生效。Minimal 家族包含以下五个子主题预览。

- `/themes/minimal/astro-blog/`
- `/themes/minimal/astropaper/`
- `/themes/minimal/astro-erudite/`
- `/themes/minimal/pudding/`
- `/themes/minimal/miniblog/`

Minimal 子主题共享文章、项目和联系方式。[极简技术博客](https://1byteone.github.io/themes/ai-minimal-tech/)属于 AI 工程系列，提供[英文入口](https://1byteone.github.io/themes/ai-minimal-tech/en/)、本地标题和标签检索、文章目录及明暗配色。旧分支和归档标签的对应关系见[主题分支归档记录](docs/audit/theme-branches-20261214.md)。

[技术杂志 Byte Review](https://1byteone.github.io/themes/ai-editorial/) 和[英文版](https://1byteone.github.io/themes/ai-editorial/en/)按期组织封面、专题与项目。选稿与双语导读在 `data/editorial.yaml`，日期、正文和项目链接来自共享内容。更换选稿时请核对两种语言的文章路径，更新[插画记录](docs/design/ai-editorial-artwork.md)，并重新截取首页作为主题中心封面。设计与交互见[验收约定](docs/design/ai-editorial-reference-contract.md)。

[像素世界 YOYO / Pixel Lab](https://1byteone.github.io/themes/ai-pixel-world/) 和[英文版](https://1byteone.github.io/themes/ai-pixel-world/en/)提供检索、Agent 路由和 AI Coding 三个本地实验。用 Ctrl / ⌘ K 聚焦检索框，输入「项目 RAG」可在 Agent 路由中限定项目。AI Coding 按 Top-K 组装带文档出处的提示词，供手动复制。实验使用浏览器内的关键词规则，不调用远端模型。学习地图 Byte Isles 把 Java、检索与智能体开发分成三条路线。读者可在文章和项目页标记或撤销完成状态，进度按内容目录名保存在当前浏览器，中英文共用。路线配置在 `data/pixel_routes.yaml`，插画与处理方式见[素材记录](docs/design/ai-pixel-world-artwork.md)。

`ai-engineering` 是六种 AI 工程视觉方向共用的父级底座，统一内容模型与能力证据链，不依赖 Minimal 主题。个人档案首页链接到人物志 `/about.html` 与简历 `/resume.html`。文章使用个人档案阅读页，项目和 404 页面沿用 Engineer Terminal 模板。主题中心 `/theme-center/` 汇总注册主题，支持按场景和状态筛选、双语名称搜索、收藏、预览及设置浏览器默认主题；主题默认值保存在当前浏览器中。`Astro TUI 终端作品集`、`Termfolio` 与 `Emil 像素终端` 已作为终端家族的可预览子主题集中接入 `/themes/engineer-terminal/` 下，复用同一套文章、项目和双语内容源。

## 内容维护

- `data/site.yaml`：姓名、联系方式、导航和共享文案
- `data/authors/`：作者资料
- `data/feature_registry.yaml`：富媒体文章能力、主题支持级别与静态降级契约
- `content/zh/`、`content/en/`：中英文页面、文章和项目
- `config/<theme-id>/`：主题预览构建覆盖
- `layouts/partials/themes/<theme-id>/`：主题模板
- `static/css/`、`static/js/`、`static/assets/<theme-id>/`：主题运行资源

完整架构说明见 [`docs/README.md`](docs/README.md)。

## 部署

推送到 `main` 会触发 [GitHub Pages 工作流](.github/workflows/deploy.yml)。手动运行时也只有 `main` 可以上传发布包并部署。开发分支的推送不会改变线上首页。

工作流摘要会列出最终展开目录、上传包、Pagefind、主题占用和增量。下载独立的 `pages-capacity` 产物可查看逐文件排除记录与 SHA-256。详见[发布容量与素材审查](docs/delivery/pages-capacity.md)。

主站提供[主题中心](https://1byteone.github.io/theme-center/)和 AI 实验室。工作流还构建 18 个 Hugo 预览、Matthew Trent 镜像和 Termfolio 静态站点。Termfolio 的 Agnes 等服务端 API 仍需 Next.js 服务支持。

完整发布包生成后，先安装工作室依赖（含 PyYAML），再运行 `python scripts/verify-theme-pages.py` 可检查双语默认首页、六个历史锚点、主题入口、封面、博客返回链接和镜像资源。校验还会按笔记页头核对学习路线顺序、实验双向链接和项目案例。仅构建 Hugo 主站时缺少独立预览，无法执行完整验收。

Minimal 五个子主题的实现方案与验收矩阵见 [`docs/design/MINIMAL_FAMILY_PLAN.md`](docs/design/MINIMAL_FAMILY_PLAN.md)。

## 联系方式

- GitHub：[1byteone](https://github.com/1byteone)
- Email：yjs_0831@qq.com

## 许可证

MIT License。
