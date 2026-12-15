# 四个双语项目案例的材料与复核方法

2026-12-15 核对。中英文正文分别位于 `content/zh/projects/` 和 `content/en/projects/`。两种语言共用中文页面包里的 `images/`。项目职责、团队和周期来自作者原有履历。公开源码用于复核技术叙述，无法单独证明个人贡献。

| 案例 | 可复核的材料 | 验证范围 |
| --- | --- | --- |
| 灵犀智能写作 | [教学示例](https://github.com/1byteone/ai-passage-creator-demo/tree/9a7dbf1ff58ec68115f2c0c7310b680b2febe370) · [界面对照原图](https://github.com/1byteone/ai-passage-creator-ui-comparison/blob/c99dfa7e87231018388ee257a743c5e80a7d9bd0/media/comparison-desktop.webp) | 核对示例的任务、SSE 与编辑确认接口。四栏对照图来自独立的界面项目。完整应用保持私有。 |
| 农业知识问答 | [作物诊断表单](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/frontend/app/crop-diagnosis/page.tsx) · [检索模块](https://github.com/1byteone/agri-qa-assistant/tree/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval) | 本地运行 Next.js，在提交前截取 1440 × 940 画面并转为 WebP。后端目录运行 `python -m pytest -q retrieval` 通过 46 项。没有连接模型或评估答案准确率。 |
| 分布式微云商城 | [秒杀服务](https://github.com/1byteone/mall-micro-cloud/tree/d8f86e687bbaeeb010f239eddf1b4b06fcc5bec6/mall-services/mall-seckill-service) | 按消费端去重和库存前值条件推演顺序、重复与乱序消息。伪 SQL 用于说明条件。未启动消息集群或做压力测试。 |
| 智颐养老护理 | [设备时序图](https://github.com/1byteone/zznursing/blob/141105adeb98827086fa6ef709247f47ba56ef55/docs/graph/09-iot-data-flow.png) · [依赖版本](https://github.com/1byteone/zznursing/blob/141105adeb98827086fa6ef709247f47ba56ef55/pom.xml) | 对照仓库设计图、设备数据服务和评估服务。未接入真实设备，未使用住户数据。 |

## 发布图片的 SHA-256

| 文件 | 摘要 |
| --- | --- |
| `ai-passage-creator/images/comparison.webp` | `ee582f76a35732b24512c64ddb32b30a0c5425165990a887fda5fea560d5c0f0` |
| `agricultural-qa-agent/images/crop-diagnosis.webp` | `1eec6034fe7d6f5f4b1a350ac402cf7134959fc1f83e1fb44f2a9786314a988b` |
| `zznursing/images/device-flow.png` | `8c304c853c8bbfe12c7aa8f2bd791028daa8cf2e69c268390079dba8ec2dc3b7` |

灵犀和智颐两张原图与上述固定版本逐字节一致。农业截图的原始 PNG 摘要为 `cadc65e52bb31f4c563632a204ea9753f77f67d8706f9466a3b12cfb7afed2dc`。

英文技术文章沿用[原文图库与来源记录](../../content/zh/blog/ai-engineering-blog-content-system/images/source-manifest.yaml)和[中文架构图](../../content/zh/blog/ai-engineering-blog-content-system/images/content-architecture.svg)，配有英文图注和流程源码。图库用于技术参考，授权状态沿用原清单。

## 发布前检查

在仓库根目录完成 Hugo、主题预览、镜像和 Termfolio 静态导出后，使用装有 Chrome 和 Python Playwright 的环境运行以下命令。

```sh
python scripts/verify-theme-pages.py
python scripts/validation/check-portfolio.py
python scripts/validation/check-pixel-world.py
```

第一项检查双语首页、案例链接、固定提交、共享图片和私有项目链接。第二项在窄屏打开案例、工作室导航、英文文章与 Termfolio，使用静音 WAV 和模拟榜单验证按需播放、失败重试和切歌。第三项覆盖 Pixel Lab 工作站、检索、学习路径与浏览器降级场景。外部音源可用性和模型服务需要另行验证。
