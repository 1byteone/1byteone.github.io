# 内容工作室交互约定

后台仅供站点维护者使用，界面默认中文。以当前内容目录、主题注册表和文章正文为参照，复用现有像素世界原画与 IBM Plex Mono。管理入口与读者页面分开。部署仍由 main 触发。

| source selector | local selector | state | measurement | interaction | evidence |
| --- | --- | --- | --- | --- | --- |
| content/{zh,en}/{blog,projects} | #library | 列表、筛选、空状态 | 双语 80 个文件，宽屏及手机不溢出 | 切换语言、搜索、翻页 | library 截图和浏览器断言 |
| Markdown 页面包 | #editor | 新建、修改、保存、冲突 | 大屏编辑与排版分栏，窄屏切页 | 键盘保存、插入代码及图片、恢复草稿 | editor 截图和隔离存储测试 |
| 同目录 images | #media | 待提交、已有、无效文件 | 展示实际图片及尺寸 | 上传、选择、输入替代文字 | 图片解码和发布清单检查 |
| data/theme_registry.yaml | #preview | 构建中、可读、出错 | 桌面与 390px 宽的沙盒视口 | 切换真实 Hugo 主题、关闭 | preview 截图与正文标识 |
| main → Pages | #release | 核对范围、推送中、已提交、冲突 | 仅当前页面及引用的新图 | 明确确认后发布，拒绝过时版本 | 临时 Git 远端与差异检查 |

## P2.1 统一管理

沿用本机入口、内容库和沙盒。在同一列表按类型和语言筛选，公共记录只存一份。编辑区复用保存、返回、冲突和发布流程。快捷键 Ctrl/⌘+S，关闭对话框用 Escape，未保存离开需确认。双语表单在手机上改为单列，排序以按钮操作并保留焦点。

| source selector | local selector | state | measurement | interaction | evidence |
| --- | --- | --- | --- | --- | --- |
| content/{zh,en}/ai-lab | #labSettings | 单文件、目录包、新稿 | 每种语言 10 份，排除分区首页 | 编辑记录、指标和工作状态，预览实际正文 | 源稿往返测试及 AI Lab 快照 |
| data/resources.yaml | #record | 新建、可见、隐藏、关联账号 | 6 项，共用双语字段 | 编辑说明和分类，校验 HTTPS | 中英文目录及本地发布 |
| data/demos.yaml | #record | 新建、修改、隐藏、无效目标 | 4 项，主题取自注册表 | 校验双语页面及锚点 | 构建输出和错误断言 |
| site.identity | #record | 公共字段、私有草稿、冲突 | 仅 11 个公开字段 | 修改后切换目录预览语言 | 字段范围、差异和快照 |
| site.navigation | #navRows | 固定键、可编辑双语名称 | 5 行，不得重复 | 键盘、触摸上下移 | 窄屏截图、发布隔离测试 |
| 公共数据源 | #release | 待确认、过期、已提交 | 一个条目，真实文件路径及字段差异 | 仅确认版本可推送 | 隔离 Git 远端、同文件多草稿 |

## P2.2 素材与版本

内容库可以直接查看素材和发布历史。文稿编辑页为素材选择增加正文和封面两个明确操作。保留现有像素原画和中文系统字体。长列表按需加载缩略图，窄屏详情放在网格下方。历史按本机 Git 主线记录展示，标明来源。恢复到本机草稿后保留常规发布门槛。对话框可用 Escape 退出，确认操作期间冻结输入。

| source selector | local selector | state | measurement | interaction | evidence |
| --- | --- | --- | --- | --- | --- |
| 文稿图片、实验封面、本机上传 | #media | 搜索、来源、使用中、未引用、空结果 | 同内容去重，列出尺寸及引用 | 上传、查找、编辑本机说明、复用 | 素材索引测试及四档截图 |
| featured、listing_image、cover | #coverPanel | 默认、自定义、替换 | 正文与封面同图只提交一次 | 设置替代文字、重选、预览 | Hugo 真实页面和文件清单 |
| Git 主线与当前条目 | #history | 选稿、加载、无记录、比较 | 仅展示允许编辑的字段和正文差异 | 搜索、切换版本、查看新增与删除 | 临时 Git 历史和浏览器断言 |
| 私有草稿 | #restore | 二次确认、冲突、恢复、撤回 | 源文件、HEAD、暂存区及其他条目不变 | 按版本号恢复，保留被替换草稿 | 版本冲突和恢复测试 |

桌面 1440×900，平板 768×1024，小横屏 664×524，手机 390×844。保留明显的键盘焦点、文本标签、原生对话框和减少动态效果偏好。草稿不进入公开目录，预览不执行正文中的脚本。

## P2.3 · 专题与实验

| source selector | local selector | state | measurement | interaction | evidence |
| --- | --- | --- | --- | --- | --- |
| 中文 Agent 文章页头 | #routePanel、#agentSettings | 待编排、已关联、失效引用 | 单篇只生成一份 Markdown 和引用的上传文件 | 搜索、选择、排序、复位、保存并重开 | 草稿测试、浏览器发布清单和 Hugo 隔离预览 |
| agent_roadmap、agent_lab | #recordFields | 编排、冲突、历史恢复 | 单次修改限定一个稳定 ID | 编辑字段，预览定位，逐项复核差异 | 临时 Git 仓库和专题预览 |
| 文章、实验、项目 | .bench、.lab-notes | 参数重放、复位、错误、无脚本 | 23 个实验，63 篇笔记 | 触屏选项、运行记录、同主题回跳 | agent-fieldwork.test.mjs、check-journal.py、verify-theme-pages.py |
