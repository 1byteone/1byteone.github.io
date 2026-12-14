# 技术杂志 · Byte Review

2026-12-14。原创选刊，以本站中英文文章、项目及分类为数据源。首期讨论 AI 应用上线时的工程取舍。栏目标题为导读，详情保留原题、日期与正文。没有外部参考页面，source selector 表示内容来源或现有功能入口。

| source selector | local selector | state | measurement | interaction | evidence |
| --- | --- | --- | --- | --- | --- |
| site.identity / language | .ed-header | 常态、键盘焦点、窄屏 | 正文宽不超过 1240px，手机两行导航，英文与中文独立排版 | 切语言优先同一篇，其次父级，最后首页 | 双语截图、链接检查 |
| theme-switcher | [data-theme-current] | 展开、退出、默认、收藏 | 手机面板不溢出 | hover 移入、移出、键盘、Escape、触摸 | 浏览器交互记录 |
| blog/rag-production-architecture | .ed-cover | 亮、暗、图像失败 | 桌面左图右文，窄屏先图后文，首图保留比例 | 图文均可进入正文，图像失败保留导读 | 截图、请求、禁图检查 |
| blog/{rag-retriever-optimization,langchain-tool-calling-agent,fastapi-ai-streaming-api} | .ed-features | 阅读、焦点 | 3 篇独立配图，手机单列 | 跳转对应语言原文 | 链接、图片尺寸 |
| blog / projects / terms | .ed-index | 全集、筛选、清空、无匹配 | 标题和标签可换行，320px 不横滚 | 本地检索、重置，关闭脚本时可直接浏览 | 键盘与无脚本检查 |
| page.Content / page.TableOfContents | .ed-article | 阅读、深链、无目录 | 正文适合阅读，代码与表格局部滚动 | 目录、复制、前后篇、项目链接 | 全部文章与项目窄屏检查 |
| 404 / footer | .ed-error / .ed-footer | 未找到、页尾 | 触控目标至少 24px | 返回本期、主题中心 | 静态产物与跳转检查 |

中文使用宋体标题与黑体正文，英文用衬线标题与系统正文。纸白、墨黑和朱红，深色使用暖黑与浅红。无需自动播放或滚动动画。悬停和焦点变化不影响排版，减少动态效果时禁用过渡。验证 1440×900、768×1024、664×524、390×844、320×740 的中英文与明暗模式。

## 实现边界

内容静态，交互限于导航、检索和配色，采用 Hugo 预渲染及原生浏览器增强。仅在 /themes/ai-editorial/ 和对应 en/ 下生效。共享注册表、偏好、正文增强和主题中心。预览排除在主站搜索索引外。根站保持个人档案，只有 main 发布。
