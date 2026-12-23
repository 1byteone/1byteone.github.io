# 工程作品集 2.0 · reference-contract

以现有个人档案、内容目录、项目正文和实验室为站内参考。在 /portfolio/ 和 /en/portfolio/ 提供独立可索引的工程案例，保留原 /projects/ 列表与详情。读者可从职责追到源码、反例、复核方法和对应笔记。

| source selector | local selector | state | measurement | interaction | evidence |
| --- | --- | --- | --- | --- | --- |
| #projects .section-subtitle, .lib-roadmap | [data-portfolio-link] | 默认、聚焦 | 首张项目卡之前，320px 可换行 | 同主题同语言进入 | 首页和目录 href |
| .lib-top, .lib-heading | .lib-top, .pf-cover | 初始、图像失败 | 宽度 min(1120px,90%)，封面 3:2，窄屏上下排 | 语言切换、主题中心保留案例 | Chrome 视口截图、图像解码、hash |
| .works-grid .work-card | .pf-index a, [data-case] | 选中、深链、无脚本 | 四列，小屏两列，目标至少 44px | 锚点、键盘、触屏和浏览器后退 | aria-current 与可见面板 |
| .lab-nav, .jr-prose | .pf-choices, .pf-trace | 对照、反例、未知片段 | 三个步骤，小屏纵向，中文正文 16px 以上行距 1.65，英文自然断行 | 选择预设后更新每一步和结论，原文始终可达 | 逐项断言与源文件行号 |
| .jr-adjacent, .lib-bottom | .pf-reading, .lib-bottom | 折叠、展开、空关联 | 单列可折行，焦点可见 | 原生 details、按项目反查笔记与实验、回到目录 | 两种语言与独立导出 |

沿用目录的明暗配色、中文宋体标题与系统无衬线正文。无需动画、网络请求、自动播放或等待态。切换立即生效，减少动态效果时行为相同。无脚本按顺序阅读所有案例和对照。使用 Hugo 生成语义 HTML 与独立导出，少量原生 JS 同步选择、语言与主题，案例按 slug 关联项目，按已发布笔记的 agent_project 和 agent_lab 反查。验证 320、390×844、664×524、768×1024、1440×900 的页面尺寸、键盘、触屏和控制台。

## 维护与复测

- data/portfolio.yaml 的 slug 指向双语项目，项目页提供职责、团队人数与首个公开 GitHub 链接。每次换 revision 都应核对三个 sources 的行号与测试范围。scenes 的稳定 ID 依次对应两种语言的 traces，链接格式为 /portfolio/#项目标识--情景标识。
- focus 指向优先展示的中文笔记。其余笔记从发布列表按 agent_project 和日期汇总，实验从 agent_lab 反查。只有中文笔记的项目在英文版标明语言。页面只展示预先核验的结果，浏览器不会执行 Java 或连接真实设备。
- CropWise 在 30b9d37 的 backend 中运行 python -m pytest -q retrieval/test_query_router.py，17 项通过。另用 QueryRouter.route 对照三个示例。过去的 46 项检索测试为历史记录。
- 灵犀复用公开教学示例 9a7dbf1 的原始 SseEmitterManager 和 ArticleConstant。下载 EmitterOrderTest.java.txt，按文件注释保存为 Java 源码。用 JDK 21、Spring MVC 6.2.10、JUnit Jupiter 5.12.2 独立编译运行。三个用例验证当前行为，晚回调场景的断言刻意记录映射丢失。直接触发回调依赖 Spring 内部字段，升级时请复核。未对私有应用作结论。
- 商城 d8f86e6、智颐 141105a 分别用 SQLite 条件语句和内存覆盖模型演示。用 python static/media/portfolio/replay.py.txt 可运行三种消息顺序与六种设备顺序。没有队列或生产负载测量。
- 在完整 Pages 构建目录执行 python scripts/verify-theme-pages.py 与 python scripts/validation/check-portfolio.py。前者验证主题内路径、固定版本源码、已发布笔记与实验，后者使用 Chrome 验证触控、键盘、历史记录、语言切换、场景保留与静态回退。
- 本机 Chrome 视口与交互已对齐。1440px 下内容宽 1120px，封面显示为 545×363。390px 下内容宽 351px，封面显示为 351×234。降级状态已验证。保持原详情路径和文章阅读进度，所有额外素材共用主站资源。

## 封面来源

2026-12-23 使用内置 ImageGen 以文本生成原创概念插画，无第三方参考图。该图仅作封面，不作为产品截图或系统拓扑。保留生成原件，使用 FFmpeg 的 libwebp 编码，宽 1080，质量 87，压缩等级 6，发布路径为 static/media/portfolio/signal-press.webp。未另行授予第三方素材许可。

生成提示词如下。

> Use case: illustration-story. A single original, wordless landscape editorial engraving for the hero plate on an AI and backend engineer's portfolio. 3:2 horizontal composition on plain warm parchment (#f3ebdb), full object comfortably in frame with breathing room. A precise isometric cutaway miniature of ONE delightful electromechanical data-processing machine, like a meticulously drawn vintage technical field manual. A paper tape travels from a tiny cultivated rice plant and precision sensor at the left through exposed brass cogwheels, a stack of punch cards, and a central relay register into a small warehouse conveyor with two parcels on the right. A little plotter stylus traces a vermilion pulse on paper. Strong, immediately readable silhouette, clever connected mechanism, raised side panels, crisp hand-inked black contours with selective crosshatching, fine stipple shadows, muted parchment, deep soot black and restrained burnt-orange spot ink. Premium industrial design illustration with generous negative space and exquisite detail, slight print grain. No words, letters, numbers, labels, border, arrows, logos, watermarks or UI elements. No photo or 3D render.
