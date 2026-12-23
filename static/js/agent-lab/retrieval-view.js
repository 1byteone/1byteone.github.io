import { node, table } from "./render.js";
import { methods, summarize } from "./hybrid.js";

function fold(label, ...children) {
  const details = node("details");
  details.append(node("summary", label), ...children);
  return details;
}

function rank(list, slug) {
  return list.findIndex(hit => hit.slug === slug) + 1;
}

function trace(rankings, keys, slug) {
  return keys.map(key => rank(rankings[key], slug) || "—");
}

const scoreLabels = { bm25: "BM25 分", dense: "文章余弦", rrf: "融合分", rerank: "段落余弦" };

function rankChart(rankings, options, initial) {
  const chart = node("div");
  chart.className = "ir-chart";
  const label = node("label", "追踪一篇笔记");
  const choice = node("select");
  const bars = node("div");
  for (const row of rankings.rrf) choice.add(new Option(row.title, row.slug));
  if (initial) choice.value = initial;
  function paint() {
    const slug = choice.value;
    const contributions = [];
    bars.replaceChildren();
    for (const [key, list] of Object.entries(rankings)) {
      const n = rank(list, slug);
      const line = node("div");
      const track = node("span");
      const bar = node("i");
      bar.style.width = (n ? 100 / n : 0) + "%";
      track.append(bar);
      line.append(node("span", methods[key]), track, node("strong", n ? "第 " + n + " 名" : "未入榜"));
      bars.append(line);
      if (key === "bm25" || key === "dense") contributions.push(n ? 0.5 / (options.constant + n) : 0);
    }
    const total = contributions[0] + contributions[1];
    bars.append(node("small", "融合分 " + contributions.map(v => v.toFixed(6)).join(" + ")
      + " ≈ " + total.toFixed(6) + "。条长表示名次的倒数。"));
  }
  label.append(choice);
  chart.append(label, bars);
  choice.addEventListener("change", paint);
  paint();
  return chart;
}

function citation(hit, i, key, rankings, keys) {
  const { slug, title, paragraph, offset, score, matches } = hit;
  const block = node("div");
  block.className = "evidence";
  const link = node("a", "[" + (i + 1) + "] " + title);
  link.href = document.body.dataset.labHome + "blog/" + slug + "/";
  const source = node("a", "定位摘录 ↗");
  source.href = link.href + "#:~:text=" + encodeURIComponent(paragraph).replaceAll("-", "%2D");
  const scoreText = scoreLabels[key] + " " + score.toFixed(key === "rrf" ? 6 : 3);
  const meta = node("div");
  meta.className = "ir-source";
  meta.append(node("small", "语料第 " + (offset + 1) + " 段 · " + scoreText), source);
  block.append(link, node("p", paragraph), meta);
  if (matches) block.append(node("small", "匹配词　" + matches.join(" / ")));
  if (keys.length > 1) {
    const positions = trace(rankings, keys, slug);
    block.append(node("small", "BM25 " + positions[0] + " ＋ 向量 " + positions[1]
      + "　→　RRF " + positions[2] + "　→　重排 " + positions[3]));
  }
  return block;
}

export function renderSearch(body, result, strategy, options, live, warning, negative) {
  const { rankings, exact, matched } = result;
  const keys = Object.keys(rankings);
  const flow = node("div");
  flow.className = "rank-flow";
  const evidence = node("div");
  const info = node("p", warning || (exact
    ? "固定题 · BGE-M3 离线编码。浏览器计算余弦、融合名次和段落重排。"
    : matched.length ? "自定义 · 用含「" + matched.join("、") + "」的段落向量估算问题方向，依赖原文用词，未运行编码模型。"
    : "自定义 · 没有可用于估算向量的正文词。"));
  body.append(info, flow);
  if (negative) body.append(node("p", "这道题在题集中标为无答案。若有返回，可以检查哪些词或段落引起了误匹配。"));
  const selected = rankings[strategy.value] ? strategy.value : "bm25";
  const hits = key => rankings[key].slice(0, options.k);
  function show(key) {
    for (const button of flow.children) button.setAttribute("aria-pressed", String(button.dataset.key === key));
    const rows = hits(key);
    evidence.replaceChildren(node("h4", methods[key] + " · 引用 " + rows.length + " 篇"));
    if (!rows.length) {
      evidence.append(node("p", "没有匹配的正文。请换用原文里的术语，或降低余弦下限。本次没有调用模型。"));
    }
    rows.forEach((row, i) => evidence.append(citation(row, i, key, rankings, keys)));
  }
  for (const key of keys) {
    const button = node("button");
    button.type = "button";
    button.dataset.key = key;
    button.disabled = live;
    button.append(node("span", methods[key]), node("strong", rankings[key].length + " 篇"));
    button.addEventListener("click", () => { strategy.value = key; show(key); });
    flow.append(button);
  }
  if (keys.length > 1 && rankings.rrf.length) {
    const union = new Map(keys.flatMap(key => hits(key).map(row => [row.slug, row.title])));
    const rows = [...union].map(([slug, title]) => [title, ...trace(rankings, keys, slug)]);
    const movement = table(["笔记", ...keys.map(k => methods[k])], rows);
    movement.className = "ir-ranks";
    const lead = live ? "本机生成使用已选引用，切换策略请重新运行。" : "点上方策略切换原文。数字为候选篇数。";
    body.append(fold("追踪名次变化 · 对照前 " + options.k + " 篇",
      rankChart(rankings, options, hits(selected)[0]?.slug),
      node("p", lead + "横线表示未入该榜。BM25 看正文词频，向量榜比较标题和开头与问题的相似度。"),
      node("p", "每路取前 " + options.depth + " 篇。RRF 按每路 0.5 / (" + options.constant
        + " + 名次) 求和。融合榜前 " + options.depth + " 篇按最高段落余弦重排。向量榜与重排榜下限均为 " + options.threshold + "。"),
      movement, node("p", "BM25 引用词频得分最高的段落，其他策略引用余弦最高的段落。定位摘录需要浏览器支持文本片段。")));
  }
  body.append(evidence);
  show(selected);
  return hits(selected);
}

export function renderMetrics(body, results, k, docs, replay) {
  const controls = node("div");
  controls.className = "lab-actions ir-toggle";
  const view = node("div");
  const titles = new Map(docs.map(d => [d.slug, d.title]));
  const keys = Object.keys(methods);
  function draw(count) {
    for (const button of controls.children) button.setAttribute("aria-pressed", String(+button.value === count));
    const sample = results.slice(0, count);
    const scores = keys.map(key => summarize(sample.map(row => row.scores[key])));
    const { total, negatives } = scores[0];
    const summary = table(["策略", "Recall", "MRR", "NDCG", "首位"], scores.map((s, i) =>
      [methods[keys[i]], ...[s.recall, s.mrr, s.ndcg].map(x => x.toFixed(3)), s.top + "/" + total]));
    summary.className = "ir-metrics";
    view.replaceChildren(node("h4", "前 " + k + " 篇 · " + total + " 道有标注答案的题"), summary);
    if (negatives) view.append(node("p", "无答案题返回空榜　" + keys.map((key, i) =>
      methods[key] + " " + scores[i].empty + "/" + negatives).join(" · ")));
    view.append(fold("计算口径与样本限制",
      node("p", "三项指标都截到 K = " + k + "，逐题计算再等权平均。Recall 看相关笔记找回比例，MRR 取首篇相关笔记的名次倒数，未命中记零。首位列统计第一名就命中的题数。"),
      node("p", "预设标注为直接相关 2、部分相关 1，未标注按 0 计算。NDCG 将 (2 的相关等级次方 − 1) 除以 log₂(名次 + 1)，求和后与理想排序相比。"),
      node("p", "无答案题单列，不参与均值。原七题每题只指定一篇。小样本用于检验这批笔记，不能代表任意新问题的表现。")));
    const rows = sample.map(({ q, grades, scores }) => {
      const labels = keys.map(key => {
        const score = scores[key];
        return score.empty === undefined ? score.first || "—" : score.empty ? "空" : "有";
      });
      return [q, ...labels];
    });
    const matrix = table(["问题", ...keys.map(key => methods[key])], rows);
    matrix.className = "ir-ranks";
    sample.forEach(({ q, grades }, i) => {
      const button = node("button", q);
      button.type = "button";
      button.addEventListener("click", () => replay(q));
      const targets = Object.entries(grades).map(([slug, grade]) => titles.get(slug) + " (" + grade + ")");
      matrix.tBodies[0].rows[i].cells[0].replaceChildren(button, fold("标注", node("small", targets.join(" / ") || "无答案")));
    });
    view.append(node("h4", "逐题查看首篇相关笔记的名次"),
      node("p", "点击问题复跑。横线表示前 " + k + " 篇未命中。无答案题只看有无返回。"), matrix);
  }
  for (const [n, title] of [[results.length, "全部 " + results.length + " 题"], [7, "4.1 原七题"]]) {
    const button = node("button", title);
    button.type = "button";
    button.value = n;
    button.addEventListener("click", () => draw(n));
    controls.append(button);
  }
  body.append(controls, view);
  draw(results.length);
}
