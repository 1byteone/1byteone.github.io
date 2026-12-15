# Pixel Lab 检索对照实验

[中文实验](https://1byteone.github.io/themes/ai-pixel-world/#retrieval) · [English lab](https://1byteone.github.io/themes/ai-pixel-world/en/#retrieval)

## 如何看结果

在第 02 题中，中文问题是「两条扣库存消息乱序到达会怎样？」。关键词表中的「消息」也出现在介绍 API 的文章标题里。点开三列的来源，比较哪篇文章提到了消息消费、去重或乱序检查。可以将 Top-K 改为 1，展开融合公式，再试着切换引用来源。

- 普通检索仍接受自由输入。对照区每种语言有 10 个固定问题，首次生成时各有 40 篇项目与文章，共 800 个余弦值。两列的输入可以逐一核对。关键词列使用手动分词，按标题、标签、摘要给 4、2、1 分。语义列用完整问题匹配标题和摘要，未读取全文。
- RRF 使用两份完整排名。每个文档在每列贡献 `1 / (60 + rank)`，名次从 1 开始，未命中贡献为 0。同分保留语料顺序，最后按 Top-K 截取。各列的数值不能直接比较，也不代表回答正确率。
- 展开「用这些来源提问」后，选择一份排名，按顺序将问题、摘要和原文链接放进提示词。修改问题不会重新计算语义分数。材料有限，仍需打开原文核实。
- 用户点击检测后才查询[浏览器 Prompt API](https://developer.chrome.com/docs/ai/prompt-api)。仅当本机模型对当前语言返回 `available` 且用户点击生成时，页面才会创建会话。未配置远程推理、访问令牌或模型下载。更换问题或来源、改变 Top-K、收起面板、离开页面和点击停止都会取消当前任务。模型输出以纯文本显示。
- 缺少可用模型时可以复制提示词。浏览器禁用脚本时仍能使用项目、文章、地图和检索笔记链接。CI 使用替身检查生成、取消、错误和会话释放，不评价生成质量。

## 更新对照样本

Hugo 比对文档路径末段和标题、单个空格、摘要组成的 UTF-8 文本的 SHA-256。新增或修改了该文本的文档随即进入普通检索，在下次离线计算之前从三列对照结果中同时排除。删除文档时旧分数无法匹配。仅修改标签会更新关键词分数。若所有样本都已失效，预览仍输出语料，发布检查会提示重建。

在仓库根目录使用 Python 3.12、Hugo extended 和本地 BGE-M3 ONNX 导出。下面的命令在已有站点构建依赖的环境中执行。将 `MODEL_DIR` 设置为本地模型目录。首次构建提供语料，第二次把计算结果写入页面。

```powershell
python -m pip install numpy==2.1.2 onnxruntime==1.24.4 tokenizers==0.22.2
hugo --minify --environment ai-pixel-world --destination public/themes/ai-pixel-world --baseURL https://1byteone.github.io/themes/ai-pixel-world/
python -X utf8 scripts/build-pixel-similarity.py "$env:MODEL_DIR"
hugo --minify --environment ai-pixel-world --destination public/themes/ai-pixel-world --baseURL https://1byteone.github.io/themes/ai-pixel-world/
```

生成器读取双语首页的 `#pw-corpus`。ONNX 输入为 int64 的 `input_ids` 和 `attention_mask`，逐条编码，最大长度 256。将 `sentence_embedding` 做 L2 归一化后取点积，输出保留五位小数。修改题目时同时调整脚本中的分词。提交生成的 `data/pixel_similarity.json`，模型文件留在本地。

| 本次导出的文件 | SHA-256 |
| --- | --- |
| model.onnx | f84251230831afb359ab26d9fd37d5936d4d9bb5d1d5410e66442f630f24435b |
| model.onnx_data | 1eebfb28493f67bba03ce0ef64bfdc7fc5a3bd9d7493f818bb1d78cd798416b4 |
| Constant_7_attr__value | cdf16f72c5d07b36484056e601ed9687f78477e5d85cee85a34f2406b7fb5906 |
| tokenizer.json | 6710678b12670bc442b99edc952c4d996ae309a7020c1fa0096dd245c2faf790 |

完整 Pages 站点构建好后，安装 Playwright 和 Chrome，运行 `python scripts/verify-theme-pages.py` 及 `python scripts/validation/check-pixel-world.py`。浏览器测试会独立重算关键词和 RRF，核对双语各十题的展示顺序、分值与引用链接。
