import { records, fuse, retrieve, cases, weather, branches, schedule, startDelivery, deliver } from "./core.js";
import { node, rows, table } from "./render.js";
import { trace, promptLab, cost, evaluation } from "./workbench.js";

import { generation, debuggerLab } from "./console.js";
import { flow } from "./flow.js";
import { knowledge, compare } from "./research.js";
import { dag } from "./dag.js";
import { fieldwork } from "./fieldwork.js";
import { monitor } from "./monitor.js";

const ids = array => array.join("、") || "空";
const pair = lists => lists.map(ids).join("  /  ");

function rag(form, out) {
  function run(expand = false) {
    const repeated = form.elements.sample.value === "repeat";
    form.querySelector("[data-field]").hidden = repeated;
    form.querySelector("[data-repeat]").hidden = !repeated;
    if (repeated) {
      const lists = [[..."A".repeat(+form.elements.copies.value), "B"], ["B"]];
      const unique = lists.map(list => [...new Set(list)]);
      const raw = fuse(lists);
      const clean = fuse(unique);
      out.replaceChildren(node("h3", "首位 · " + raw[0].id + " → " + clean[0].id),
        node("p", pair(lists) + "　去重后 " + pair(unique)),
        table(["片段", "直接融合", "各路先去重"], raw.map(({ id, score }) =>
          [id, score.toFixed(8), clean.find(row => row.id === id).score.toFixed(8)])),
        node("p", "A 每多出现一次就多得一份分数，还会把 B 向后推一名。"));
      return;
    }
    const { city, year, limit } = form.elements;
    const data = retrieve(city.value, +year.value, +limit.value);
    const detail = node("details");
    detail.open = expand;
    detail.append(node("summary", "逐路查看过滤后的计分"), rows("ol", data.eligible.map(list =>
      list.map((id, i) => id + " · 0.5 ÷ " + (61 + i) + " = " + (0.5 / (61 + i)).toFixed(8)).join("，") || "无匹配记录")));
    out.replaceChildren(node("h3", city.value + " · " + year.value + " 年　Top " + limit.value),
      table(["处理顺序", "中间候选", "最终引用"], [
        ["先截断", ids(data.top), ids(data.late)],
        ["先过滤", pair(data.eligible), ids(data.early)],
      ]),
      node("p", data.early.length === 0 ? "没有符合条件的记录。保留空结果，请用户核实地区和年份。"
        : data.early.length > data.late.length ? "匹配项在截断时落选。增加保留条数，再看两路结果。"
        : "两种顺序都找到了记录。试试南昌、2025 年、只留两条。"),
      node("h4", "原始两路　" + pair(data.lists)),
      table(["编号", "地区", "年份", "融合分"], data.ranking.map(({ id, score }) =>
        [id, records[id][0], records[id][1] ?? "未知", score.toFixed(8)])), detail);
  }
  form.addEventListener("change", () => run());
  return { run: () => run(true), reset: run };
}

function tools(form, out) {
  const { sample, request, reply } = form.elements;
  cases.forEach(([name], i) => sample.add(new Option(name, i)));
  function run() {
    let field = "请求";
    let result;
    try {
      const input = JSON.parse(request.value);
      result = weather(input, () => {
        field = "响应";
        return JSON.parse(reply.value);
      });
    } catch (error) {
      if (!(error instanceof SyntaxError)) throw error;
      out.replaceChildren(node("h3", field + " JSON 格式错误"), node("p", "检查双引号、括号和逗号，再重新调用。"));
      return;
    }
    out.replaceChildren(node("h3", result.code), node("p", result.message),
      node("h4", "调用轨迹"), rows("ol", result.steps),
      node("p", result.steps.length === 1 ? "请求被拦截，工具未执行。" :
        result.code === "OK" ? "通过校验，可引用到日报。" : "未通过校验，不向日报写入预报。"));
  }
  function load() {
    const [, input, output] = cases[sample.selectedIndex];
    request.value = JSON.stringify(input);
    reply.value = JSON.stringify(output);
    run();
  }
  sample.addEventListener("change", load);
  for (const el of [request, reply]) el.addEventListener("input", () => {
    out.replaceChildren(node("p", "内容已修改，请调用工具检查。"));
  });
  function all() {
    const results = cases.map(([name, input, output, expected]) => {
      const { code } = weather(input, () => output);
      return [name, expected, code];
    });
    const passed = results.filter(([, expected, code]) => expected === code).length;
    out.replaceChildren(node("h3", "内置样例 · " + passed + " / " + results.length + " 通过"),
      table(["条件", "预期", "实测"], results));
  }
  return { run, all, reset: load };
}

function agents(form, out, submit, all) {
  const names = { archive: "档案助手", search: "检索助手" };
  const { first, budget, timeout } = form.elements;
  let frames, step;
  function describe({ event, actor }) {
    if (event === "fork") return "向两位助手分派任务";
    if (event === "timeout") return "检索超时，保留已完成的分支";
    if (event === "join") return "合并来源，分配 " + budget.value + " 个位置";
    return names[actor] + "交回 " + ids(branches[actor]);
  }
  function draw() {
    const { calls, pages, result } = frames[step];
    out.replaceChildren(node("h3", "调度 " + (step + 1) + " / " + frames.length + " · " + describe(frames[step])),
      table(["节点", "尝试次数", "已交回"], Object.keys(names).map(actor => [
        names[actor], calls[actor], ids(pages.filter(item => item.actor === actor).map(item => item.page)),
      ])));
    if (result) {
      const shared = pages.filter(item => item.page === "p7").map(item => names[item.actor]);
      out.append(node("p", "p7 的来源 · " + ids(shared)),
        table(["汇总方式", "交给写作者"], [["先截断再去重", ids(result.truncate)], ["先合并再取页", ids(result.merge)]]));
    }
    out.append(rows("ol", frames.slice(0, step + 1).map(describe)));
    submit.textContent = result ? "重新分派" : "执行下一步";
    all.disabled = Boolean(result);
  }
  function reset() {
    frames = schedule(first.value, +budget.value, timeout.checked);
    step = 0;
    draw();
  }
  form.addEventListener("change", reset);
  return {
    reset,
    run() { step = (step + 1) % frames.length; draw(); },
    all() { step = frames.length - 1; draw(); },
  };
}

function recovery(form, out, submit) {
  const { fault, key } = form.elements;
  let state;
  function draw() {
    const { phase, attempts, inbox, receipt, events } = state;
    submit.textContent = { ready: "发送通知", crashed: "重启并恢复", done: "重新实验" }[phase];
    out.replaceChildren(node("h3", { ready: "待发送", crashed: "已宕机 · 等待重启", done: "已完成" }[phase]),
      table(["请求尝试", "远端收信", "本地检查点"], [[attempts + " 次", inbox.length + " 封", receipt ? "回执 #" + receipt : "无回执"]]),
      node("p", "收件箱 · " + ids(inbox)));
    if (events.length) out.append(rows("ol", events));
    if (phase === "done") out.append(node("p", inbox.length > 1
      ? "重复投递了。改用固定业务键，再试同一个宕机点。" : "编辑只收到一封通知。"));
  }
  function reset() { state = startDelivery(); draw(); }
  form.addEventListener("change", reset);
  return {
    reset,
    run() {
      if (state.phase === "done") return reset();
      state = deliver(state, fault.value, key.value === "stable");
      draw();
    },
  };
}

const experiments = { rag, tools, agents, recovery, trace, prompt: promptLab, cost, eval: evaluation,
  inference: generation, stream: generation, mcp: debuggerLab, flow, knowledge, compare, dag, monitor,
  "memory-scope": fieldwork, "cache-scope": fieldwork, "fair-queue": fieldwork,
  "image-capacity": fieldwork, "device-freshness": fieldwork, "cover-migration": fieldwork, "wasm-fuel": fieldwork };
const views = new Map();
const benches = [...document.querySelectorAll(".bench")];
const nav = document.querySelector(".lab-nav");
for (const bench of benches) {
  const form = bench.querySelector("form");
  const all = form.querySelector("[data-all]");
  const out = bench.querySelector(".lab-result");
  const controller = experiments[bench.id](form, out, form.querySelector("[type=submit]"), all);
  views.set(bench.id, controller);
  function reveal() {
    if (out.getBoundingClientRect().top > innerHeight * 0.62) {
      out.scrollIntoView({ block: "center" });
    }
  }
  form.addEventListener("submit", event => { event.preventDefault(); controller.run(); reveal(); });
  form.addEventListener("reset", () => setTimeout(controller.reset, 0));
  all?.addEventListener("click", () => { controller.all(); reveal(); });
  controller.reset();
  bench.querySelector(".lab-work").hidden = false;
}

function selectBench() {
  if (location.hash === "#experiments" && nav.querySelector("[aria-current]")) {
    nav.scrollIntoView({ block: "start" });
    return;
  }
  const target = benches.find(section => section.id === location.hash.slice(1));
  for (const bench of benches) {
    bench.hidden = bench !== (target ?? benches[0]);
    if (bench.hidden) views.get(bench.id).deactivate?.();
  }
  for (const link of nav.querySelectorAll("a")) {
    if (link.hash.slice(1) === (target ?? benches[0]).id) link.setAttribute("aria-current", "location");
    else link.removeAttribute("aria-current");
  }
  views.get((target ?? benches[0]).id).activate?.();
  if (target) {
    // On a phone the menu alone can occupy a full screen.
    (nav.offsetHeight > innerHeight * 0.45 ? target : nav).scrollIntoView({ block: "start" });
  }
}

window.addEventListener("pagehide", () => {
  for (const view of views.values()) view.deactivate?.();
});
window.addEventListener("hashchange", selectBench);
selectBench();
