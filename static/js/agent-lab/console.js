import { journal } from "./monitor.js";
import { defaults, preview } from "./analysis.js";
import { node } from "./render.js";
import { post, consume, mcpSession, playback, titleCounts } from "./runtime.js";

function link(to, title) {
  const a = node("a", title);
  a.href = "#" + to;
  return a;
}

export function connect(form, out, submit, clear) {
  const { mode, pairing, model, second } = form.elements;
  const stop = form.querySelector("[data-stop]");
  const list = form.querySelector("[data-list]");
  const live = () => mode.value === "live";
  let active;
  function busy(value) {
    for (const field of form.elements) {
      if (field !== stop && field.type !== "reset") field.disabled = value || !!field.closest("[data-live][hidden], [data-demo][hidden]");
    }
    stop.hidden = !value;
  }
  function abort() { active?.abort(); }
  function reset() {
    abort();
    active = null;
    pairing.value = "";
    for (const el of form.querySelectorAll("[data-live]")) el.hidden = !live();
    const demo = form.querySelector("[data-demo]");
    if (demo) demo.hidden = live();
    busy(false);
    changeKey();
  }
  function changeKey() {
    for (const field of [model, second]) field?.replaceChildren(new Option("先读取模型列表", ""));
    clear();
  }
  async function run(task, timeout = 90000, action = form.closest(".bench").id) {
    if (active) return;
    const operation = journal.start(action, live());
    const controller = active = new AbortController();
    const timer = setTimeout(() => controller.abort(new DOMException("超时", "TimeoutError")), timeout);
    busy(true);
    const status = node("h3", live() ? "正在连接本机助手…" : "正在运行…");
    const body = node("div");
    body.setAttribute("aria-live", "off");
    out.replaceChildren(status, body);
    const { signal } = controller;
    // The next bench can read the journal before a cancelled fetch settles.
    signal.addEventListener("abort", () => {
      operation.end(signal.reason?.name === "TimeoutError" ? "failed" : "stopped");
    }, { once: true });
    const request = (path, data) => post(path, data, pairing.value.trim(), signal);
    try {
      const result = await task({ status, body, signal, request, live: live(), progress: operation.progress });
      signal.throwIfAborted();
      operation.end(result);
    } catch (error) {
      if (!signal.aborted) operation.end("failed");
      const message = signal.aborted ? (signal.reason?.name === "TimeoutError" ? "等待超时" : "已停止")
        : error instanceof TypeError ? "连接失败或中断，请检查本机助手与浏览器本地网络权限" : error.message;
      status.textContent = message;
      if (body.querySelector(".lab-text")?.textContent) body.append(node("p", "保留已收到的片段，未标记为完成。"));
    } finally {
      clearTimeout(timer);
      if (active === controller) {
        active = null;
        busy(false);
        if (!model) submit.disabled = !form.elements.tool.value;
      }
    }
  }
  stop.addEventListener("click", abort);
  mode.addEventListener("change", reset);
  pairing.addEventListener("input", changeKey);
  list?.addEventListener("click", () => run(async ({ request, status, signal }) => {
    const { names } = await (await request("models", {})).json();
    signal.throwIfAborted();
    model.replaceChildren(...names.map(name => new Option(name, name)));
    if (second) {
      second.replaceChildren(...names.map(name => new Option(name, name)));
      if (names.length > 1) second.selectedIndex = 1;
    }
    status.textContent = names.length ? "已读取 " + names.length + " 个本机模型，请选择对话模型。" : "未找到本地模型，请先在 Ollama 中安装。";
  }, 8000, "models"));
  return { reset, run, abort };
}

export function generation(form, out, submit) {
  const { question, rules, model, prompt, ending, mode } = form.elements;
  const route = !!rules;
  function ready() {
    if (route) {
      try {
        const result = preview(rules.value, question.value);
        out.replaceChildren(node("h3", "关键词预判 · " + result.action), node("p", result.reason),
          node("pre", result.prompt), link("prompt", "编辑两版 Prompt →"));
      } catch (error) { out.replaceChildren(node("p", error.message)); }
    } else {
      out.replaceChildren(node("h3", "等待第一段文字"), node("p", "开始输出后，这里会记录首段延迟、收到的正文块数和结束原因。"),
        link("trace", "对照四条执行链路 →"));
    }
    if (mode.value === "live") out.prepend(node("p", "本机模式 · 仅在点击运行后发送上方表单中的提示词。"));
  }
  const session = connect(form, out, submit, ready);
  for (const el of [question, rules, prompt, ending, model]) el?.addEventListener("input", ready);
  form.querySelector("[data-import]")?.addEventListener("click", () => {
    const source = document.querySelector("#prompt form").elements;
    rules.value = source.candidate.value;
    question.value = source.question.value;
    ready();
  });
  async function generate({ live, request, signal, status, body, progress }) {
    const rule = route && preview(rules.value, question.value);
    if (rule) body.append(node("p", "关键词 → " + rule.action + " · " + rule.reason));
    if (!live && route) {
      status.textContent = "规则演练 · " + rule.action;
      body.append(node("pre", rule.prompt), link("eval", "用题单检查路由 →"));
      return;
    }
    if (live && !model.value) throw new Error("请先读取并选择本机对话模型。");
    const label = live ? model.value : "样本回放";
    const content = node("pre");
    content.className = "lab-text";
    const stats = node("p");
    body.append(content, stats);
    const start = performance.now();
    const ms = () => Math.round(performance.now() - start) + " ms";
    let first;
    status.textContent = label + " · 等待首段";
    const input = rule ? rule.prompt : prompt.value.trim();
    if (live && !input) throw new Error("请填写写作指令。");
    const stream = live ? (await request("chat", { model: model.value, prompt: input })).body : playback(ending.value);
    const result = await consume(stream, (text, count) => {
      if (!first) {
        first = ms();
        status.textContent = label + " · 输出中";
      }
      progress(count);
      content.textContent = text;
      stats.textContent = "首段 " + first + "　·　正文 " + count + " 块　·　耗时 " + ms();
    }, signal);
    progress(result.count, result.output);
    const success = result.reason === "stop";
    stats.textContent = "首段 " + first + "　·　正文 " + result.count + " 块　·　结束 " + ms();
    status.textContent = label + " · " + (success ? "已完成" : result.reason === "length" ? "达到上限，已截断" : "未确认正常结束");
    if (!route && success) {
      const { lines, distinct } = titleCounts(result.text);
      body.append(node("h4", lines + " 行正文 · 去掉编号后有 " + distinct + " 行不同"),
        node("p", "仅按行比较文字，是否符合选题仍需编辑判断。"));
    }
    if (live && [result.input, result.output].every(n => Number.isSafeInteger(n) && n >= 0)) {
      body.append(node("p", "模型报告 · 输入 " + result.input + " / 输出 " + result.output + " Token"));
      const cost = link("cost", "按本次用量试算一轮 →");
      cost.addEventListener("click", () => {
        const f = document.querySelector("#cost form").elements;
        f.inputTokens.value = result.input;
        f.outputTokens.value = result.output;
        f.prefix.value = 0;
        f.rounds.value = f.accepted.value = 1;
        f.inputTokens.dispatchEvent(new Event("input", { bubbles: true }));
      });
      body.append(cost);
    }
    if (route && success) {
      const answer = result.text.trim();
      body.append(node("h4", !["诊断", "工具", "通用", "拆解"].includes(answer) ? "未返回单一动作，拒绝路由"
        : answer === rule.action ? "与关键词规则一致" : "模型与关键词规则分歧"));
    }
    return success ? "ok" : "partial";
  }
  return {
    reset() { if (rules) rules.value = defaults.candidate; session.reset(); },
    run: () => session.run(generate), deactivate: session.abort,
  };
}

export function debuggerLab(form, out, submit) {
  const { tool, args, mode } = form.elements;
  let client, pages;
  const session = connect(form, out, submit, () => {
    client = null;
    tool.replaceChildren(new Option("尚未发现工具", ""));
    args.value = "";
    submit.disabled = true;
    out.replaceChildren(node("h3", "等待工具发现"), node("p", "依次发送 initialize、初始化通知和分页查询。发现工具后可查看参数约束。"));
  });
  function records(body, source) {
    const details = node("details");
    details.append(node("summary", "协议记录 · 最近 " + source.log.length + " 条请求"),
      node("pre", JSON.stringify(source.log, null, 2)));
    body.append(details);
  }
  function describe() {
    args.value = tool.value === "read_outline" ? '{"article_id":12,"version":4}' : '{"region":"A","day":"2026-12-19"}';
    const found = pages;
    const selected = found.flatMap(row => row.response.result.tools).find(item => item.name === tool.value);
    out.replaceChildren(node("h3", (mode.value === "live" ? "本机 MCP" : "内存演练") + " · " + found.length + " 页 / " + tool.options.length + " 个工具"),
      node("p", selected.description), node("h4", "输入约束 · " + selected.name),
      node("pre", JSON.stringify(selected.inputSchema, null, 2)));
    records(out, client);
  }
  tool.addEventListener("change", describe);
  form.querySelector("[data-discover]").addEventListener("click", () => session.run(async ({ live, signal, body }) => {
    tool.replaceChildren();
    args.value = "";
    client = null;
    const source = mcpSession(live ? async (message, signal) => {
      const r = await post("mcp", message, form.elements.pairing.value.trim(), signal);
      return r.status === 202 ? null : r.json();
    } : undefined);
    try {
      const tools = await source.discover(signal);
      signal.throwIfAborted();
      client = source;
      pages = source.log.filter(item => item.request.method === "tools/list");
      tool.replaceChildren(...tools.map(t => new Option(t.name, t.name)));
      describe();
    } catch (e) { records(body, source); throw e; }
  }, 10000, "discover"));
  args.addEventListener("input", () => {
    out.replaceChildren(node("h3", "参数有改动，等待调用"));
    if (client) records(out, client);
  });
  async function call({ live, status, body, signal }) {
    const source = client;
    if (!source) throw new Error("请先发现工具。");
    let data;
    try {
      try { data = JSON.parse(args.value); } catch { throw new Error("参数 JSON 格式错误。"); }
      const result = await source.call(tool.value, data, signal);
      signal.throwIfAborted();
      status.textContent = (live ? "本机 MCP" : "内存演练") + " · 回包校验通过";
      body.append(node("h4", tool.value === "read_outline" ? "第 " + result.version + " 版 · " + result.sections.length + " 节"
        : result.region + " 区 · 降雨概率 " + result.rain * 100 + "%"), node("pre", JSON.stringify(result, null, 2)));
    } finally { records(body, source); }
  }
  return { run: () => session.run(call, 10000), reset: session.reset, deactivate: session.abort };
}
