# 第二轮无损发布优化

基线为 796fcc4。保留双语、全部主题、文章、静态路由、全文订阅和原图。以包含独立主题与 Pagefind 的最终目录衡量收益，另记上传大小。目标是将展开目录降到 1,000,000,000 字节以内。对比和截图保存在仓库外。

| source selector | local selector | state | measurement | interaction | evidence |
| --- | --- | --- | --- | --- | --- |
| rss/channel/item | description | 全文、实体、Unicode、已封装数据 | 逐文件比较解析后的 XML 树，含 GUID、正文、顺序和链接 | 订阅首页、博客、标签 | 单测、构建日志、线上样本 |
| .theme-manager-option-source | [data-theme-option] | 普通页、首页、主题中心 | 每种语言 21 项，标题、简介、标识与路径相同 | 搜索、收藏、默认、切换续读，外部脚本阻塞时主题中心保留路径 | 浏览器与静态检查 |
| [data-palette-entry]、[data-aps-search-source] | [data-palette-results]、[data-aps-search-results] | 双语、空查询、有结果和无结果 | 对照原来的选取范围、字段、顺序、主题前缀 | 打开、输入、选择、退出 | 旧版构建比对和 Chrome |
| [data-lab-search-index] | [data-lab-search-results] | 分类、日期、关键词 | 每种语言每套预览核对索引，保留各自地址 | 输入后访问匹配记录 | 双语浏览器与内容比对 |
| 主站与主题页 | article、img、[data-case] | 有脚本、无脚本、触屏、键盘 | 同版本 Hugo 输出比对路由、正文和媒体字节；五档视口检查 | 文章、项目、实验相互跳转 | 哈希、阅读矩阵、正式站验收 |

按语言和站点构建可缓存的脚本，索引和使用它的代码一起更新，不增加请求。仅修改构建输出中的 RSS 描述编码。保留原始 XML 的其余字节，遇到不能安全转换的内容保持原样。
