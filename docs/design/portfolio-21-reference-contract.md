# 工程作品集 2.1 交互与验收约定

继承 [2.0 的证据和授权边界](portfolio-2-reference-contract.md)。以已发布中文和英文 /portfolio/ 为参照，复用已有专属封面。访客包括招聘者和想复现问题的工程师。项目、12 个场景、笔记、实验及其锚点保持原位。静态主体沿用 Hugo 共享导出，浏览器演算无依赖，Java 示例独立下载。没有新的第三方视觉资产。

| source selector | local selector | state | measurement | interaction | evidence |
| --- | --- | --- | --- | --- | --- |
| .lib-top, .pf-cover, .pf-index | 同名，增加 .pf-jump | 双语、明暗、图片不可用 | 标题和首图边界、导航高度、无横向溢出 | 选择项目、前进后退、语言切换、跳到实测 | Chrome 截图和 DOM |
| .pf-flow, data/portfolio.yaml sources | .pf-flow li, .pf-fork | 主路径、旁路与失败条件 | 3 列，700px 以下纵向，行号可换行 | 原生源码链接，键盘可达。补充数据边界与失败路径，避免把独立模块误读成一次调用 | 每例 3 个固定版本源码链接 |
| .pf-choices, .pf-trace | 同名 | 12 个静态情景 | 三步，中文正文 16px 以上 | 点击或 Enter，深链，关闭脚本可顺序阅读 | check-portfolio.py |
| .pf-work | .pf-bench, output | 当前参数、重算、复位，无脚本隐藏控件 | 双栏转单栏，触控高度至少 44px | 原生控件即时计算，焦点留在控件，读屏播报，绝不探测本机 | 双语键盘和触控，Java 对照值 |
| .pf-review | #service, .pf-report | 静态测试摘要、样本、源码、运行命令 | 窄屏可换行，保留表头和单位 | 跳转保留当前案例，下载 ZIP 可独立构建 | CI、原始采样、包内容比对 |

继承 library 的中文系统字体、英文 display、mono 数字、焦点环与主题色。hover 加下划线或边线，按下反馈无动画，无自动计时或滚动。脚本失效仍能读架构、场景、结论和下载。验证 320×720、390×844、664×524、768×1024、1440×900，检查主题中心 hover、Tab、Escape、触摸、收藏偏好及控制台。以 .pf-flow 标明源码阅读顺序，区分原项目、公开教学、浏览器样例和本机复现实测。基准数据不得用于推断生产容量。

## 复测与更新

架构、分支和文案由 data/portfolio_maps.yaml 按 slug 提供。data/portfolio.yaml 保留固定版本源码和 12 个原有情景。场景链接可跨语言与主题。浏览器演算是独立练习，参数仅保留在当前页面，不写 URL、存储或遥测。

服务实现和实验边界见 [示例说明](../../examples/portfolio-service/README.md)。改动源码、参数或测试后，在同一 JDK 21 环境中从仓库根目录依次运行以下命令。

```sh
cd examples/portfolio-service
mvn clean verify
python measure.py
cd ../..
python scripts/validation/portfolio-package.py --record
python scripts/validation/portfolio-package.py
```

核对 static/media/portfolio/ 下的 evidence.json 和 portfolio-service.zip。脚本仅收录指定源码、测试、README 和复测工具，排除本机路径、日志、依赖和二进制构建产物。CI 重新运行测试并比较测试清单、源码哈希、压缩包内容、原始采样和百分位数。CI 不修改本机采样。Hugo 从报告渲染测试表，预览压缩步骤合并同内容文件。生成完整预览和独立主题后运行 scripts/verify-theme-pages.py 及 scripts/validation/check-portfolio.py。
