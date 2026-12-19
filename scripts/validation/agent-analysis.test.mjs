import test from "node:test";
import assert from "node:assert/strict";
import {
  defaults, evaluate, horizon, invoice, nextEvent, parseTemplate, preview, traceAt,
} from "../../static/js/agent-lab/analysis.js";

test("the trace advances by observed events, including failure and a silent request", () => {
  const ticks = [0];
  while (ticks.at(-1) < horizon && ticks.length < 20) ticks.push(nextEvent(ticks.at(-1)));
  assert.deepEqual(ticks, [0, 45, 120, 280, 350, 650, 1400, 2000, 2500]);
  assert.equal(nextEvent(horizon), 0);
  assert.deepEqual(traceAt(45).filter(r => r.first).map(r => r.id), ["C"]);
  assert.equal(traceAt(350)[2].stages.at(-1).label, "失败");
  assert.deepEqual(traceAt(650).filter(r => r.ready).map(r => r.id), ["B"]);
  assert.equal(traceAt(2500).filter(r => r.ready).length, 2);
  assert.equal(traceAt(2500)[3].ended, false);
  assert.equal(traceAt(0).filter(r => r.first).length, 0);
});

const costs = {
  inputTokens: 12000, outputTokens: 600, prefix: 9000, rounds: 2, accepted: 1,
  fresh: 1, write: 1.25, read: 0.1, output: 4,
};

test("prefix tokens are billed once, regenerated drafts stay in delivery cost", () => {
  assert.deepEqual(invoice(costs), {
    fresh: 3000, write: 16.65, read: 6.3, uncached: 14.4,
    total: 22.95, baseline: 28.8, savings: 5.85, perAccepted: 22.95,
  });
  assert.equal(invoice({ ...costs, rounds: 1 }).savings, -2.25);
  assert.equal(invoice({ ...costs, accepted: 0 }).perAccepted, null);
  assert.equal(invoice({ ...costs, accepted: 2 }).perAccepted, 11.475);
  assert.equal(invoice({ ...costs, prefix: 0 }).savings, 0);
  assert.equal(invoice({ ...costs, read: 1.25, rounds: 3 }).total, 49.95);
  assert.equal(invoice({ ...costs, inputTokens: 1, prefix: 1, outputTokens: 0, write: 0.01, read: 0 }).total, 0.00001);
});

test("reject contradictory quantities, missing values and unsupported rates", () => {
  for (const patch of [{ prefix: 12001 }, { rounds: 0 }, { accepted: 3 }, { outputTokens: -1 },
    { fresh: NaN }, { write: 1.001 }, { inputTokens: 2.5 }, { prefix: -1 }, { rounds: 1001 }]) {
    assert.throws(() => invoice({ ...costs, ...patch }));
  }
});

test("prompt ordering matters, the question is literal data", () => {
  const q = "下雨后番茄怎么了";
  assert.equal(preview(defaults.baseline, q).action, "诊断");
  assert.equal(preview(defaults.candidate, q).action, "工具");
  assert.equal(preview(defaults.candidate, "$&<b>问</b>").prompt.split("问题：").at(-1), "$&<b>问</b>");
  assert.equal(preview("诊断：.*\n问题：{{问题}}", q).action, "通用");
  assert.throws(() => preview(defaults.baseline, " "));
  for (const text of ["", "诊断：下雨后", "问题：{{问题}}", "其他：天气\n问题：{{问题}}", "工具：雨、、雪\n问题：{{问题}}"]) {
    assert.throws(() => parseTemplate(text));
  }
});

const rules = { threshold: 80, protect: true, extra: "", expected: "诊断" };

test("an aggregate gain must not hide the D1 regression", () => {
  const report = evaluate(defaults, rules);
  assert.deepEqual([report.correctA, report.correctB, report.gains, report.losses], [5, 7, 3, 1]);
  assert.equal(report.results.find(row => row.change === "退步").id, "D1");
  assert.equal(report.passed, false);
  assert.equal(evaluate(defaults, { ...rules, protect: false }).passed, true);
  assert.equal(evaluate(defaults, { ...rules, protect: false, threshold: 88 }).passed, false);
  assert.throws(() => evaluate(defaults, { ...rules, threshold: NaN }));
});

test("correcting D1 does not imply a novel ninth case will pass", () => {
  const adjusted = { ...defaults, candidate: "诊断：下雨后\n" + defaults.candidate };
  assert.equal(evaluate(adjusted, rules).correctB, 8);
  assert.equal(evaluate(adjusted, rules).passed, true);
  const next = evaluate(adjusted, { ...rules, extra: "今天水稻什么病", threshold: 90 });
  assert.equal(next.results.length, 9);
  assert.equal(next.correctB, 8);
  assert.equal(next.passed, false);
  assert.equal(evaluate(defaults, rules).results.length, 8);
});
