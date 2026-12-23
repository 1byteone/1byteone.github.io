import { node, table } from "./render.js";
import { journal } from "./monitor.js";

// Each replay starts from a clean fixture. No draft, device or account data is read.
export function memory({temporary, updated, policy}) {
  const original = "平实";
  const restored = policy === "snapshot" ? original : updated;
  return [
    ["打开两份稿", original, original], ["只改七号", temporary, original],
    ["修改默认", temporary, updated], ["撤销覆盖", restored, updated],
  ];
}

export function cache({scope, transfer}) {
  const keys = ["filter", "desk", "reader", "version"].indexOf(scope);
  const saved = new Map();
  return [["甲", 7, 1, "麦田"], ["乙", 7, 1, "工厂"], ["甲", 8, 1, "茶园"],
    ["甲", 7, transfer ? 2 : 1, transfer ? "无稿" : "麦田"]].map(([desk, reader, version, expected]) => {
    const key = ["第一页", desk, reader, version].slice(0, keys + 1).join("/");
    const hit = saved.has(key);
    if (!hit) saved.set(key, expected);
    const actual = saved.get(key);
    return {viewer: desk + reader, key, hit, expected, actual, correct: actual === expected};
  });
}

export function schedule(count, seconds, rotate) {
  const jobs = Array.from({length: count}, (_, i) => "甲" + (i + 1));
  jobs.splice(rotate ? 1 : count, 0, "乙1");
  const starts = {};
  let end = 0;
  for (const name of jobs) {
    starts[name] = end;
    end += name === "甲1" ? seconds : 1;
  }
  return {jobs, starts, end};
}

export function pictures(mix, count, slots) {
  if (![2, 4, 6].includes(mix) || ![1, 2, 3].includes(count) || ![1, 2, 3].includes(slots)) {
    throw new RangeError("请核对来源、篇数和名额。");
  }
  const queue = Array.from({length: count}, (_, i) => i);
  const remaining = queue.map(() => mix);
  const finished = queue.map(() => 6 - mix); // B and C run alongside A, two seconds per image.
  const rounds = [];
  while (queue.length) {
    const batch = queue.splice(0, slots);
    rounds.push(batch);
    for (const id of batch) {
      if (--remaining[id]) queue.push(id);
      else finished[id] = Math.max(finished[id], rounds.length * 2);
    }
  }
  return {finished, rounds};
}

const messages = [["电量", 71], ["信号", 9], ["电量", 70]];
export function device(strategy, sequence) {
  const values = new Map();
  for (const ch of sequence) {
    const at = Number(ch);
    const [field, value] = messages[at];
    if (strategy === "device") values.clear();
    if (strategy !== "time" || !values.has(field) || at > values.get(field).at) {
      values.set(field, {value, at});
    }
  }
  return {values, ok: values.get("电量")?.value === 70 && values.get("信号")?.value === 9};
}

export function migrate({cover, repair}) {
  const assets = ["灯塔", "港口", "帆船"];
  const drafts = [{url: cover, asset: 0}, {url: "港口", asset: 1}];
  const draft = drafts[0];
  const read = repair === "fresh" ? draft.url : "灯塔";
  const update = repair === "empty" ? draft.asset == null : draft.url === read && assets[draft.asset] !== read;
  if (update) draft.asset = assets.indexOf(read);
  return {changed: Number(update), filled: drafts.filter(d => d.asset != null).length,
    mismatches: drafts.filter(d => assets[d.asset] !== d.url).length, actual: assets[draft.asset]};
}

export function fuel(count, budget) {
  if (!Number.isInteger(count) || !Number.isInteger(budget) || count < 0 || count > 10000 || budget < 0 || budget > 200000) {
    throw new RangeError("请填写范围内的整数。");
  }
  const needed = 5 + 12 * count;
  return {needed, remaining: Math.max(0, budget - needed), total: budget < needed ? null : 2 * count};
}

const report = (title, heads, rows, note) => [node("h3", title), table(heads, rows), node("p", note)];
const views = {
  "memory-scope"(v) {
    const rows = memory(v);
    return report("撤销后 · " + rows.at(-1)[1], ["操作", "七号稿", "八号稿"], rows,
      v.policy === "current" ? "七号稿跟随当前默认值。八号稿从未接收七号稿的临时要求。" : "快照保留打开时的平实语气，再改默认偏好也不会更新这份快照。");
  },
  "cache-scope"(v) {
    const rows = cache(v);
    const wrong = rows.filter(r => !r.correct);
    return report("读错 " + wrong.length + " / 4 次", ["读者", "键", "读到", "应读"],
      rows.map(r => [r.viewer, r.key, r.actual + (r.hit ? " · 命中" : " · 查库"), r.expected]),
      wrong.length ? "第一次不一致发生在 " + wrong[0].viewer + "。缓存命中绕过了本次查库。" : "四次读取都与稿件归属相符。试着改用更短的键。");
  },
  "fair-queue"(v) {
    const rows = [false, true].map(rotate => schedule(+v.count, +v.seconds, rotate));
    return report("乙部少等 " + (rows[0].starts["乙1"] - rows[1].starts["乙1"]) + " 秒",
      ["取稿方式", "乙开工", "甲 2 开工", "完工"], rows.map((r, i) =>
        [i ? "轮流" : "顺序", r.starts["乙1"] + " 秒", r.starts["甲2"] + " 秒", r.end + " 秒"]),
      "轮流取稿顺序 · " + rows[1].jobs.join(" → "));
  },
  "image-capacity"(v) {
    const {finished, rounds} = pictures(+v.mix, +v.count, +v.slots);
    return report("交稿 · " + finished.join("、") + " 秒", ["稿件", "分到 A 的轮次", "完成"],
      finished.map((t, i) => [i + 1, rounds.flatMap((r, j) => r.includes(i) ? [j + 1] : []).join("、"), t + " 秒"]),
      "每轮 2 秒。A 实际峰值为 " + Math.max(...rounds.map(r => r.length)) + " 篇，同时还要等 B 和 C 做完。");
  },
  "device-freshness"(v) {
    const {values, ok} = device(v.strategy, v.sequence);
    const passed = ["012", "021", "102", "120", "201", "210"].filter(s => device(v.strategy, s).ok).length;
    return report("全部顺序 · " + passed + " / 6 通过", ["属性", "读数", "采集时间"],
      ["电量", "信号"].map(field => {
        const r = values.get(field);
        return [field, r?.value ?? "丢失", r ? "10:0" + r.at : "—"];
      }), ok ? "本次读数正确。两项采集时间相差一分钟，需要分别标注。" : "本次未通过。对照目标电量 70、信号 9，检查是否丢失或被旧消息覆盖。");
  },
  "cover-migration"(v) {
    const r = migrate(v);
    return report("已填 " + r.filled + " / 2 · 分歧 " + r.mismatches + " 份", ["稿件", "按地址", "按编号"],
      [["七号", v.cover, r.actual], ["八号", "港口", "港口"]],
      "本次更新 " + r.changed + " 行。" + (r.mismatches ? "地址与编号不一致，暂缓切读。" : "两份稿已对齐，切读前还要确认没有旧版写入。"));
  },
  "wasm-fuel"(v) {
    const r = fuel(+v.count, +v.budget);
    return report(r.total === null ? "预算耗尽 · 合计留空" : "完成 · 合计 " + r.total + " 件",
      ["固定消耗", "行消耗", "总需求", "剩余"], [[5, 12 * v.count, r.needed, r.remaining]],
      +v.budget < 5 ? "连固定开销都不够。" : "这段循环最多处理 " + Math.floor((v.budget - 5) / 12) + " 行。中断不产生库存数字。");
  },
};

export function fieldwork(form, out) {
  const id = form.closest(".bench").id;
  function draw() {
    if (!form.checkValidity()) {
      out.replaceChildren(node("p", "请填写范围内的整数。"));
      return;
    }
    out.replaceChildren(...views[id](Object.fromEntries(new FormData(form))));
  }
  form.addEventListener("input", draw);
  return {reset: draw, run() {
    const record = journal.start(id, false);
    try { draw(); record.end(); }
    catch (error) { record.end("failed"); throw error; }
  }};
}
