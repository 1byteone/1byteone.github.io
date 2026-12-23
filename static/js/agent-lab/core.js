// Deterministic browser exercises. No network, model, clock or persistent storage.
export const records = {
  A: ["南昌", 2024], B: ["南昌", 2025], C: ["九江", 2025], D: ["南昌", null],
};

export function fuse(lists, constant = 60) {
  const scores = new Map();
  for (const list of lists) {
    list.forEach((id, index) => {
      scores.set(id, (scores.get(id) ?? 0) + 0.5 / (constant + index + 1));
    });
  }
  return Array.from(scores, ([id, score]) => ({ id, score }))
    .sort((a, b) => b.score - a.score);
}

export function retrieve(city, year, limit) {
  const lists = [["A", "C", "B"], ["C", "A", "D"]];
  const fits = id => records[id][0] === city && records[id][1] === year;
  const eligible = lists.map(list => list.filter(fits));
  const ranking = fuse(lists);
  const top = ranking.slice(0, limit).map(row => row.id);
  return {
    lists, eligible, ranking, top,
    late: top.filter(fits),
    early: fuse(eligible).slice(0, limit).map(row => row.id),
  };
}

const request = { region: "A", day: "2026-12-19" };
const response = { ...request, source: "fixture", rain: 0 };
export const cases = [
  ["零降雨概率", request, response, "OK"],
  ["地区不明", { ...request, region: "" }, response, "CLARIFY"],
  ["日期不存在", { ...request, day: "2026-02-30" }, response, "INVALID"],
  ["多余字段", { ...request, unit: "%" }, response, "INVALID"],
  ["超出预报窗口", { ...request, day: "2026-12-20" }, response, "OUT_OF_RANGE"],
  ["工具超时", request, null, "TIMEOUT"],
  ["返回错区", request, { ...response, region: "B" }, "MISMATCH"],
  ["缺少来源", request, { ...response, source: " " }, "NO_SOURCE"],
  ["布尔值", request, { ...response, rain: false }, "BAD_VALUE"],
  ["概率越界", request, { ...response, rain: 66 }, "BAD_VALUE"],
];

function validDate(day) {
  if (typeof day !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(day)) return false;
  const date = new Date(day);
  return Number.isFinite(+date) && date.toISOString().startsWith(day);
}

export function weather(input, invoke) {
  const steps = [];
  const end = (code, message) => ({ code, message, steps });
  steps.push("检查请求字段和日期");
  if (!input || typeof input !== "object" || Array.isArray(input)
      || Object.keys(input).some(key => !["day", "region"].includes(key))
      || !validDate(input.day)) {
    return end("INVALID", "只接受 region 和 day。日期须为真实的 YYYY-MM-DD。");
  }
  if (!["A", "B"].includes(input.region)) return end("CLARIFY", "请确认地区是 A 还是 B。");
  if (!["2026-12-18", "2026-12-19"].includes(input.day)) {
    return end("OUT_OF_RANGE", "超出两天的预报窗口，请更换日期。");
  }
  steps.push("调用本地天气工具");
  const reply = invoke(input);
  if (reply === null) return end("TIMEOUT", "本次没有收到预报，稍后重试。");
  steps.push("核对地区、日期和来源");
  if (!reply || reply.region !== input.region || reply.day !== input.day) {
    return end("MISMATCH", "返回的地区或日期不符，检查工具响应。");
  }
  if (typeof reply.source !== "string" || !reply.source.trim()) return end("NO_SOURCE", "暂缓引用，先补上来源。");
  steps.push("检查 rain 的类型和范围");
  if (!Number.isFinite(reply.rain) || reply.rain < 0 || reply.rain > 1) {
    return end("BAD_VALUE", "rain 应为 0 到 1 的数值，不能猜测单位。");
  }
  return end("OK", input.region + " 区 · " + input.day + " 降雨概率 "
    + (reply.rain * 100).toLocaleString("zh-CN", { maximumFractionDigits: 10 }) + "% · 来源 " + reply.source);
}

export const branches = { archive: ["p7", "p9"], search: ["p7", "p8"] };

export function schedule(first, budget, timeout) {
  const second = first === "archive" ? "search" : "archive";
  const calls = { archive: 0, search: 0 };
  const pages = [];
  const frames = [];
  function snapshot(event, actor, result) {
    frames.push({ event, actor, calls: { ...calls }, pages: [...pages], result });
  }
  snapshot("fork");
  function run(actor) {
    calls[actor]++;
    if (timeout && actor === "search" && calls[actor] === 1) {
      snapshot("timeout", actor);
      return;
    }
    for (const page of branches[actor]) pages.push({ page, actor });
    snapshot("return", actor);
  }
  run(first);
  run(second);
  if (timeout) run("search");
  const ids = pages.map(item => item.page);
  snapshot("join", null, {
    truncate: [...new Set(ids.slice(0, budget))],
    merge: [...new Set(ids)].sort().slice(0, budget),
  });
  return frames;
}

export function startDelivery() {
  return { phase: "ready", attempts: 0, inbox: [], receipt: null, events: [] };
}

// A reboot keeps the receiver's unique index and the last committed local receipt.
export function deliver(state, fault, stable) {
  if (state.phase === "done") return state;
  const reboot = state.phase === "crashed";
  const next = { ...state, phase: "done", inbox: [...state.inbox], events: [...state.events] };
  const log = message => next.events.push(message);
  function crash(point) {
    if (reboot || point !== fault) return false;
    next.phase = "crashed";
    log("进程中断，等待重启");
    return true;
  }
  if (reboot) log("重启，读取本地检查点");
  if (next.receipt) {
    log("已有回执 #" + next.receipt + "，跳过发送");
    return next;
  }
  if (crash("before")) return next;
  next.attempts++;
  const ref = stable ? "T7/v4/notify" : "request-" + next.attempts;
  log("发起请求 · " + ref);
  let receipt = next.inbox.indexOf(ref) + 1;
  if (!receipt) {
    receipt = next.inbox.push(ref);
    log("收件端提交，生成回执 #" + receipt);
  } else {
    log("业务键已存在，查回原回执 #" + receipt);
  }
  if (crash("gap")) return next;
  next.receipt = receipt;
  log("本地保存回执 #" + receipt);
  crash("after");
  return next;
}
