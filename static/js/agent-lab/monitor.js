import { node, table } from "./render.js";

const labels = {
  retrievalEval: "检索评测",
  "memory-scope": "偏好继承", "cache-scope": "缓存隔离", "fair-queue": "公平排队",
  "image-capacity": "配图调度", "device-freshness": "设备时效", "cover-migration": "封面迁移", "wasm-fuel": "执行预算",
  inference: "模型实测", stream: "流式输出", mcp: "工具调用", discover: "工具发现", models: "模型列表",
  knowledge: "知识库", compare: "双模型评测", dag: "DAG 画布", flow: "工作流",
};
const states = { ok: "完成", failed: "失败", stopped: "已停止", partial: "未完整结束", running: "运行中" };
const scopes = { local: "本机助手", browser: "浏览器计算" };

export function metrics(records) {
  const closed = records.filter(r => r.state !== "running");
  const times = closed.map(r => r.ms).sort((a, b) => a - b);
  const first = closed.flatMap(r => r.first === null ? [] : [r.first]);
  const ok = closed.filter(r => r.state === "ok").length;
  return { total: closed.length, ok, p95: times[Math.ceil(times.length * 0.95) - 1] ?? null,
    first: first.length ? Math.round(first.reduce((sum, n) => sum + n, 0) / first.length) : null, samples: first.length };
}

// A closed set of fields keeps user input and network payloads out of exported data.
export function createLog(notify = () => {}, now = () => performance.now()) {
  let next = 0;
  const records = [];
  function start(action, local) {
    if (!Object.hasOwn(labels, action)) throw new Error("未知操作");
    const startTime = now();
    const row = { id: ++next, action, scope: local ? "local" : "browser",
      state: "running", ms: 0, first: null, chunks: 0, tokens: null };
    records.unshift(row);
    if (records.length > 50) records.pop();
    notify(row);
    function update(state, chunks, tokens) {
      if (row.state !== "running") return;
      row.ms = Math.max(0, Math.round(now() - startTime));
      if (Number.isSafeInteger(chunks) && chunks > 0) {
        row.first ??= row.ms;
        row.chunks = chunks;
      }
      if (Number.isSafeInteger(tokens) && tokens >= 0) row.tokens = tokens;
      row.state = state;
      if (records.includes(row)) notify(row);
    }
    return {
      progress: (count, tokens) => update("running", count, tokens),
      end: (state = "ok") => update(Object.hasOwn(states, state) ? state : "failed"),
    };
  }
  return {
    start,
    list: (scope, state) => records.filter(r => (!scope || scope === r.scope) && (!state || state === r.state))
      .map(row => ({ ...row })),
    clear() { records.length = 0; notify(null); },
  };
}

export const journal = createLog(row => {
  const bar = document.querySelector(".lab-pulse");
  bar.hidden = !row;
  if (!row) return;
  bar.querySelector("span").textContent = labels[row.action] + " · " + states[row.state] + " · " + row.ms + " ms"
    + (row.chunks ? " · " + row.chunks + " 块" : "");
});

export function monitor(form, out, submit) {
  const { scope, state } = form.elements;
  const clear = form.querySelector("[data-clear]");
  const filtered = () => journal.list(scope.value, state.value);
  const time = n => n === null ? "—" : n + " ms";
  function draw() {
    const records = filtered();
    const { total, ok, p95, first, samples } = metrics(records);
    submit.disabled = !records.length;
    clear.disabled = !journal.list().length;
    out.replaceChildren(node("h3", "操作完成 " + ok + " / " + total + " 次"),
      node("p", "按每次点击计一次，批量评测按一轮计。耗时包含浏览器等待。"));
    if (!records.length) {
      const link = node("a", "去知识库检索一条笔记 →");
      link.href = "#knowledge";
      out.append(node("h4", clear.disabled ? "还没有运行记录" : "没有匹配记录"), link);
      return;
    }
    out.append(table(["耗时 P95", "平均首段", "有正文的操作"], [[time(p95), time(first), samples + " 次"]]));
    const max = Math.max(1, ...records.map(r => r.ms));
    const list = node("div");
    list.className = "run-log";
    for (const r of records) {
      const item = node("details");
      const label = node("summary", "#" + r.id + "　" + labels[r.action] + " · " + states[r.state] + " · " + time(r.ms));
      const bar = node("span");
      bar.style.width = Math.max(0.5, r.ms / max * 100) + "%";
      bar.dataset.state = r.state;
      label.append(bar);
      item.append(label, node("p", [scopes[r.scope], "首段 " + time(r.first), "正文 " + r.chunks + " 块",
        "已报告输出 Token " + (r.tokens ?? "—")].join(" · ")));
      list.append(item);
    }
    out.append(list);
  }
  form.addEventListener("change", draw);
  clear.addEventListener("click", () => { journal.clear(); draw(); });
  function run() {
    const items = filtered();
    if (!items.length) return;
    const a = node("a");
    a.download = "agent-runs.json";
    a.href = URL.createObjectURL(new Blob([JSON.stringify({ metrics: metrics(items), items }, null, 2)],
      { type: "application/json" }));
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }
  return { run, reset: draw, activate: draw };
}
