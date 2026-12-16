# 公共内容中心验收约定

沿用现有个人档案、主题菜单和各阅读页作为基准。内容按语言在构建时解析，独立入口在镜像和 Next.js 导出后安装。目录无需客户端请求或账号。各主题已有首页保留人工策展。

| source selector | local selector | state | measurement | interaction | evidence |
| --- | --- | --- | --- | --- | --- |
| 个人档案 .works-grid | .work-card | 有项目、新增、草稿 | 当前语言发布数、链接、标题 | 进入项目详情 | 清单和首页链接一致 |
| .theme-manager-panel | [data-library-link] | 打开、切换语言 | 当前主题语言前缀 | 键盘和触屏进入目录 | Chrome 与产物链接检查 |
| 文章 .jr-row | [data-entry] | 已发布、空结果、禁用 JS | 1440、768、664、390、320 宽度，无横向滚动 | 搜索、清空、分区锚点 | Chrome 尺寸和截图 |
| .pw-modes | #labs | 检索、路由、编程 | 目标实验与当前语言对应 | 打开指定模式 | 按钮 aria-pressed |
| 主题中心 [data-theme-visit] | [data-theme-content] | 项目详情、目录、未知路径 | 双语每个可选主题都有目标 | 换主题后保留路径 | 发布清单、Chrome |
| 资源页 [data-resource-card] | #resources | 已发布、草稿 | 链接、唯一 ID、语言 | 访问原站 | 产物比对 |

页面采用 Hugo 静态生成，使用既有阅读页导出机制和主题注册表。主题专属首页、项目卡的场景导语及离线实验样本不从普通文章自动推断。
