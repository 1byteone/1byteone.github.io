import { node, table } from "./render.js";
import { connect } from "./console.js";
import { consume } from "./runtime.js";
import { buildIndex, evidencePrompt, citationCheck, comparePrompt, suite, ruleAnswer, grade, breakdown } from "./knowledge.js";

let index;
async function corpus(signal) {
  if (!index) {
    try {
      const result = await fetch("/catalog/agent-corpus.json", { signal, credentials: "omit", redirect: "error" });
      if (!result.ok) throw new Error();
      const data = await result.json();
      signal.throwIfAborted();
      index = buildIndex(data);
    } catch (e) {
      signal.throwIfAborted();
      throw new Error("未能读取本站笔记，请检查网络后重试。");
    }
  }
  return index;
}

export function knowledge(form, out, submit) {
  const { query, limit, mode, model } = form.elements;
  function ready() {
    const live = mode.value === "live";
    submit.textContent = live ? "检索并生成" : "检索笔记";
    out.replaceChildren(node("h3", live ? "检索原文 → 本机生成" : "在公开笔记中查找证据"),
      node("p", live ? "只发送问题与每篇命中段落的前 280 个字符。不自动发送到外部服务。"
        : "输入两字以上的关键词或英文术语。可以试试以下问题。"));
    const samples = node("div");
    samples.className = "lab-actions";
    for (const text of ["MCP 空游标", "重复投递", "上下文压缩", "RRF 融合"]) {
      const button = node("button", text);
      button.type = "button";
      button.addEventListener("click", () => { query.value = text; query.focus(); });
      samples.append(button);
    }
    out.append(samples);
  }
  const session = connect(form, out, submit, ready);
  for (const input of [limit, model, query]) input.addEventListener("input", ready);
  async function run({ request, signal, status, body, live, progress }) {
    const question = query.value.trim();
    if (!question) throw new Error("请填写检索问题。");
    if (live && !model.value) throw new Error("请先读取并选择本机模型。");
    status.textContent = "正在检索笔记…";
    const store = await corpus(signal);
    signal.throwIfAborted();
    const hits = store.search(question, +limit.value);
    const heading = store.size + " 篇 · " + store.paragraphs + " 段 · 命中 " + hits.length + " 篇";
    status.textContent = heading;
    if (!hits.length) {
      body.append(node("p", "没有匹配的正文。试着换用文章里的关键词。本次没有调用模型。"));
      return;
    }
    const response = node("div");
    body.append(response);
    const home = document.body.dataset.labHome;
    hits.forEach(({ slug, title, score, matches, paragraph }, i) => {
      const block = node("div");
      block.className = "evidence";
      const link = node("a", "[" + (i + 1) + "] " + title);
      link.href = home + "blog/" + slug + "/";
      block.append(link, node("p", paragraph), node("small", "相关分 " + score.toFixed(2) + "　·　" + matches.join(" / ")));
      body.append(block);
    });
    if (!live) return;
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
  return { reset: session.reset, deactivate: session.abort, run: () => session.run(run) };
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
