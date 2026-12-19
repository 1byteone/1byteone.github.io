import { fuse, records, retrieve } from "./core.js";
import { node, rows } from "./render.js";
import { journal } from "./monitor.js";

const labels = { words: "关键词", dense: "语义", merge: "RRF 合并", filter: "筛选", limit: "截断", output: "交稿" };
const ids = Object.keys(labels);
const sources = ["words", "dense"];
const middle = early => early ? ["filter", "merge", "limit"] : ["merge", "limit", "filter"];

export function preset(early) {
  const [a, b, c] = middle(early);
  return [["words", a], ["dense", a], [a, b], [b, c], [c, "output"]];
}

export function order(edges) {
  const incoming = new Map(ids.map(id => [id, new Set()]));
  const outgoing = new Map(ids.map(id => [id, []]));
  for (const [from, to] of edges) {
    if (!incoming.has(from) || !incoming.has(to) || from === "output" || sources.includes(to)
      || incoming.get(to).has(from)) throw new Error("连线无效，检查方向或重复连接。");
    incoming.get(to).add(from);
    outgoing.get(from).push(to);
  }
  const queue = ids.filter(id => !incoming.get(id).size);
  for (const id of queue) {
    for (const to of outgoing.get(id)) {
      incoming.get(to).delete(id);
      if (!incoming.get(to).size) queue.push(to);
    }
  }
  if (queue.length !== ids.length) throw new Error("检测到环，请移除回到上游的连线。");
  for (const id of queue) {
    if (id !== "output" && !outgoing.get(id).length) throw new Error(labels[id] + " 缺少下游。");
    if (!sources.includes(id) && !edges.some(([, to]) => to === id)) throw new Error(labels[id] + " 缺少输入。");
  }
  return queue;
}

// Nodes exchange ordered lists. RRF alone collapses the lists into a single ranking.
export function executor(edges, city, limit) {
  const plan = order(edges);
  const values = new Map();
  const input = retrieve(city, 2025, limit).lists;
  function step() {
    const id = plan[values.size];
    if (!id) return null;
    const feeds = edges.filter(([, to]) => to === id).flatMap(([from]) => values.get(from));
    let output;
    switch (id) {
      case "words": output = [input[0]]; break;
      case "dense": output = [input[1]]; break;
      case "merge": output = [fuse(feeds).map(row => row.id)]; break;
      case "filter": output = feeds.map(list => list.filter(key =>
        records[key][0] === city && records[key][1] === 2025)); break;
      case "limit": output = feeds.map(list => list.slice(0, limit)); break;
      case "output": {
        const answer = [...new Set(feeds.flat())];
        if (answer.length > limit || answer.some(key => records[key][0] !== city || records[key][1] !== 2025)) {
          throw new Error("交稿被拦截 · 候选越界，请检查过滤和截断连线。");
        }
        output = [answer];
        break;
      }
    }
    values.set(id, output);
    return { id, output, done: values.size === plan.length };
  }
  return step;
}

export function dag(form, out, submit, all) {
  const { city, limit, preset: layout } = form.elements;
  const wires = form.querySelector("[data-edges]");
  const map = node("div");
  map.className = "dag-map";
  map.setAttribute("role", "group");
  map.setAttribute("aria-label", "检索工作流，点击两点切换连线，方向键移动节点");
  const heading = node("h3");
  heading.setAttribute("role", "status");
  const log = node("div");
  out.removeAttribute("role");
  out.removeAttribute("aria-live");
  out.append(heading, map, log);
  const buttons = new Map();
  const positions = {};
  let edges, selected, step, history;
  function position(id) {
    const el = buttons.get(id);
    const [x, y] = positions[id];
    el.style.left = x * (map.clientWidth - el.offsetWidth) + "px";
    el.style.top = y * (map.clientHeight - el.offsetHeight) + "px";
  }
  function lines() {
    if (!map.clientWidth) return;
    map.querySelectorAll(".dag-line").forEach(line => line.remove());
    for (const [from, to] of edges) {
      const a = buttons.get(from);
      const b = buttons.get(to);
      const x = a.offsetLeft + a.offsetWidth / 2;
      const y = a.offsetTop + a.offsetHeight / 2;
      const dx = b.offsetLeft + b.offsetWidth / 2 - x;
      const dy = b.offsetTop + b.offsetHeight / 2 - y;
      const distance = Math.hypot(dx, dy);
      if (!distance) continue;
      const gap = Math.min(a.offsetWidth * distance / (2 * Math.abs(dx)),
        a.offsetHeight * distance / (2 * Math.abs(dy)));
      const line = node("span");
      line.className = "dag-line";
      line.style.cssText = "left:" + x + "px;top:" + y + "px;width:" + Math.max(0, distance - gap - 3)
        + "px;transform:rotate(" + Math.atan2(dy, dx) + "rad)";
      line.setAttribute("aria-hidden", "true");
      if (a.dataset.done) line.classList.add("passed");
      map.prepend(line);
    }
  }
  function overlaps(id) {
    const a = buttons.get(id);
    return ids.some(other => {
      const b = buttons.get(other);
      return a !== b && Math.abs(a.offsetLeft - b.offsetLeft) < a.offsetWidth + 4
        && Math.abs(a.offsetTop - b.offsetTop) < a.offsetHeight + 4;
    });
  }
  function placeDefaults() {
    positions.words = [0.04, 0];
    positions.dense = [0.96, 0];
    [...middle(layout.value === "early"), "output"].forEach((key, i) => {
      positions[key] = [0.5, (i + 1) / 4];
    });
  }
  function arrange() {
    if (!map.clientWidth) return;
    for (const id of ids) position(id);
    if (ids.some(overlaps)) {
      // A narrower viewport may invalidate a previously legal drop. Preserve the graph and run.
      placeDefaults();
      for (const id of ids) position(id);
    }
    lines();
  }
  function settle(id, previous) {
    if (overlaps(id)) {
      positions[id] = previous;
      position(id);
      heading.textContent = "这个位置会遮住其他节点，已退回原位。";
    }
    lines();
  }
  function select(id) {
    selected = id;
    for (const [key, button] of buttons) button.setAttribute("aria-pressed", String(selected === key));
  }
  function clear() {
    step = null;
    history = [];
    select(null);
    all.disabled = false;
    for (const button of buttons.values()) {
      delete button.dataset.done;
      button.lastChild.textContent = "待运行";
    }
    log.replaceChildren();
    try {
      order(edges);
      heading.textContent = "6 个节点 · " + edges.length + " 条连线";
    } catch (e) { heading.textContent = e.message; }
    lines();
  }
  function connections() {
    clear();
    wires.replaceChildren(node("h4", "当前连线 · 点击移除"));
    for (const [from, to] of edges) {
      const del = node("button", labels[from] + " → " + labels[to] + " ×");
      del.type = "button";
      del.addEventListener("click", () => {
        toggle(from, to);
        buttons.get(from).focus();
      });
      wires.append(del);
    }
  }
  function toggle(from, to) {
    if (from === to) {
      select(null);
      heading.textContent = "已取消选点";
      return;
    }
    if (from === "output" || sources.includes(to)) {
      heading.textContent = "召回只能作起点，交稿只能作终点。";
      select(null);
      return;
    }
    const existing = edges.findIndex(([a, b]) => a === from && b === to);
    if (existing === -1) edges.push([from, to]);
    else edges.splice(existing, 1);
    connections();
  }
  const clamp = value => Math.max(0, Math.min(1, value));
  for (const id of ids) {
    const el = node("button");
    el.type = "button";
    el.dataset.node = id;
    el.append(node("strong", labels[id]), node("small", "待运行"));
    buttons.set(id, el);
    map.append(el);
    let drag, moved;
    el.addEventListener("pointerdown", e => {
      if (e.button !== 0 || !e.isPrimary) return;
      moved = false;
      drag = { x: e.clientX, y: e.clientY, start: positions[id], pointer: e.pointerId };
      el.setPointerCapture(e.pointerId);
    });
    el.addEventListener("pointermove", e => {
      if (drag?.pointer !== e.pointerId) return;
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (!moved && Math.hypot(dx, dy) < 5) return;
      moved = true;
      positions[id] = [clamp(drag.start[0] + dx / (map.clientWidth - el.offsetWidth)),
        clamp(drag.start[1] + dy / (map.clientHeight - el.offsetHeight))];
      position(id);
      lines();
    });
    el.addEventListener("lostpointercapture", () => {
      if (drag && moved && map.clientWidth) settle(id, drag.start);
      drag = null;
    });
    el.addEventListener("click", e => {
      if (moved && e.detail) return;
      if (selected) toggle(selected, id);
      else {
        select(id);
        heading.textContent = "起点 · " + labels[id] + "，请选择终点";
      }
    });
    el.addEventListener("keydown", e => {
      if (e.key === "Escape" && selected) return toggle(selected, selected);
      const delta = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
      if (!delta) return;
      e.preventDefault();
      const previous = positions[id];
      positions[id] = previous.map((n, i) => clamp(n + delta[i] * 0.05));
      position(id);
      settle(id, previous);
    });
  }
  function reset() {
    edges = preset(layout.value === "early");
    placeDefaults();
    connections();
    arrange();
  }
  function run(one) {
    const op = journal.start("dag", false);
    try {
      if (!step) {
        clear();
        step = executor(edges, city.value, +limit.value);
      }
      select(null);
      do {
        const { id, output, done } = step();
        const message = output.map(list => list.join("、") || "空").join(" / ");
        const button = buttons.get(id);
        button.dataset.done = "yes";
        button.lastChild.textContent = output.flat().length + " 条";
        history.push(labels[id] + " · " + message);
        heading.textContent = done ? (output[0].length ? "交稿引用 · " + message : "没有引用 · 需要追问")
          : "已执行 " + history.length + " / 6 · " + labels[id];
        if (done) {
          step = null;
          all.disabled = true;
        }
      } while (step && !one);
      op.end();
    } catch (e) {
      step = null;
      heading.textContent = e.message;
      op.end("failed");
    }
    lines();
    log.replaceChildren(rows("ol", history));
  }
  layout.addEventListener("change", reset);
  for (const field of [city, limit]) field.addEventListener("change", clear);
  new ResizeObserver(arrange).observe(map);
  return { reset, activate: arrange, run: () => run(false), all: () => run(true) };
}
