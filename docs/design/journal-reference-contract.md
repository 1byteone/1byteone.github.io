# 双语工程日志阅读验收

基线为 8e3f7a9。范围是主站与共用 docs/blog 的 14 个 Hugo 预览，正文仅改个人档案和工程终端。保留其余主题独立模板、项目案例、内容文件和默认主题偏好。目录每页 7 篇，按日期倒序，精选随原文标记。筛选范围为当前语言的全部文章。

| source selector | local selector | state | measurement | interaction | evidence |
| --- | --- | --- | --- | --- | --- |
| .archive-tag, .et-header | .jr-mast, .et-header | 初始、窄屏、展开 | 320 起品牌与工具无重叠 | 首页、语言、主题、命令面板、Esc | header、键盘与触屏检查 |
| [data-blog-hero], [data-tag-filter] | .jr-index, .jr-filter | 默认、筛选、无匹配、重置 | 390 宽首篇从原 y=1397 提至 y<360 | 原生选择、前进后退、旧 tag 和 page 参数 | 列表截图、历史记录断言 |
| [data-article] | .jr-row, .jr-pages | 当前页、焦点、无脚本 | 每种语言当前 36 篇、6 页，无重复 | 静态分页、按标签跨页 | HTML 清单与浏览器测试 |
| .et-article-heading, .et-article-aside | .jr-article-head, .jr-toc | 桌面、手机、无目录 | 宽屏目录在侧，窄屏在正文前 | 键盘展开、锚点、相邻文章 | 正文截图、链接遍历 |
| .et-prose, [data-rich-code] | .jr-prose, [data-rich-code] | 中英、长行、图集 | 正文至少 16px，行距至少 1.7，文档无横向溢出 | 代码复制、表格平移、图片切换 | 富媒体回归 |
| 各主题首页品牌和导航 | .jr-index 上方各主题导航 | 各预览与语言 | 保留本主题 ID 与首页路径 | 语言切换、主题选择 | 路由矩阵 |

固定 Chrome、DPR 1、浅色系统偏好、上海时区、本机字体、无外部字体、禁用过渡与动画。视口 1440×900、768×1024、664×524、390×844、320×740。首行与标题在相同环境连续截图要求逐像素相等。改版前后允许有意的结构变化，人工检查差异并记录尺寸。CI 不重写基线。
