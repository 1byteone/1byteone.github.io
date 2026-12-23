import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { buildIndex } from "../../static/js/agent-lab/knowledge.js";
import { evaluate, readVectors, retrieve, summarize, vectorSearch } from "../../static/js/agent-lab/hybrid.js";

const docs = [
  { slug: "agent-a", title: "部署", paragraphs: ["记录部署", "设备迟到"] },
  { slug: "agent-b", title: "设备", paragraphs: ["设备的设备"] },
  { slug: "agent-c", title: "时钟", paragraphs: ["时钟记录"] },
];
const store = buildIndex(docs);
const fixed = new Map([["设备", [1, 0]]]);
const search = vectorSearch(docs, [[0.8, 0.6], [1, 0], [0, 1]],
  [[[0, 1], [1, 0]], [[0.6, 0.8]], [[0, 1]]], fixed);
const settings = { depth: 2, constant: 10, threshold: 0.4 };
const ids = rows => rows.map(r => r.slug);

test("independent article and passage scores change rank and return the correct source", () => {
  const { rankings, exact } = retrieve(store, search, "设备", settings);
  assert.ok(exact);
  assert.deepEqual(ids(rankings.dense), ["agent-b", "agent-a"]);
  assert.deepEqual(ids(rankings.rrf), ["agent-b", "agent-a"]);
  assert.equal(rankings.rrf[0].score, 1 / 11);
  assert.deepEqual(ids(rankings.rerank), ["agent-a", "agent-b"]);
  assert.equal(rankings.rerank[0].offset, 1);
  assert.equal(rankings.rerank[0].paragraph, "设备迟到");
  assert.equal(rankings.bm25[1].offset, 1);
});

test("RRF only counts one vote per article per list, and reranking respects the shortlist and floor", () => {
  const { rankings } = search("设备", store.search("时钟"), { ...settings, depth: 1 });
  assert.deepEqual(ids(rankings.rrf), ["agent-c", "agent-b"]);
  assert.equal(rankings.rrf[0].score, 0.5 / 11);
  assert.deepEqual(rankings.rerank, []);
  const strict = retrieve(store, search, "设备", { ...settings, threshold: 0.9 });
  assert.deepEqual(ids(strict.rankings.dense), ["agent-b"]);
  assert.deepEqual(ids(strict.rankings.rerank), ["agent-a"]);
});

test("a changed question projects matching terms and never reuses a fixed embedding", () => {
  const custom = retrieve(store, search, "时钟", settings);
  assert.equal(custom.exact, false);
  assert.deepEqual(custom.matched, ["时钟"]);
  assert.deepEqual(ids(custom.rankings.dense), ["agent-c", "agent-a"]);
  assert.equal(custom.rankings.dense[1].score, 0.6);
  const edited = retrieve(store, search, "设备？", settings);
  assert.equal(edited.exact, false);
  assert.deepEqual(edited.matched, ["设备"]);
  for (const q of ["  ", "Xyzzy", "？"]) {
    for (const list of Object.values(retrieve(store, search, q, settings).rankings)) assert.deepEqual(list, []);
  }
  assert.deepEqual(Object.keys(retrieve(store, null, "设备", settings).rankings), ["bm25"]);
});

test("metrics use all positives, graded gain, reciprocal first rank and a separate no-answer denominator", () => {
  const grades = { a: 1, b: 2 };
  const list = ["c", "a", "b"].map(slug => ({ slug }));
  const two = evaluate(list, grades, 2);
  assert.equal(two.recall, 0.5);
  assert.equal(two.rr, 0.5);
  const discount = 1 / Math.log2(3);
  assert.equal(two.ndcg, discount / (3 + discount));
  assert.deepEqual(evaluate(list, grades, 1), { recall: 0, first: 0, rr: 0, ndcg: 0 });
  const good = evaluate([{ slug: "b" }, { slug: "a" }], grades, 2);
  assert.equal(good.ndcg, 1);
  assert.deepEqual(summarize([good, evaluate([], grades, 2), evaluate([], {}, 2), evaluate(list, {}, 2)]),
    { total: 2, top: 1, recall: 0.5, mrr: 0.5, ndcg: 0.5, empty: 1, negatives: 2 });
  assert.equal(summarize([evaluate([], {}, 1)]).recall, null);
});

test("snapshot binds article order, paragraphs, questions and payload before any vector is used", async () => {
  const sha = value => createHash("sha256").update(value).digest("hex");
  const questions = ["测试"];
  const inputs = sha(JSON.stringify([docs.map(d => [d.slug, d.title, d.paragraphs]), questions]));
  const payload = Buffer.alloc(8 * 1024, 1);
  const header = { format: "bge-m3-int8-v1", inputs, payload: sha(payload) };
  const data = Uint8Array.from(Buffer.concat([Buffer.from(JSON.stringify(header) + "\n"), payload]));
  const index = await readVectors(data.buffer, docs, questions);
  assert.ok(index("测试", [], settings).exact);
  await assert.rejects(readVectors(data.buffer, docs.toReversed(), questions));
  const edited = structuredClone(docs);
  edited[0].paragraphs[0] += "新版本";
  await assert.rejects(readVectors(data.buffer, edited, questions));
  await assert.rejects(readVectors(data.buffer, docs, ["换题"]));
  await assert.rejects(readVectors(data.buffer.slice(0, -1), docs, questions));
  data[data.length - 1] = 4;
  await assert.rejects(readVectors(data.buffer, docs, questions));
});

test("seven historical targets stay in order alongside multi-relevance and negative cases", () => {
  const cases = JSON.parse(readFileSync("data/agent_queries.json", "utf8"));
  assert.deepEqual(cases.slice(0, 7).map(c => Object.keys(c.grades)), [
    "memory-scope", "cache-scope", "fair-queue", "image-capacity", "device-freshness", "cover-migration", "wasm-fuel",
  ].map(slug => ["agent-" + slug]));
  assert.equal(new Set(cases.map(c => c.q)).size, cases.length);
  assert.ok(cases.some(c => Object.keys(c.grades).length > 1));
  assert.ok(cases.some(c => !Object.keys(c.grades).length));
});
