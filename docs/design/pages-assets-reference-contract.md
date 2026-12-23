# Pages 共享资源与发布验收

基线为 4c75680。本站仍由个人档案、18 套 Hugo 预览和 3 套独立主题组成。本次只改变构建输出中的资源位置和工作流依赖，保留原图、文章、主题、语言、订阅全文与独立站点导出。无新增视觉资产。

| source selector | local selector | state | measurement | interaction | evidence |
| --- | --- | --- | --- | --- | --- |
| 工程终端首页和 Emil 关于页的头像 | img[src$="engineer-terminal-avatar.png"] | 中英文、加载成功 | 原图 1024 × 1024，根路径按字节匹配 | 页面切换后检查 naturalWidth | 资源校验和 Chrome |
| Emil 作品展示 | [data-ep-work-item], [data-ep-work-preview] | 缩略图、原图、GIF | 资源字节和链接，一份画廊 | 点击切换，检查浏览器实际请求 | 双语页面与媒体清单 |
| Alxian 播放器 | [data-asset-root], [data-music] | 初始、失败、重试 | 动态资源根和静态地址指向同一套文件 | 播放控制与曲目切换 | check-portfolio.py |
| AI Lab、Oil、Cyberpunk | [data-corpus-url], a[href$="resume.pdf"], @font-face | 数据、下载、字体 | 文件存在且内容相同 | 载入、下载、字体就绪 | 资源校验 |
| 作品集、主题中心、文章 | [data-case], [data-theme-manager], [data-theme-catalog] | 默认、展开、异常、无脚本 | 320、390、664、768、1440 像素，无横向溢出 | 键盘、触摸、返回、语言切换 | Chrome、主题矩阵与线上 HTTP |

只在 public 构建目录裁剪相同内容。主题专用路径、动态目录、CSS 相对路径与脚本依赖需要成组处理。字节不一致时保留预览文件。发布体积按同一个仓库检查口径比较，包含最终搜索索引和独立主题。

回归发现 Emil 首页菜单在没有菜单的页面也会拦截方向键和 Enter。限制菜单快捷键生效范围后，画廊可通过方向键切换大图。触摸和键盘均由 check-portfolio.py 覆盖。
