import { journal } from "./monitor.js";
import { records, retrieve, fuse } from "./core.js";
import { node, rows } from "./render.js";

const labels = {
  recall: "两路召回", filter: "按地区和年份过滤", limit: "合并并截断", gate: "检查证据",
  outline: "复核大纲", review: "交给编辑", draft: "生成引用卡", ask: "追问条件",
};

export function createFlow({ city, year, limit, success, empty, fault, early, outline }) {
  const order = early ? ["filter", "limit"] : ["limit", "filter"];
  const trunk = ["recall", ...order, "gate"];
  // The sample outline is fixed to Nanchang 2025. Mismatches require review.
  const matches = city === "南昌" && year === 2025;
  const branches = [outline ? ["outline", matches ? success : "review"] : [success], [empty]];
  let lists;
  let index = 0;
  let path = trunk;
  let failed = false;
  let choice = null;
  const history = [];
  const attempts = {};
  function next() {
    const id = path[index];
    if (!id) return;
    attempts[id] = (attempts[id] ?? 0) + 1;
    failed = id === "gate" && fault && attempts[id] === 1;
    if (failed) {
      history.push("检查中断，保留上一步候选。");
      return;
    }
    if (id === "recall") lists = retrieve(city, year, limit).lists;
    if (id === "filter") lists = lists.map(list => list.filter(key => {
      const [place, date] = records[key];
      return place === city && date === year;
    }));
    if (id === "limit") lists = [fuse(lists).slice(0, limit).map(item => item.id)];
    const evidence = lists.flat();
    if (id === "gate") {
      choice = evidence.length ? 0 : 1;
      path = trunk.concat(branches[choice]);
    }
    const notes = {
      gate: choice === 0 ? "有证据" : "无证据",
      outline: matches ? "符合大纲「南昌 2025 年田间复盘」。" : "与南昌 2025 年大纲不符，转人工复核。",
      draft: city + " · " + year + " 年，引用记录 " + evidence.join("、"),
      review: "附 " + evidence.length + " 条证据，等待人工确认。", ask: "请核对地区和年份。",
    };
    history.push(labels[id] + " · " + (notes[id] ?? lists.map(list => list.join("、") || "空").join(" / ")));
    index++;
  }
  function state() {
    return { trunk, branches, choice, failed, current: path[index], visited: path.slice(0, index),
      attempts: { ...attempts }, history: history.slice() };
  }
  return {
    state,
    run(all = false) {
      do { next(); } while (all && path[index] && !failed);
      return state();
    },
  };
}

export function flow(form, out, submit, all) {
  const { city, year, limit, success, empty, fault } = form.elements;
  let early, outline, graph;
  const controls = node("div");
  controls.className = "flow-actions";
  const swap = node("button");
  const toggle = node("button");
  swap.type = toggle.type = "button";
  controls.append(swap, toggle);
  const view = node("div");
  view.className = "flow-chart";
  const timeline = node("div");
  out.removeAttribute("role");
  out.removeAttribute("aria-live");
  timeline.setAttribute("role", "status");
  out.append(controls, view, timeline);
  function draw(state) {
    const { trunk, branches, current, failed, visited, history, attempts, choice } = state;
    const card = (id, skip = false) => {
      const done = visited.includes(id);
      const active = current === id;
      const item = node("div");
      const status = skip ? "跳过" : done ? "已完成" : active ? failed ? "中断" : "下一步" : "等待";
      item.dataset.state = skip ? "skip" : done ? "done" : active ? "current" : "idle";
      item.append(node("strong", labels[id]), node("small", status + (attempts[id] && !skip ? " × " + attempts[id] : "")));
      return item;
    };
    const fork = node("div");
    fork.className = "flow-fork";
    branches.forEach((path, index) => {
      const lane = node("div");
      lane.append(node("small", index ? "无证据" : "有证据"),
        ...path.map(id => card(id, choice !== null && index !== choice)));
      fork.append(lane);
    });
    view.replaceChildren(...trunk.map(id => card(id)), fork);
    timeline.replaceChildren(node("h3", failed ? "检查中断 · 可原地重试" : current ? "下一步 · " + labels[current] : "已完成 · " + history.at(-1)));
    if (history.length) timeline.append(rows("ol", history));
    submit.textContent = failed ? "重试当前节点" : current ? "执行下一步" : "重新开始";
    all.disabled = !current;
    all.textContent = failed ? "恢复并运行到底" : "运行到底";
  }
  function rebuild() {
    swap.textContent = early ? "把截断移到前面" : "把过滤移到前面";
    toggle.textContent = outline ? "移除大纲复核" : "加入大纲复核";
    graph = createFlow({ city: city.value, year: +year.value, limit: +limit.value,
      success: success.value, empty: empty.value, fault: fault.checked, early, outline });
    draw(graph.state());
  }
  swap.addEventListener("click", () => { early = !early; rebuild(); });
  toggle.addEventListener("click", () => { outline = !outline; rebuild(); });
  form.addEventListener("change", rebuild);
  function step(all) {
    const operation = journal.start("flow", false);
    const next = graph.run(all);
    draw(next);
    operation.end(next.failed ? "failed" : "ok");
  }
  return {
    reset() { early = outline = false; rebuild(); },
    run() { if (graph.state().current) step(false); else rebuild(); },
    all() { step(true); },
  };
}
