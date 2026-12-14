# 主题分支归档记录 · 2026-12-14

本次以 `2e9ed67` 为基线，GitHub Pages 只接受 `main`。相同文件树表示内容一致，各提交仍保留自己的历史。归档只新增指向原提交的标签，原分支和未提交的工作区继续保留。

| 分支 | 提交 | 文件树 | 归档依据 |
| --- | --- | --- | --- |
| `codex/theme-nav-audit` | [`90ac799e`](https://github.com/1byteone/1byteone.github.io/commit/90ac799ed815f00b8c8b097fbc4562278f86799c) | `b8278b732d` | 相同文件树，共 3 个分支 |
| `dev_matthewtrent_clone` | [`ec625302`](https://github.com/1byteone/1byteone.github.io/commit/ec62530276b569ef96626ba325ef7341797184b4) | `12539e1108` | 已包含在主线 |
| `dev_termfolio` | [`5e0df7e5`](https://github.com/1byteone/1byteone.github.io/commit/5e0df7e5a90e5eeacadce899b5580e96fd050dc9) | `71072fe233` | 已包含在主线 |
| `dev_theme_ai-lab` | [`43a6efba`](https://github.com/1byteone/1byteone.github.io/commit/43a6efba5a545f18583e0d982fab08cacc86e193) | `c2f4ae2ba6` | 相同文件树，共 6 个分支 |
| `dev_theme_cyberpunk2077` | [`f18e1878`](https://github.com/1byteone/1byteone.github.io/commit/f18e1878bbf4134fcab6e09f8b0191b9a47fa12e) | `57062407fb` | 已包含在主线 |
| `dev_theme_engineer-terminal` | [`a1b7bc3b`](https://github.com/1byteone/1byteone.github.io/commit/a1b7bc3b2c4896d5578c8885054607245e214b79) | `c2f4ae2ba6` | 相同文件树，共 6 个分支 |
| `dev_theme_lzw_archive` | [`90ac799e`](https://github.com/1byteone/1byteone.github.io/commit/90ac799ed815f00b8c8b097fbc4562278f86799c) | `b8278b732d` | 相同文件树，共 3 个分支 |
| `dev_theme_min` | [`2339d047`](https://github.com/1byteone/1byteone.github.io/commit/2339d047a5e2dc2a82d41ee945709294d87b7e7f) | `c2f4ae2ba6` | 相同文件树，共 6 个分支 |
| `dev_theme_minimal-tech` | [`11a29898`](https://github.com/1byteone/1byteone.github.io/commit/11a2989852450ef771f46df1b7c52e19ceec35f9) | `c2f4ae2ba6` | 相同文件树，共 6 个分支 |
| `dev_theme_nav_audit` | [`90ac799e`](https://github.com/1byteone/1byteone.github.io/commit/90ac799ed815f00b8c8b097fbc4562278f86799c) | `b8278b732d` | 相同文件树，共 3 个分支 |
| `dev_theme_pixel-world` | [`333c7a54`](https://github.com/1byteone/1byteone.github.io/commit/333c7a54fabe49db414998f46851388f64efe0d5) | `c2f4ae2ba6` | 相同文件树，共 6 个分支 |
| `dev_theme_tech-editorial` | [`5df1ec4a`](https://github.com/1byteone/1byteone.github.io/commit/5df1ec4ae17d9bba63043445e920b06fbc8be1e5) | `c2f4ae2ba6` | 相同文件树，共 6 个分支 |
| `fix/hugo-blog-build-pipeline` | [`dd89afe8`](https://github.com/1byteone/1byteone.github.io/commit/dd89afe881d90d746351df0f52b9093b1fa79577) | `81443394d8` | 已包含在主线 |

标签采用 `archive/20261214/<原分支名>`。可用 `git show archive/20261214/dev_termfolio` 核对归档内容。若要基于历史版本开发，可从对应标签创建短期分支。

## 仍有独立内容的分支

- `dev_theme_ai_lab` 的 `5974137` 提供 AI 实验室的双语内容、互动页面、模板和素材。连字符版本 `dev_theme_ai-lab` 是 Minimal 文件树副本。
- `dev_theme_ai-product-studio` 的 `e171546` 提供工作室主题和实验目录。两套 AI 主题均按文件选择性引入，主线保留统一的依赖锁、发布流程、主题切换器和正文渲染。
- `dev_theme_oil`、`dev_theme_AIxian`、`dev_theme_GPT` 均有独立历史。保留原分支作为对照，当前站点预览以主线为准。
- 镜像、AI 实验室和 AI 产品工作室的本地未提交改动不在此次归档和发布范围内。

## 发布前验证

从主线配置构建 Hugo 主站、15 个 Hugo 预览、Termfolio 导出和镜像。运行 `python scripts/verify-theme-pages.py` 校验中英文目录与共享资源。默认首页应标记为 `lzw-archive`，已保存主题的浏览器继续使用原偏好。
