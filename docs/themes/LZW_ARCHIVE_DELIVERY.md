# LZW Personal Archive 交付说明

主分支默认使用个人档案主题，将 [lzw-cjs/personal-website](https://lzw-cjs.github.io/personal-website/) 的公开模板适配到 Hugo。首页保留档案标签、实时钟、打字机文案、数字滚动、作品卡片倾斜、滚动渐入、章节线段动画与 Konami 彩蛋；关于页和简历页作为静态交付页一并发布。

## 已经准备好的内容

- 完整首页视觉结构：Hero、作品索引、进行中、实验残篇、成就、联系方式。
- 原模板色板、字体组合、纸张噪声、扫描线、邮戳、胶带和档案编号视觉。
- 原生 JavaScript 交互：实时钟、打字机、统计数字动画、滚动显现、卡片倾斜、锚点平滑滚动、随机文件编号和 Konami 彩蛋。
- 响应式布局与移动端断点，保留目标站点的桌面与移动端阅读节奏。
- 关于页 `static/about.html`、关于页样式 `static/about.css`、简历页 `static/resume.html`。
- 主题注册和路由：`site_theme: lzw-archive`，可在主题中心/配置中识别。
- 独立预览地址：`/themes/lzw-archive/`，根路径 `/` 和 `/en/` 分别展示中英文档案。
- 原始模板字体来源、外链 GitHub/PyPI、邮件联系入口和简历下载入口的结构。

## 内容维护和发布核对

- 姓名、职业、城市、打字机文案、作品、进行中的工作、能力证据与联系方式由 `data/lzw_archive.yaml` 维护。英文文案使用同一记录的 `_en` 字段。项目、文章、能力证据和进行中事项的数量由数据与当前语言的文章列表计算。
- 实验残篇按文章日期倒序展示最近六篇，完整列表使用当前语言的博客地址。
- 人物志与简历为独立中文静态页。更新经历和联系方式时需要同步检查这两页。发布前由资料所有者核实经历、指标、授权及邮箱收件情况。
- 首页有标题、描述、图标及 canonical 地址。更换分享图和上线新项目时需复核分享预览、外链和附件。
- 无浏览器偏好时显示个人档案。已保存其他主题时，站点首页会跳到对应预览。把个人档案设为默认后，再次访问根路径会保留原网址。

## 修改入口

- 首页模板：`layouts/partials/themes/lzw-archive/home.html`
- 首页样式：`static/lzw-archive.css`
- 首页交互：`static/lzw-archive.js`
- 关于页：`static/about.html`、`static/about.css`
- 简历页：`static/resume.html`
- 主题开关：`config/_default/params.yaml` 中的 `site_theme`
- 主题注册：`data/theme_registry.yaml`

## 本地运行

```bash
npm ci
npm run dev
```

打开 `http://localhost:1313/` 检查首页。生产构建使用 `npm run build`。
