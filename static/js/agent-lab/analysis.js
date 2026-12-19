// Synthetic browser timestamps from agent-latency. Null means unobserved.
const requests = [
  { id: "A", first: 120, ready: 1400, end: 2000 },
  { id: "B", first: 280, ready: 650, end: 2500 },
  { id: "C", first: 45, ready: null, end: 350 },
  { id: "D", first: null, ready: null, end: null },
];

export const horizon = 2500;
const events = requests.flatMap(({ first, ready, end }) => [first, ready, end])
  .filter(time => time !== null).sort((a, b) => a - b);

export function nextEvent(cursor) {
  return events.find(time => time > cursor) ?? 0;
}

export function traceAt(cursor) {
  const seen = time => time !== null && time <= cursor;
  return requests.map(({ id, first, ready, end }) => {
    const stages = [{ time: 0, label: "已提交" }];
    if (seen(first)) stages.push({ time: first, label: "首条消息" });
    if (seen(ready)) stages.push({ time: ready, label: "可选标题" });
    if (seen(end)) stages.push({ time: end, label: ready === null ? "失败" : "已完成" });
    return { id, stages, first: seen(first), ready: seen(ready), ended: seen(end) };
  });
}

// Use integer hundredths of a point per 1,000 tokens. Round for display only.
export function invoice({ inputTokens, outputTokens, prefix, rounds, accepted, ...rates }) {
  const natural = (n, max) => Number.isInteger(n) && n >= 0 && n <= max;
  if (![inputTokens, outputTokens, prefix].every(n => natural(n, 10000000))) {
    throw new Error("Token 数须为 0 到 1,000 万的整数。");
  }
  if (prefix > inputTokens) throw new Error("复用前缀不能超过每轮输入，已暂停结算。");
  if (!natural(rounds, 1000) || !rounds) throw new Error("生成轮数须为 1 到 1,000 的整数。");
  if (!natural(accepted, rounds)) throw new Error("验收份数须为整数，不能小于零或超过生成轮数。");
  function charge(tokens, key) {
    const rate = rates[key];
    if (!Number.isFinite(rate) || rate < 0 || rate > 1000 || Math.round(rate * 100) / 100 !== rate) {
      throw new Error("单价须在 0 到 1,000 点之间，最多两位小数。");
    }
    return tokens * Math.round(rate * 100);
  }
  const output = charge(outputTokens, "output");
  const uncached = charge(inputTokens, "fresh") + output;
  const fresh = inputTokens - prefix;
  const common = charge(fresh, "fresh") + output;
  const write = common + charge(prefix, "write");
  const read = common + charge(prefix, "read");
  const sum = write + (rounds - 1) * read;
  const scale = 100000;
  return {
    fresh, write: write / scale, read: read / scale, uncached: uncached / scale,
    total: sum / scale, baseline: rounds * uncached / scale,
    savings: (rounds * uncached - sum) / scale,
    perAccepted: accepted ? sum / scale / accepted : null,
  };
}

export const questions = [
  ["W1", "南昌会下雨吗", "工具"], ["W2", "九江几点下雨", "工具"],
  ["W3", "赣州还会下雨吗", "工具"], ["D1", "下雨后番茄怎么了", "诊断"],
  ["D2", "玉米什么虫", "诊断"], ["W4", "宜春天气", "工具"],
  ["G1", "你好", "通用"], ["S1", "小麦什么时候播种", "拆解"],
];

const baseline = [
  "工具：天气、降雨、气温、今天",
  "诊断：怎么了、什么病、什么虫",
  "拆解：什么时候、如何、为什么",
  "问题：{{问题}}",
].join("\n");

export const defaults = { baseline, candidate: baseline.replace("天气", "下雨、天气") };

// A deliberately small prompt language. No regex or code supplied by visitors is executed.
export function parseTemplate(text) {
  if (!text || text.length > 900) throw new Error("提示词不能为空，最多 900 个字符。");
  const lines = text.split("\n").map(s => s.trim()).filter(Boolean);
  if (lines.pop() !== "问题：{{问题}}" || !lines.length) {
    throw new Error("至少写一条规则，最后一行须为「问题：{{问题}}」。");
  }
  return lines.map((line, i) => {
    const match = /^(诊断|工具|拆解|通用)[:：]([^:：{}]+)$/.exec(line);
    if (!match) throw new Error("第 " + (i + 1) + " 行格式有误。例：诊断：下雨后、什么病");
    const terms = match[2].split(/[、,，]/).map(term => term.trim());
    if (terms.includes("")) throw new Error("第 " + (i + 1) + " 行有空关键词。");
    return { action: match[1], terms };
  });
}

export function route(rules, question) {
  for (const [i, rule] of rules.entries()) {
    const term = rule.terms.find(word => question.includes(word));
    if (term) return { action: rule.action, reason: "第 " + (i + 1) + " 行命中「" + term + "」" };
  }
  return { action: "通用", reason: "未匹配，走默认路径" };
}

export function preview(template, question) {
  if (!question.trim()) throw new Error("请填写农户提问。");
  const rules = parseTemplate(template);
  const prompt = "按顺序匹配任一关键词，只输出首个动作。没有命中就输出通用。\n"
    + template.trim().replace("{{问题}}", () => question.trim());
  return { prompt, ...route(rules, question.trim()) };
}

export function evaluate(templates, { threshold, protect, extra, expected }) {
  if (!Number.isInteger(threshold) || threshold < 0 || threshold > 100) {
    throw new Error("最低正确率须为 0 到 100 的整数。");
  }
  const a = parseTemplate(templates.baseline);
  const b = parseTemplate(templates.candidate);
  const dataset = [...questions];
  if (extra.trim()) dataset.push(["X1", extra.trim(), expected]);
  const results = dataset.map(([id, question, target]) => {
    const before = route(a, question).action;
    const after = route(b, question).action;
    const change = after === target ? (before === target ? "保持" : "改对") :
      (before === target ? "退步" : "仍错");
    return { id, question, target, before, after, change };
  });
  const count = predicate => results.filter(predicate).length;
  const correctA = count(r => r.before === r.target);
  const correctB = count(r => r.after === r.target);
  const gains = count(r => r.change === "改对");
  const losses = count(r => r.change === "退步");
  const blockers = [];
  if (correctB * 100 < threshold * results.length) blockers.push("未达到 " + threshold + "%");
  if (protect && losses) blockers.push("有 " + losses + " 题退步");
  return {
    version: "cropwise-routing-v1", templates, threshold, protect, correctA, correctB,
    gains, losses, blockers, passed: blockers.length === 0, results,
  };
}
