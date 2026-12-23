// Run from the repository root against a Hugo build of the public site.
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { buildIndex } from "../../static/js/agent-lab/knowledge.js";
import { evaluate, methods, readVectors, retrieve, summarize } from "../../static/js/agent-lab/hybrid.js";

const path = process.argv[2] ?? "public/catalog";
const docs = JSON.parse(await readFile(join(path, "agent-corpus.json"), "utf8"));
const cases = JSON.parse(await readFile("data/agent_queries.json", "utf8"));
const data = await readFile(join(path, "agent-vectors.bin"));
const vectors = await readVectors(Uint8Array.from(data).buffer, docs, cases.map(row => row.q));
const index = buildIndex(docs);
const settings = { depth: 10, constant: 60, threshold: 0.4, k: 3 };
const report = cases.map(({ q, grades }) => {
  const { rankings, exact } = retrieve(index, vectors, q, settings);
  if (!exact) throw Error("Missing question vector");
  return { q, grades, results: Object.fromEntries(Object.entries(rankings).map(([key, rows]) =>
    [key, { ...evaluate(rows, grades, settings.k), hits: rows.slice(0, settings.k).map(({ slug, score, offset }) =>
      ({ slug, score, offset })) }])) };
});

function summary(sample) {
  return Object.fromEntries(Object.keys(methods).map(key =>
    [key, summarize(sample.map(item => item.results[key]))]));
}
console.log(JSON.stringify({ settings, original: summary(report.slice(0, 7)), full: summary(report), report }, null, 2));
