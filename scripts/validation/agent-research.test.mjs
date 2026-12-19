import assert from "node:assert/strict";
import test from "node:test";
import {
  terms, buildIndex, evidencePrompt, citationCheck, suite, comparePrompt, ruleAnswer, grade, breakdown,
} from "../../static/js/agent-lab/knowledge.js";
import { preset, order, executor } from "../../static/js/agent-lab/dag.js";
import { retrieve } from "../../static/js/agent-lab/core.js";
import { createLog, metrics } from "../../static/js/agent-lab/monitor.js";

const doc = (name, title, ...paragraphs) => ({ slug: "agent-" + name, title, paragraphs });

test("normalizes full width terms and forms overlapping Chinese pairs within a word", () => {
  assert.deepEqual(terms("ＭＣＰ 空游标、A_1 字 / 分页"), ["mcp", "空游", "游标", "a_1", "分页"]);
  assert.deepEqual(terms("..."), []);
});

test("rejects duplicate and unsafe source paths and empty corpora", () => {
  const a = doc("a", "标题", "语料");
  for (const docs of [[], [a, a], [doc("../", "标题", "正文")], [doc("a", "标题")], [doc("b", "标题", "!")]]) {
    assert.throws(() => buildIndex(docs));
  }
});

test("BM25 uses paragraph frequency and boosts title matches only for matching paragraphs", () => {
  const index = buildIndex([doc("a", "MCP", "mcp"), doc("b", "标题", "mcp"), doc("c", "MCP", "RRF")]);
  const hits = index.search("MCP mcp");
  assert.deepEqual(hits.map(hit => hit.slug), ["agent-a", "agent-b"]);
  const expected = Math.log(1 + 1.5 / 2.5);
  assert.ok(Math.abs(hits[1].score - expected) < 1e-10);
  assert.ok(Math.abs(hits[0].score - expected * 1.4) < 1e-10);
});

test("keeps one best passage per article and ignores isolated noise when there are stronger matches", () => {
  const index = buildIndex([
    doc("a", "翻页", "MCP 服务", "MCP 空游标"),
    doc("b", "游标", "MCP 工具"),
    doc("c", "实测", "MCP 空游标 分页"),
  ]);
  assert.deepEqual([index.size, index.paragraphs], [3, 4]);
  const hits = index.search("MCP 的空游标怎么处理？");
  assert.equal(hits.length, 2);
  assert.equal(hits.find(hit => hit.slug === "agent-a").paragraph, "MCP 空游标");
  assert.deepEqual(index.search("MCP 空游标", 1), hits.slice(0, 1));
  for (const q of ["", "？", "为什么", "不存在", "ZXY123"]) assert.deepEqual(index.search(q), []);
});

test("limits the evidence and question sent to the station and refuses empty evidence", () => {
  const hits = Array.from({ length: 5 }, () => ({ paragraph: "证".repeat(280) + "秘密", title: "未发送" }));
  const text = evidencePrompt("问".repeat(181), hits);
  assert.ok(text.length <= 1600);
  assert.deepEqual(text.match(/\[\d+\]/g), ["[1]", "[2]", "[3]", "[4]"]);
  assert.equal(text.match(/问+$/m)[0].length, 180);
  assert.doesNotMatch(text, /秘密|未发送/);
  assert.throws(() => evidencePrompt("提问", []));
});

test("citation checks require prose and at least one in-range reference with no out-of-range ids", () => {
  for (const text of ["", "[1]", "来源编号：[1]", "[1][2]", "继续翻页", "继续翻页[0]", "继续翻页[1][3]"]) {
    assert.equal(citationCheck(text, 2), false, text);
  }
  assert.equal(citationCheck("空游标仍要翻页[1]。[2]", 2), true);
});

test("both sides use the same selected CropWise questions and classification prompt", () => {
  assert.deepEqual(suite("single").map(([id]) => id), ["D1"]);
  assert.deepEqual(suite("pair").map(([id]) => id), ["W1", "D1"]);
  assert.equal(new Set(suite("full").map(([id]) => id)).size, 8);
  for (const [, question] of suite("full")) assert.ok(comparePrompt(question).endsWith("问题：" + question + "\n分类："));
});

test("a well-formed wrong label, extra prose and truncation have separate outcomes", () => {
  assert.equal(grade(" 诊断\n", "诊断", "stop"), "正确");
  assert.equal(grade("工具", "诊断", "stop"), "答错");
  assert.equal(grade("分类：诊断", "诊断", "stop"), "格式错误");
  assert.equal(grade("诊断", "诊断", "length"), "未完成");
  assert.deepEqual(breakdown(["正确", "答错", "格式错误", "失败", "未完成"], 8),
    { total: 8, correct: 1, wrong: 1, invalid: 1, failed: 1, partial: 1, pending: 3 });
});

test("full-suite baselines retain both the weather gain and the D1 regression", () => {
  const list = suite("full");
  const results = [0, 1].map(i => list.map(([, q, expected]) => grade(ruleAnswer(i, q), expected, "stop")));
  assert.deepEqual(results.map(r => breakdown(r, list.length).correct), [5, 7]);
  assert.deepEqual(results.map(r => r[list.findIndex(([id]) => id === "D1")]), ["正确", "答错"]);
});

test("DAG scheduling waits for both inputs regardless of edge insertion order", () => {
  for (const early of [true, false]) {
    const edges = preset(early).reverse();
    const plan = order(edges);
    assert.equal(new Set(plan).size, 6);
    for (const [from, to] of edges) assert.ok(plan.indexOf(from) < plan.indexOf(to));
    assert.equal(plan.at(-1), "output");
  }
});

test("DAG rejects disconnected components, cycles, illegal directions and duplicate edges", () => {
  const edges = preset(true);
  assert.throws(() => order(edges.slice(1)), /缺少/);
  assert.throws(() => order([...edges, ["limit", "filter"]]), /环/);
  for (const edge of [["filter", "words"], ["output", "merge"], ["other", "limit"], edges[0]]) {
    assert.throws(() => order([...edges, edge]), /无效/);
  }
});

test("six steps reproduce both retrieval presets for every selectable city and limit", () => {
  for (const city of ["南昌", "九江"]) for (const limit of [2, 3]) for (const early of [true, false]) {
    const edges = preset(early);
    const step = executor(edges, city, limit);
    const result = order(edges).map(() => step());
    assert.deepEqual(result.map(row => row.id), order(edges));
    assert.equal(result.filter(row => row.done).length, 1);
    assert.deepEqual(result.at(-1).output, [retrieve(city, 2025, limit)[early ? "early" : "late"]]);
    assert.equal(step(), null);
  }
});

test("a valid graph cannot publish raw out-of-scope records via a shortcut", () => {
  const step = executor([...preset(true), ["words", "output"]], "南昌", 3);
  for (let i = 0; i < 5; i++) assert.equal(step().done, false);
  assert.throws(step, /交稿被拦截/);
});

test("P95 uses nearest rank on closed operations, excluding missing first chunks from the mean", () => {
  const records = Array.from({ length: 20 }, (_, i) => ({ state: i ? "ok" : "failed", ms: 20 - i, first: null }));
  records[0].first = 7;
  records[1].first = 10;
  records.push({ state: "running", ms: 900, first: 100 });
  assert.deepEqual(metrics(records), { total: 20, ok: 19, p95: 19, first: 9, samples: 2 });
  assert.deepEqual(metrics([]), { total: 0, ok: 0, p95: null, first: null, samples: 0 });
});

test("cancelled operations retain the first chunk and cannot be completed by a late callback", () => {
  let now = 4;
  const log = createLog(undefined, () => now);
  const op = log.start("compare", true);
  now += 11;
  op.progress(1);
  now += 6;
  op.progress(3, 9);
  op.end("stopped");
  op.progress(7, 23);
  op.end();
  assert.deepEqual(log.list("local", "stopped"), [
    { id: 1, state: "stopped", action: "compare", scope: "local", first: 11, ms: 17, chunks: 3, tokens: 9 },
  ]);
  assert.deepEqual(log.list("browser"), []);
});

test("log admits only known fields, returns snapshots and retains the 50 newest operations", () => {
  const log = createLog();
  assert.throws(() => log.start("private", true));
  for (let i = 0; i < 51; i++) log.start("dag", false).end();
  const op = log.start("knowledge", true, "private");
  op.progress("private", "private");
  op.end("private");
  const rows = log.list();
  assert.equal(rows.length, 50);
  assert.equal(rows.at(-1).id, 3);
  assert.equal(rows[0].state, "failed");
  assert.doesNotMatch(JSON.stringify(rows), /private/);
  rows[0].state = "ok";
  assert.equal(log.list("local", "failed").length, 1);
});

test("clearing the journal prevents late progress from repopulating its records or pulse", () => {
  const updates = [];
  const log = createLog(row => updates.push(row?.id));
  const op = log.start("knowledge", true);
  log.clear();
  op.progress(9);
  op.end();
  assert.deepEqual(log.list(), []);
  assert.deepEqual(updates, [1, undefined]);
});
