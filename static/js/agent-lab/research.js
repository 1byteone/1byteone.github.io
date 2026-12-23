import { node, table } from "./render.js";
import { connect } from "./console.js";
import { consume } from "./runtime.js";
import { buildIndex, evidencePrompt, citationCheck, comparePrompt, suite, ruleAnswer, grade, breakdown } from "./knowledge.js";
import { readVectors, retrieve, evaluate, methods } from "./hybrid.js";
import { renderSearch, renderMetrics } from "./retrieval-view.js";

let index, docs, vectors;
async function load(signal, cases) {
  const options = { signal, credentials: "omit", redirect: "error", cache: "no-cache" };
  if (!index) {
    try {
      const result = await fetch("/catalog/agent-corpus.json", options);
      if (!result.ok) throw new Error();
      const data = await result.json();
      signal.throwIfAborted();
      index = buildIndex(data);
      docs = data;
    } catch {
      signal.throwIfAborted();
      throw new Error("未能读取本站笔记，请检查网络后重试。");
    }
  }
  if (!vectors) {
    let reason = "向量文件加载失败";
    try {
      const response = await fetch("/catalog/agent-vectors.bin", options);
      if (!response.ok) throw new Error();
      const buffer = await response.arrayBuffer();
      reason = crypto.subtle ? "索引过期或损坏" : "当前环境无法校验索引";
      const search = await readVectors(buffer, docs, cases.map(row => row.q));
      signal.throwIfAborted();
      vectors = search;
    } catch {
      signal.throwIfAborted();
      return reason;
    }
  }
}

export function knowledge(form, out, submit) {
  const { query, limit, mode, model, sample, strategy, depth, constant, threshold } = form.elements;
  const cases = Array.from(sample.options).slice(1).map(o => ({ q: o.value, grades: JSON.parse(o.dataset.grades) }));
  const settings = () => ({ k: +limit.value, depth: +depth.value, constant: +constant.value, threshold: +threshold.value });
  function ready() {
    const live = mode.value === "live";
    const selected = cases.find(row => row.q === query.value.trim());
    sample.value = selected?.q ?? "";
    submit.textContent = live ? "检索并生成" : "检索笔记";
    out.replaceChildren(node("h3", selected ? "固定题 · BGE-M3" : "自定义 · 段落向量估算"),
      node("p", selected ? "问题和笔记已离线编码。检索时下载公开语料与向量，在浏览器里计算四份排名。"
        : "输入两个以上连续汉字或英文术语。用含有这些词的段落向量加权估算，无法识别完全没有共同用词的提问。"));
    if (live) {
      out.append(node("p", "仅向本机助手发送问题和所选策略的引用，每段最多 280 个字符。"));
      return;
    }
    const samples = node("div");
    samples.className = "ir-examples";
    for (const [i, title] of [[3, "配图并发"], [6, "脚本预算"], [10, "零值与缺报"]]) {
      const button = node("button", title);
      button.type = "button";
      button.addEventListener("click", () => replay(cases[i].q));
      samples.append(button);
    }
    out.append(samples, node("h4", "检索策略怎么选？"),
      node("p", "BM25 看关键词，向量看标题和开头。RRF 合并两份名次，重排再到候选文章中逐段找证据。"),
      node("p", "选「评测题集」可以比较 Recall、MRR 和 NDCG，查看每道题是哪一步漏掉的。"));
  }
  function replay(q) {
    query.value = q;
    sample.value = q;
    submit.focus({ preventScroll: true });
    form.requestSubmit(submit);
    out.scrollIntoView({ block: "start" });
  }
  const session = connect(form, out, submit, ready);
  sample.addEventListener("change", () => {
    query.value = sample.value;
    if (!query.value) query.focus();
    ready();
  });
  for (const input of [limit, model, query, strategy, depth, constant, threshold]) input.addEventListener("input", ready);
  async function benchmark({ signal, status, body }) {
    const options = settings();
    status.textContent = "正在校验语料和向量…";
    const warning = await load(signal, cases);
    signal.throwIfAborted();
    if (warning) throw new Error(warning + "，无法比较四种策略。请重试或单独检索。");
    const results = [];
    for (const { q, grades } of cases) {
      status.textContent = "评测进度 · " + (results.length + 1) + " / " + cases.length;
      await new Promise(resolve => setTimeout(resolve, 0));
      signal.throwIfAborted();
      const { rankings } = retrieve(index, vectors, q, options);
      const scores = Object.fromEntries(Object.keys(methods).map(key =>
        [key, evaluate(rankings[key], grades, options.k)]));
      results.push({ q, grades, scores });
    }
    status.textContent = "四种策略 · 同题对照";
    renderMetrics(body, results, options.k, docs, replay);
  }
  async function run({ request, signal, status, body, live, progress }) {
    const question = query.value.trim();
    if (!question) throw new Error("请填写检索问题。");
    if (live && !model.value) throw new Error("请先读取并选择本机模型。");
    status.textContent = "正在加载笔记与检索向量…";
    const warning = await load(signal, cases);
    signal.throwIfAborted();
    const options = settings();
    const result = retrieve(index, vectors, question, options);
    status.textContent = index.size + " 篇笔记 · " + index.paragraphs + " 段正文";
    const response = node("div");
    body.append(response);
    const negative = cases.some(row => row.q === question && !Object.keys(row.grades).length);
    const message = warning && warning + "，仅显示 BM25。重新检索会重试。";
    const hits = renderSearch(body, result, strategy, options, live, message, negative);
    if (warning && live && strategy.value !== "bm25") {
      response.append(node("p", "所选策略不可用，已跳过本机生成。"));
      return "partial";
    }
    if (!hits.length || !live) return warning ? "partial" : "ok";
    const prompt = evidencePrompt(question, hits);
    const details = node("details");
    details.append(node("summary", "核对发送给本机的原文"), node("pre", prompt));
    const text = node("pre");
    text.className = "lab-text";
    const title = node("h4", model.value + " · 生成中");
    response.append(title, text, details);
    try {
      const stream = await request("chat", { prompt, model: model.value });
      const answer = await consume(stream.body, (value, count) => {
        text.textContent = value;
        progress(count);
      }, signal);
      progress(answer.count, answer.output);
      const complete = answer.reason === "stop";
      title.textContent = !complete ? "生成未完整结束" : citationCheck(answer.text, hits.length)
        ? "编号在范围内 · 请对照原文核实" : "缺少正文或有效编号 · 请勿直接采信";
      return complete ? "ok" : "partial";
    } catch (e) {
      title.textContent = "生成中断 · 下方原文仍可查看";
      throw e;
    }
  }
  return { reset: session.reset, deactivate: session.abort, run: () => session.run(run),
    all: () => session.run(benchmark, 90000, "retrievalEval") };
}

export function compare(form, out, submit) {
  const { model, second, mode, suite: choice } = form.elements;
  function ready() {
    const live = mode.value === "live";
    const list = suite(choice.value);
    out.replaceChildren(node("h3", live ? "两个模型 · " + list.length * 2 + " 次调用" : "关键词基线 A 与候选 B"),
      node("p", live ? "按题目交替先后顺序，逐个调用，记录每次耗时。计时包含加载与切换。"
        : "B 增加了「下雨」优先走工具的规则。这里没有模型推理。"),
      table(["题号", "提问", "期望"], list.map(row => [...row])));
    if (live) out.append(node("pre", comparePrompt("〈逐题替换〉")));
  }
  const session = connect(form, out, submit, ready);
  for (const el of [model, second, choice]) el.addEventListener("change", ready);
  async function run({ live, body, request, signal, progress, status }) {
    const names = live ? [model.value, second.value] : ["规则 A", "规则 B"];
    if (live && (!names.every(Boolean) || names[0] === names[1])) throw new Error("请选择两个不同的本机对话模型。");
    const list = suite(choice.value);
    const results = [[], []];
    const cards = node("div");
    const summary = node("div");
    body.append(summary, cards);
    let chunks = 0;
    let tokens = 0;
    function draw() {
      const scores = results.map(group => breakdown(group, list.length));
      const rows = scores.map((score, i) => {
        return [names[i], score.correct + "/" + score.total, score.wrong, score.invalid, score.failed, score.partial];
      });
      summary.replaceChildren(table(["来源", "正确", "答错", "格式错", "失败", "截断"], rows));
      const pending = scores[0].pending + scores[1].pending;
      if (pending) summary.append(node("p", "还有 " + pending + " 次未判定，分母按完整题单计算。"));
    }
    draw();
    for (const [i, [id, question, expected]] of list.entries()) {
      const item = node("div");
      item.className = "evidence";
      item.append(node("h4", id + " · " + question + "　期望 " + expected));
      cards.append(item);
      for (const j of i % 2 ? [1, 0] : [0, 1]) {
        signal.throwIfAborted();
        status.textContent = "第 " + (i + 1) + " / " + list.length + " 题 · " + names[j];
        const result = node("p", names[j] + " · 等待中");
        item.append(result);
        const start = performance.now();
        let answer, outcome;
        try {
          if (live) {
            const response = await request("chat", { model: names[j], prompt: comparePrompt(question) });
            const data = await consume(response.body, () => progress(++chunks), signal);
            if (Number.isSafeInteger(data.output)) {
              tokens += data.output;
              progress(chunks, tokens);
            }
            answer = data.text.trim();
            outcome = grade(answer, expected, data.reason);
          } else {
            answer = ruleAnswer(j, question);
            outcome = grade(answer, expected, "stop");
          }
        } catch (e) {
          if (signal.aborted) {
            result.textContent = names[j] + " · 已中断";
            throw e;
          }
          outcome = "失败";
          answer = e instanceof TypeError ? "连接中断" : e.message;
        }
        const ms = Math.round(performance.now() - start);
        result.textContent = names[j] + " · " + outcome + (live ? " · " + ms + " ms" : "") + "　" + answer;
        results[j].push(outcome);
        draw();
      }
    }
    const incomplete = results.flat().filter(g => ["失败", "未完成"].includes(g)).length;
    status.textContent = (live ? "本机模型" : "规则演练") + " · " + list.length + " 题 · "
      + (incomplete ? incomplete + " 次未完成" : "已完成");
    return results.flat().every(g => g === "失败") ? "failed" : incomplete ? "partial" : "ok";
  }
  return { reset: session.reset, deactivate: session.abort, run: () => session.run(run, 300000) };
}
