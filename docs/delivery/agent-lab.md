# Agent 实战实验室

[打开实验室](https://1byteone.github.io/agent-lab/)。八个实验共用同一份中文内容。切换主题时只保留实验编号，编辑过的 JSON、调度步骤和回执都留在当前页面内存中。没有脚本时可以阅读问题、结论和原文。

| 地址片段 | 操作 | 应观察到的结果 |
| --- | --- | --- |
| `#rag` | 南昌、2025 年，先取两条，再取三条 | 先截断会漏掉 B，放宽到三条才找回。先过滤时两次都能找到 B |
| `#tools` | 在响应中分别填入 0、false、66 | 只有 0 可以显示为 0%，后两项返回 BAD_VALUE |
| `#agents` | 让检索首次超时，运行到底 | 档案执行一次，检索执行两次。按页合并得到 p7、p8、p9 |
| `#recovery` | 远端已提交、本地尚未存回执时中断，重启 | 按请求编号收两封，按业务键唯一写入并回查只收一封 |
| `#trace` | 拖动时间尺，查看 B 的客户端与服务端记录 | 650 ms 时可选标题，终点只有两次请求拿到了标题。两个时钟各算各的 |
| `#prompt` | 输入「下雨后番茄怎么了」，比较 A、B 在何处命中 | A 走诊断，B 命中「下雨」走工具。将「诊断：下雨后」提前可改变结果 |
| `#cost` | 用默认点数比较一轮和两轮，尝试零份验收 | 两轮从 28.80 点降至 22.95 点。只跑一轮时写入缓存反而多花 2.25 点 |
| `#eval` | 点击 D1 回到提示词，修改候选并复测 | 由 7/8 且有一题退步变为 8/8。可另加一道自定义题并在本机导出报告 |

## 对照和评测

题库来自[路由回归笔记](https://1byteone.github.io/blog/agent-eval-diff/)。八道题的默认基线逐项核对了 [CropWise 路由函数](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/query_router.py)，候选增加「下雨」优先走工具的判断。为了便于读者修改，实验只提取了所需的关键词规则。自定义问句不保证与完整路由器一致。

两份提示词各按行匹配，允许工具、诊断、拆解、通用四种动作。最后一行保留「问题：{{问题}}」。右侧可复制完整提示词。浏览器只计算字面匹配，不推断语义。最低正确率与退步拦截独立判断，导出的 JSON 会包含编辑的模板和题目。切换主题、刷新页面都会重置本地编辑。

成本按千 Token 的虚拟点数计算，普通输入与前缀互斥，首轮写入、后续读取。所有轮次的输出都计费。按百分之一点设置单价，内部以十万分之一点为单位计算总额。

检索按 [CropWise 的 RRF 函数](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/rrf_fusion.py) 的等权默认参数计算，文档编号代表固定身份。地点和日期的练习来自[田间复核](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/frontend/app/crop-diagnosis/page.tsx)。通知实验从[灵犀写作的大纲确认](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/controller/ArticleController.java#L185-L218)延伸。天气接口、分支输出、数据库提交和重启均使用浏览器内的教学样本。页面不运行向量库、LangGraph 或模型服务。

## 维护与验证

- 在 `data/agent_lab.yaml` 维护场景、专题章节和文章 slug。标题从已发布文章获取，每篇笔记只归属一个实验。下架的文章在构建时跳过并给出警告。
- Hugo 生成专题和独立主题的页面，向 `catalog/agent-lab.json` 输出文章到实验的映射。Termfolio 在服务端读取映射，拼接带主题前缀的返回地址。英文目录链接到同一主题的中文实验室。
- `static/js/agent-lab/` 下的 `core.js` 与 `analysis.js` 负责计算，`ui.js` 和 `workbench.js` 处理表单，共用 `render.js`。用 Node 22 运行 `node --test scripts/validation/agent-*.test.mjs`。
- 完成 Pages 的主题构建和独立导出后，运行 `python scripts/verify-theme-pages.py` 检查链接，运行 `python scripts/validation/check-journal.py` 验证触控、异常输入、复位、切换主题和文章回跳。

## 主图

2026-12-19 使用内置 ImageGen 为实验室生成海岸信号室插画，无外部输入图。原始 PNG 为 1902 × 827，使用 FFmpeg 的 libwebp 按质量 86 编码，保留原始尺寸。网页和分享预览使用 `static/media/agent-lab/signal-room.webp`。原图和提示词随交付包保留。

<details><summary>生成提示词</summary>

Use case: editorial illustration. A sophisticated wide 2.3:1 horizontal hand-carved Japanese woodblock print for a Chinese engineer’s practical agent systems laboratory. Cinematic close view INTO the open window of an old coastal railway signal cabin converted to a field research desk. Along the sill in the foreground: a brass magnifying glass angled over fanned cream index cards with small ink drawings of rice leaves on left, a vintage green relay telegraph machine with two reels of punched paper tape converging into one feed in center, a sealed ivory envelope with a vermilion wax seal resting at right. On the window ledge a glass rain gauge. Beyond the window, luminous jade rice paddies terraced down to a blue bay, a tiny red electric train on an arched coastal viaduct, and white lighthouse with red cap on a headland on far right. Delicate pine branch framing the upper left. Intentional simple composition, easy to read at small size. Warm slanting afternoon light, bold deep blue pine ink shapes, parchment sky, muted turquoise, vermilion accents and intricate precise carved hatching on warm textured washi paper, crisp graphic silhouettes with expressive ink grain. Premium full bleed panorama. All main props within central 70% height. Absolutely no lettering, no characters, no numbers, no pseudo-text, no logo, no framing border, no diagrams, no UI, no robot.

</details>
