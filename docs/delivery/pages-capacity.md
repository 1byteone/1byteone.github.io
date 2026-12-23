# 发布容量与素材审查

在 GitHub Actions 打开 main 对应的 Deploy Hugo site to GitHub Pages，查看摘要并下载 `pages-capacity`。报告保留 90 天，网站中不包含报告。

- `capacity.md` 展示当次容量、增量、主题与大文件。`capacity.json` 还包含字节数、文件类型和顶层目录。按注册表最长预览路径分组，子主题单独计算，主站与共享资源合并。AI 实验室两个语言入口归入同一主题。各分类是对同一批文件的不同统计，不能相加。
- `assets.json` 记录本轮筛掉的路径、分组、字节数和 SHA-256，以及因发现引用而保留的文件。节省量相对本次筛选前输入计算。跨次增量比较的是两次完整站点。
- 展开目录包括镜像、Termfolio、所有 RSS 和最终 Pagefind。仓库预算为 1,000,000,000 字节，达到即阻断部署。上传包以 Actions 返回值单独计量。仓库预算余量不表示平台配额。
- 优先使用上一次成功的 main 部署报告，核对运行编号、提交和分项之和。首次运行或历史报告过期、损坏、不可读时，使用 [第二轮基线](https://github.com/1byteone/1byteone.github.io/actions/runs/51314143054) 的实测总量，缺失的分项用「—」显示。余量不足 10%、总量增长至少 10 MiB 或某个主题同时增长至少 2 MiB 和 20% 时发出提示。提示阈值不改变发布上限。

## 添加或恢复素材

默认保留新文件。只在确认工作文件没有运行时用途后，才把仓库相对路径和内容 SHA-256 加入 `scripts/pages-workfiles.json`。Markdown 和 JSON 在计算清单指纹前统一为 LF，图片按原始字节计算。修改过的文件自动保留。要恢复某个工作文件的公开地址，移除对应清单项并重新发布。请勿批量刷新指纹。

审查时同时核对模板、样式、脚本拼接、独立站点、内容管理器和图库下载。脚本检查构建产物中的直接和传递引用，无法推断任意 JavaScript 或站外链接。CSS 和 JS 仅允许排除脚本列明的、与所属主题完全相同且未被引用的冗余副本。主题预览 PNG 还要求同名 WebP 存在。仓库中的源图保持原样。

## 本地复核

使用工作室 Python 环境。在主站、全部预览、独立导出和 RSS 处理完成后，以完整目录为输入。下面的 `build-input`、`public` 和 `audit` 应分别指向现有输入、新的输出和站外报告目录。不要把已生成 Pagefind 的目录当作输入。

```sh
python -B scripts/validation/test_pages.py
python -B scripts/stage_pages.py build-input public audit/assets.json
python -B scripts/verify-theme-pages.py
python -B scripts/validation/check-staged-media.py
npm run pagefind
python -B scripts/pages_capacity.py public audit
```

浏览器检查需要 Playwright 和 Chrome。打包时输入发生变化或校验失败，请保留失败记录并换一个新的输出目录重试。
