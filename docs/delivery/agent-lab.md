# Agent 实战实验室 5.0

[打开实验室](https://1byteone.github.io/agent-lab/)。23 个实验共用同一份中文内容，关联 63 篇笔记。知识库独立收录 63 篇已发布的中文 Agent 工程笔记，实验关联只决定文章回跳位置。切换主题时只保留实验编号，编辑过的 JSON、调度步骤和回执都留在当前页面内存中。没有脚本时可以阅读问题、结论和原文。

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
| `#inference` | 从 Prompt 对照带入 B 版，先跑规则，再选本机模型 | 直接比较关键词和模型结果。非单一动作一律拦截 |
| `#stream` | 依次尝试停止、断流、长度截断和正常结束 | 保留已到达的片段，只有明确的 stop 计作完成。按行去重独立展示 |
| `#mcp` | 发现工具，尝试把 12 改成字符串，再查 A 区天气 | 第二页使用空字符串游标。无效编号在发送前被拒绝，0% 降雨概率有效 |
| `#flow` | 把过滤移到前面，启用中断，运行到底再重试 | 保留引用 B，只有检查节点运行两次。可修改分支终点或加入针对南昌 2025 年的大纲复核 |
| [#knowledge](https://1byteone.github.io/agent-lab/#knowledge) | 点「配图并发」，展开「追踪名次变化」，再评测原七题 | 配图调度在向量榜第 3、融合榜第 5、重排榜第 1。点标题沿当前主题阅读，无命中时跳过生成 |
| [#compare](https://1byteone.github.io/agent-lab/#compare) | 先用规则跑八题，再用两个本机模型跑 W1 与 D1 | 规则 A 答对 5 题、B 答对 7 题。B 在 D1 退步，模型表现需另测 |
| [#dag](https://1byteone.github.io/agent-lab/#dag) | 选择先过滤，单步后运行整图。再点截断、筛选连回上游 | 第一次交稿引用 B，连回上游后报环。移除新连线可以复跑 |
| [#monitor](https://1byteone.github.io/agent-lab/#monitor) | 停止一次流式输出，再按状态筛选，导出 JSON | 「已停止」与「失败」分开。清空按钮清除整页记录，复位只重置筛选 |

## 4.1 工程演练

这七项均使用浏览器内的固定样本。调整参数即时更新结果，点击运行才记入本页监控。复位时不会增加记录。

| 实验 | 试一试 | 核对结果 |
| --- | --- | --- |
| [偏好继承](https://1byteone.github.io/agent-lab/#memory-scope) | 七号改成正式，默认改成简短，再撤销七号覆盖 | 继承最新默认会变成简短，固定快照回到平实 |
| [缓存隔离](https://1byteone.github.io/agent-lab/#cache-scope) | 保持转出，依次选择四种缓存键 | 四次查询中的错误数依次为 3、2、1、0 |
| [公平排队](https://1byteone.github.io/agent-lab/#fair-queue) | 甲交八篇，第一篇改成八秒 | 顺序取稿时乙等十五秒，轮流取稿等八秒 |
| [配图调度](https://1byteone.github.io/agent-lab/#image-capacity) | 三篇按 4、1、1 分图，A 从三个名额减到两个 | 八秒一起交稿变成第 10、12、12 秒分别交稿 |
| [设备时效](https://1byteone.github.io/agent-lab/#device-freshness) | 对比整组覆盖、后到覆盖、按采集时间 | 六种顺序分别通过 0、3、6 种，时间戳按属性显示 |
| [封面迁移](https://1byteone.github.io/agent-lab/#cover-migration) | 旧版写入帆船，先只补空值，再重读核对 | 编号始终全满，分歧从一份变为零 |
| [执行预算](https://1byteone.github.io/agent-lab/#wasm-fuel) | 500 格先算 41 行，再算 42 行 | 先返回 82 件，随后中断留空。使用笔记里的固定循环估算式，浏览器不运行 Wasmtime |

## 5.0 混合检索与评测

打开[笔记知识库](https://1byteone.github.io/agent-lab/#knowledge)，点击「配图并发」。在默认设置下，关键词榜前三篇都提到写作助手，却没有配图调度。展开「追踪名次变化」，可以看到目标笔记从向量榜得到 0.5 / 63 分，进入融合榜前十。逐段比较后，直接写到「给 A 的公共队伍加一个名额限制」的段落把它带到了第一名。点「定位摘录」可在支持文本片段的浏览器中定位，若主题分段方式不同，仍可打开文章核对引文。

### 问题怎样变成向量

Hugo 从已发布中文 `agent-*` 文章提取 729 段正文。首次检索或评测按需读取根站的 `/catalog/agent-corpus.json` 和 `/catalog/agent-vectors.bin`，后续查询复用页面内存。加载公开索引时不上传提问。运行监控把批量评测记为一条，导出不含题目或答案。

- [题集](../../data/agent_queries.json)的 16 个问题、63 篇文章及 729 段正文由本机 BGE-M3 编码。去除问题首尾空白后精确匹配才使用预计算问题向量。离线输入依次为标题加正文、标题加单段、原始问题。标题和每一段之间用换行分隔。每行最多 256 个 token。1024 维向量逐行对称量化到 int8，浏览器解码后做 L2 归一化。权重不随站点发布。
- 自定义问题由浏览器估算向量。按相邻双汉字和英文术语切词，对每个命中词取包含该词的正文段落向量均值，按 `ln(1 + 总段数 / 包含该词的段数)` 加权求和，最后归一化。没有共同用词时无法外推。该方法有词面偏差，不能把固定题表现推及自由提问。可选 Ollama 只负责读引用生成回答。
- 关键词沿用 4.1 的段落 BM25 和标题加权，每篇留最佳匹配。向量榜按文章余弦排序。两路各取 N 篇，每个入榜文档贡献 `0.5 / (常数 + 名次)`，分数相加得到 RRF。只对融合榜前 N 篇按最高段落余弦重新排序，同分沿用融合顺序。向量召回与段落重排分别应用余弦下限。这里使用双编码器的余弦相似度，未运行交叉编码器。BM25 引用词频得分最高段，其余策略引用段落余弦最高段。

### 如何复测

初始设置为每路 10 篇、常数 60、余弦下限 0.40、K = 3。前七题从 4.1 原样保留，每题一篇预选目标。扩展集加入术语、改写、多相关及无答案对照。第 1 至 14 题按题等权平均，直接相关为 2，部分相关为 1，未标注为 0。Recall 为前 K 相关篇数除以全部标注相关篇数。MRR 取前 K 首个相关名次的倒数，未命中计零。NDCG 按 `(2^等级 - 1) / log2(名次 + 1)` 累加，再除以同一 K 的理想值。无答案两题单列，标注不参与排序。

| 策略 | 原七题首位 | 原七题前三 | 14 题 Recall@3 | MRR@3 | NDCG@3 | 无答案返回空榜 |
| --- | --- | --- | --- | --- | --- | --- |
| BM25 | 3/7 | 5/7 | 0.762 | 0.690 | 0.689 | 0/2 |
| 向量 | 5/7 | 6/7 | 0.905 | 0.881 | 0.881 | 1/2 |
| RRF | 5/7 | 6/7 | 0.869 | 0.881 | 0.874 | 0/2 |
| 重排 | 6/7 | 7/7 | 0.940 | 0.929 | 0.906 | 1/2 |

配图和脚本题在重排后升至第一。偏好继承题从第一退到第二，护照换发仍召回无关段落。可改余弦下限再跑一轮，比较有答案题漏检与无答案题误召回。样本规模和标注范围有限，首位命中也不能保证引用足够回答问题。

### 索引更新

公开正文、标题、路径、顺序或问题变化会使快照失效。网页核验输入和二进制载荷的 SHA-256，过期或受损时继续用最新语料跑 BM25，停用对照评测，下一次检索会重试。只有标注等级变化时可沿用向量。没有入库的私人草稿不参与编码。使用与 [Pixel Lab](pixel-retrieval.md) 相同的本机 ONNX 导出与文件指纹。在仓库根目录构建后执行下列命令。

```powershell
python -m pip install numpy==2.1.2 onnxruntime==1.24.4 tokenizers==0.22.2
hugo --minify
python -X utf8 scripts/build-agent-vectors.py "$env:MODEL_DIR" --probe
python -X utf8 scripts/build-agent-vectors.py "$env:MODEL_DIR" --checkpoint "$env:TEMP/agent-vectors"
hugo --minify
node scripts/validation/benchmark-agent.mjs
```

生成器仅处理公开构建结果。可选断点目录按输入和本机模型文件时间戳隔离，保留在仓库外。发布 `assets/data/agent-vectors.bin` 和题集即可。主站负责发布二进制文件，各主题共享根站路径。浏览器计算见 `hybrid.js`，排名和评测面板见 `retrieval-view.js`。基准脚本输出完整汇总和逐题前三，可将第一个参数设为其他构建的 `catalog` 路径。

## 从笔记到运行记录

**可选生成**　选择本机模式后，问题最多 180 个字符，附带最多 4 段原文，每段取前 280 个字符。可展开核对实际提示词。页面只检查有无正文和引用编号是否在范围内，仍需对照原文判断答案。更换主题或刷新会丢弃索引和表单状态。

**同题对比**　两个模型使用相同分类提示和同一套题，逐题交换先后顺序，串行调用。模型加载和切换都计入耗时。一轮最多 5 分钟。答错、格式错误、请求失败、截断分开计数，分母固定为所选题数，停止后未判定的题单独提示。单题和两题适合检查接线，不能据此给模型排名。规则演练只使用内置 A、B，不读取其他实验里编辑的模板。

**画布**　固定的六个节点复用田间检索样本，按依赖执行。点两个节点增删有向边，方向键移动焦点所在节点，Esc 取消选点。移动仅调整位置，改线或改条件会清空执行进度。重叠时退回原位。提交前检查连线和环，交稿时还会检查地区、年份及条数。画布不调用外部工作流服务。

**运行口径**　监控记录实验 09 至 15 的运行、发现工具、读取模型列表，以及 17 至 23 的手动运行。只保留本页最近 50 次操作，切换实验会中止未完成的请求。一次批量评测计一条，单步执行每点一次计一条。完成表示操作正常结束，答题正确性另看评测。P95 取筛选后已结束操作按耗时升序的第 `ceil(0.95 × n)` 项，含停止和失败。平均首段只统计收到正文的操作。正文块数与模型报告的输出 Token 分开记录，缺少报告显示为横线。导出仅含筛选后的计数、耗时、序号、操作、来源和状态，不含问题、回答、模型名或配对码。实验 08 的评测报告另含模板和题目。

## 接入本机

默认演练只在浏览器内计算，知识库按需加载公开段落。GitHub Pages 分发静态文件，不托管模型或工具服务。要连接本机，请在使用浏览器的同一台电脑上操作。

1. 安装 Node.js 22 或更新版本。在实验 09、10、11、13 或 14 选择本机模式，下载并检查 [station.mjs 的源码](../../static/js/agent-lab/station.js)。下载文件名为 `station.mjs`。在下载目录运行 `node station.mjs`，保持终端打开。也可以在仓库根目录用 Node 22.19 运行 `node static/js/agent-lab/station.js`。
2. 把新配对码填到当前实验。每个实验独立配对，刷新、复位或切回演练会清空对应输入。如果浏览器询问本地网络权限，只对信任的站点允许。无法使用回环连接时，请切回演练。不会自动改用外部服务。
3. 调试 MCP 无需模型。点「发现只读工具」，核对参数后点「调用所选工具」。助手在 `http://127.0.0.1:18417/mcp` 实现 [MCP Streamable HTTP](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) 的无状态 JSON 响应子集，固定协商 2025-11-25。可用兼容客户端和 Bearer 配对码连接。支持初始化、ping、[工具发现与调用](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)。只有两个只读教学工具，数据为样本，不读取实际稿件或实时天气。内存模式经过同一分发函数，不发送 HTTP 请求。
4. 推理需要另行启动本机 Ollama 并提前安装对话模型。可用 `ollama list` 检查，若要下载小模型，可自行运行 `ollama pull qwen2.5:0.5b`。助手只访问 `127.0.0.1:11434`，从[已安装列表](https://docs.ollama.com/api/tags)排除标记为远程的模型，不提供拉取、删除或任意转发接口。可在启动 Ollama 前设置 `OLLAMA_NO_CLOUD=1`。点击「读取本机模型」，选择模型，再运行。双模型评测还需另一个不同的本机对话模型，例如 `ollama pull qwen2:0.5b`。配对码只发给助手，不转发给模型。不要输入密钥或隐私数据。
5. [Ollama 对话](https://docs.ollama.com/api/chat)使用 NDJSON 流。每次调用仅一条用户消息，最多生成 384 Token，单次最多等待 90 秒。停止会取消浏览器读取和上游请求，已经发生的计算仍会消耗资源。首段时间从点击运行开始，以首段非空正文到达为准。块数独立于模型报告的 Token 数。试算链接只带入用量，沿用成本实验的虚拟点数单价。
6. 使用后按 Ctrl+C 停止助手，旧配对码随即失效。服务只监听回环地址，浏览器来源限正式站点。本地开发时可显式传入单个回环来源，例如 `node station.mjs http://127.0.0.1:1313`。请勿将助手暴露到公网。

工作流只在当前页面内运行。节点可调顺序、可增删大纲复核、可选分支终点。检查点保存在内存，编辑流程会使旧检查点失效。流程不自动调用模型，也不会发送稿件。

## 对照和评测

题库来自[路由回归笔记](https://1byteone.github.io/blog/agent-eval-diff/)。八道题的默认基线逐项核对了 [CropWise 路由函数](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/query_router.py)，候选增加「下雨」优先走工具的判断。为了便于读者修改，实验只提取了所需的关键词规则。自定义问句不保证与完整路由器一致。

两份提示词各按行匹配，允许工具、诊断、拆解、通用四种动作。最后一行保留「问题：{{问题}}」。右侧可复制完整提示词。浏览器只计算字面匹配，不推断语义。最低正确率与退步拦截独立判断，导出的 JSON 会包含编辑的模板和题目。切换主题、刷新页面都会重置本地编辑。

成本按千 Token 的虚拟点数计算，普通输入与前缀互斥，首轮写入、后续读取。所有轮次的输出都计费。按百分之一点设置单价，内部以十万分之一点为单位计算总额。

检索按 [CropWise 的 RRF 函数](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/backend/retrieval/rrf_fusion.py) 的等权默认参数计算，文档编号代表固定身份。地点和日期的练习来自[田间复核](https://github.com/1byteone/agri-qa-assistant/blob/30b9d37468999f199d86ce0eb54570e95f06aaae/frontend/app/crop-diagnosis/page.tsx)。通知实验从[灵犀写作的大纲确认](https://github.com/1byteone/ai-passage-creator-demo/blob/9a7dbf1ff58ec68115f2c0c7310b680b2febe370/src/main/java/com/yupi/template/controller/ArticleController.java#L185-L218)延伸。天气接口、分支输出、数据库提交和重启均使用浏览器内的教学样本。这些演练不需要向量库、LangGraph 或模型服务。

## 维护与验证

- 在[本机工作室](content-studio.md)选择「实战实验」维护场景文案和所属路线。文章页头的 `agent_lab` 指定实验，`agent_project` 指向案例，可分别留空。实验面板只展示公开文章和对应项目。未知关联会阻止构建。
- Hugo 生成专题和独立主题的页面，向 `catalog/agent-lab.json` 输出文章到实验的映射。Termfolio 在服务端读取映射，拼接带主题前缀的返回地址。英文目录链接到同一主题的中文实验室。
- `static/js/agent-lab/` 下的 `fieldwork.js` 负责 4.1 的七项工程演练，`core.js` 与 `analysis.js` 负责基础计算，`ui.js` 和 `workbench.js` 处理表单，共用 `render.js`。`flow.js` 负责工作流，`knowledge.js` 和 `research.js` 负责检索与同题评测，`dag.js` 负责画布和拓扑执行，`monitor.js` 管理本页记录，`console.js` 处理新实验的交互，`runtime.js` 负责协议与流解析，`station.js` 提供可下载的本机助手和只读样本。用 Node 22 运行 `node --test scripts/validation/agent-*.test.mjs`。
- 完成 Pages 的主题构建和独立导出后，在已安装 PyYAML 的工作室环境运行 `python scripts/verify-theme-pages.py`，逐主题比对笔记页头、章节顺序、实验内的原文链接和项目入口，运行 `python scripts/validation/check-journal.py` 验证触控、异常输入、复位、切换主题和文章回跳。

## 主图

2026-12-19 使用内置 ImageGen 为实验室生成海岸信号室插画，无外部输入图。原始 PNG 为 1902 × 827，使用 FFmpeg 的 libwebp 按质量 86 编码，保留原始尺寸。网页和分享预览使用 `static/media/agent-lab/signal-room.webp`。原图和提示词随交付包保留。

<details><summary>生成提示词</summary>

Use case: editorial illustration. A sophisticated wide 2.3:1 horizontal hand-carved Japanese woodblock print for a Chinese engineer’s practical agent systems laboratory. Cinematic close view INTO the open window of an old coastal railway signal cabin converted to a field research desk. Along the sill in the foreground: a brass magnifying glass angled over fanned cream index cards with small ink drawings of rice leaves on left, a vintage green relay telegraph machine with two reels of punched paper tape converging into one feed in center, a sealed ivory envelope with a vermilion wax seal resting at right. On the window ledge a glass rain gauge. Beyond the window, luminous jade rice paddies terraced down to a blue bay, a tiny red electric train on an arched coastal viaduct, and white lighthouse with red cap on a headland on far right. Delicate pine branch framing the upper left. Intentional simple composition, easy to read at small size. Warm slanting afternoon light, bold deep blue pine ink shapes, parchment sky, muted turquoise, vermilion accents and intricate precise carved hatching on warm textured washi paper, crisp graphic silhouettes with expressive ink grain. Premium full bleed panorama. All main props within central 70% height. Absolutely no lettering, no characters, no numbers, no pseudo-text, no logo, no framing border, no diagrams, no UI, no robot.

</details>
