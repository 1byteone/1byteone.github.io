# YOYO 内容工作室

在自己的电脑上用浏览器维护中英文文章和项目。各主题继续共用 `content/{zh,en}/{blog,projects}/<slug>/index.md`。工作室只监听本机，GitHub Pages 只提供读者页面。实验、资源、Demo 和个人资料仍按[内容维护指南](content-hub.md)编辑。

## 启动

使用可信的站点工作树。准备 Python 3.12 或更高版本、Git、Node.js 22、npm、Go 和 Hugo Extended。Hugo 版本可对照[Pages 构建流程](../../.github/workflows/deploy.yml)。在仓库根目录执行以下命令。已有可用的 Node 依赖时可跳过 `npm ci`，尤其不要在共用的 node_modules 链接中重新安装。

```sh
python -m pip install -r scripts/studio/requirements.txt
npm ci
npm run studio
```

浏览器访问 [127.0.0.1:4176](http://127.0.0.1:4176/)。需要更换端口或手动打开浏览器时，可直接运行 `python scripts/studio/server.py --port 4180`。终端中按 Ctrl+C 停止。首次预览需要 Hugo 能解析站点的 Go 模块，临时目录应有足够空间放置一份完整站点输出。

## 从新建到发布

1. 在内容库切换语言，按类型、标题、标签或路径查找已有内容。按 `/` 聚焦搜索。也可以选择「新建内容」，指定语言、类型和网址标识，例如 `rag-evaluation`。已有地址不能重复创建。
2. 编辑标题、摘要和 Markdown 正文。「文稿设置」可修改日期、标签、关联键和推荐标记。项目另有角色、状态和技术栈。既有的嵌套链接、亮点等字段会保留。标签与技术栈用中英文逗号分隔。
3. 在「图片库」选择或拖入图片，也可粘贴到正文。支持静态 JPG、PNG、WebP，每张最多 8 MB、2400 万像素。填写替代文字后插入。原文件保留元数据，发布前请核对位置、个人信息和使用权。工作室按文件内容去重。删除正文引用不会删除本机原图或已发布的旧图。
4. 按 Ctrl+S 或 ⌘S 保存本机草稿。尚未保存的修改只在当前页面中。换电脑前请自行备份工作树下的 `.content-studio/`。这个目录已加入 Git 忽略列表，内容未经加密。切勿手工强制提交它。
5. 「打开另一语言版本」会查找译文，缺少时打开待撰写的同名文稿。需要不同网址时，在两份文稿设置相同且唯一的 `translationKey`。两种语言分别保存和发布。
6. 「排版」和「双栏」提供快速 Markdown 预览。用「主题预览」在临时内容副本上运行 Hugo，核对短代码、真实样式和图片，可切换桌面或手机宽度。窄屏使用「写作」和「排版」切换。
7. 点击「发布」先保存草稿，再核对目标路径、基准提交和文件清单。此时可以取消。只有点击「确认并推送」才会执行发布。发布仅处理当前文稿及 Markdown 图片语法引用的工作室图片。外部链接、代码示例和未引用的上传文件不会触发新图上传。请保留工作室插入的相对路径。
8. 成功推送后查看 [Pages 构建记录](https://github.com/1byteone/1byteone.github.io/actions/workflows/deploy.yml)。等部署成功，再打开[中文目录](https://1byteone.github.io/library/)或[英文目录](https://1byteone.github.io/en/library/)检查正文和主题切换。公开仓库的提交在推送后即可被读取。

## 预览与发布边界

- 主题来自 `data/theme_registry.yaml`。18 个 Hugo 主题、AI Lab、Matthew Trent 支持双语文章预览。Termfolio 支持英文文章及双语项目预览，其中文文章由 Next.js 单独生成，工作室会禁用该选项。预览使用同一个临时输出槽位，切换主题后上一份快照失效。
- 预览使用独立的本机端口和沙盒，禁用脚本、跳转和表单。油画主题在本机回退到系统字体。主题菜单、灯箱和其他脚本交互需在完整构建中检查。工作室仅用于本人编写的可信内容。不要向公网转发服务端口，也不要把 GitHub 令牌或模型密钥粘贴到文稿里。
- 发布使用当前 Git 凭据，要求本地 `main` 与 `origin/main` 一致、暂存区为空、目标目录无外部修改。其他目录的未暂存文件不会加入提交。发布前运行生产环境 Hugo 预检。完整多主题、Next.js、搜索及部署仍由 Pages 流程执行。
- 当草稿被其他窗口更新时，先复制未保存内容，重新打开最新稿件再合并。源文件变化会阻止覆盖，先备份草稿再「放弃草稿」并重新打开。放弃操作不删除正式源文件。
- 网络超时或本地同步失败时，先执行 `git fetch origin main`，用 `git log -5 origin/main` 核对提示的提交号。若远端已包含该提交，请勿重复发布。保存好工作区改动后在 main 上执行 `git merge --ff-only origin/main`，检查内容，再清除已同步的本机草稿。若远端未收到，解决网络、权限或分支差异后重新核对清单。
- 如 Pages 构建失败，保留远端提交记录，修复后再提交。工作室不会强制推送、自动重试或重置分支。

## 验收

```sh
npm run test:studio
python -m pip install playwright
python scripts/studio/check_browser.py --full --report .content-studio/qa
```

第一条命令使用临时 Git 仓库和本地裸仓库验证草稿、文件边界、版本冲突与推送结果。浏览器检查需要已安装的 Chrome，复制站点输入到临时目录，在四种尺寸下实测写作、图片、预览和发布。省略 `--full` 可只检查个人档案、像素世界和 AI Lab。测试不向正式仓库推送内容。
