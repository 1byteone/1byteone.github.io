import { fuse } from "./core.js";
import { queryTerms, terms } from "./knowledge.js";

export const methods = { bm25: "BM25", dense: "向量", rrf: "RRF", rerank: "重排" };
const dimensions = 1024;

function normalize(vector) {
  let sum = 0;
  for (const x of vector) sum += x * x;
  if (!sum) throw new Error("空向量");
  const length = Math.sqrt(sum);
  return Float32Array.from(vector, x => x / length);
}

function cosine(a, b) {
  let value = 0;
  for (let i = 0; i < a.length; i++) value += a[i] * b[i];
  return value;
}

async function digest(bytes) {
  const hash = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(hash), b => b.toString(16).padStart(2, "0")).join("");
}

// Row order is part of the corpus snapshot. Never pair old rows with new prose.
export async function readVectors(buffer, docs, questions) {
  const bytes = new Uint8Array(buffer);
  const end = bytes.indexOf(10);
  if (end < 1 || end > 512) throw new Error("索引头损坏");
  const header = JSON.parse(new TextDecoder().decode(bytes.subarray(0, end)));
  const inputs = [docs.map(d => [d.slug, d.title, d.paragraphs]), questions];
  const count = docs.reduce((n, doc) => n + 1 + doc.paragraphs.length, questions.length);
  const data = new Int8Array(buffer, end + 1);
  if (header.format !== "bge-m3-int8-v1" || data.length !== count * dimensions
      || header.inputs !== await digest(new TextEncoder().encode(JSON.stringify(inputs)))
      || header.payload !== await digest(data)) throw new Error("向量索引与语料不一致");
  let cursor = 0;
  function next() {
    const row = data.subarray(cursor, cursor + dimensions);
    cursor += dimensions;
    return normalize(row);
  }
  const articles = docs.map(next);
  const passages = docs.map(d => d.paragraphs.map(next));
  const fixed = new Map(questions.map(q => [q, next()]));
  return vectorSearch(docs, articles, passages, fixed);
}

// For unseen questions, project terms onto the centroids of their supporting
// passages. This requires lexical overlap. It never looks up a nearby example.
export function vectorSearch(docs, articles, passages, fixed) {
  const postings = new Map();
  let count = 0;
  docs.forEach((doc, i) => doc.paragraphs.forEach((text, j) => {
    count++;
    for (const term of new Set(terms(text))) {
      if (!postings.has(term)) postings.set(term, []);
      postings.get(term).push(passages[i][j]);
    }
  }));

  function project(question) {
    const result = new Float32Array(articles[0].length);
    const matched = queryTerms(question).filter(term => postings.has(term));
    for (const term of matched) {
      const rows = postings.get(term);
      const weight = Math.log(1 + count / rows.length) / rows.length;
      for (const row of rows) {
        for (let i = 0; i < result.length; i++) result[i] += row[i] * weight;
      }
    }
    return { vector: matched.length ? normalize(result) : null, matched };
  }

  return function search(question, bm25, { depth, constant, threshold }) {
    const exact = fixed.has(question);
    const { vector, matched } = exact ? { vector: fixed.get(question) } : project(question);
    const rankings = { bm25, dense: [], rrf: [], rerank: [] };
    const result = { rankings, exact, matched };
    if (!vector) return result;

    // First retrieve by document. The score used for reranking is computed
    // independently from the individual passages, including the end of long notes.
    const dense = docs.map((doc, i) => ({ slug: doc.slug, score: cosine(vector, articles[i]) }))
      .filter(row => row.score >= threshold).sort((a, b) => b.score - a.score).slice(0, depth);
    const lists = [bm25, dense].map(list => list.map(row => row.slug));
    const fused = fuse(lists, constant);
    const evidence = new Map();
    for (const { id } of fused) {
      const i = docs.findIndex(doc => doc.slug === id);
      const { title, paragraphs } = docs[i];
      let best;
      for (const [offset, row] of passages[i].entries()) {
        const score = cosine(vector, row);
        if (!best || score > best.score) best = { slug: id, title, offset, paragraph: paragraphs[offset], score };
      }
      evidence.set(id, best);
    }
    rankings.dense = dense.map(row => ({ ...evidence.get(row.slug), score: row.score }));
    rankings.rrf = fused.map(({ id, score }) => ({ ...evidence.get(id), score }));
    rankings.rerank = fused.slice(0, depth).map(({ id }) => evidence.get(id))
      .filter(row => row.score >= threshold).sort((a, b) => b.score - a.score);
    return result;
  };
}

export function retrieve(store, vectors, question, options) {
  const bm25 = store.search(question, options.depth);
  return vectors ? vectors(question, bm25, options) : { rankings: { bm25 } };
}

function dcg(grades) {
  return grades.reduce((total, grade, i) => total + (2 ** grade - 1) / Math.log2(i + 2), 0);
}

export function evaluate(rows, grades, k) {
  const ideal = Object.values(grades).sort((a, b) => b - a);
  if (!ideal.length) return { empty: !rows.length };
  const hits = rows.slice(0, k).map(({ slug }) => grades[slug] ?? 0);
  const first = hits.findIndex(Boolean) + 1;
  return {
    first,
    recall: hits.filter(Boolean).length / ideal.length,
    rr: first ? 1 / first : 0,
    ndcg: dcg(hits) / dcg(ideal.slice(0, k)),
  };
}

export function summarize(samples) {
  const scored = samples.filter(x => x.first !== undefined);
  const negatives = samples.filter(x => x.empty !== undefined);
  const mean = key => scored.length ? scored.reduce((n, sample) => n + sample[key], 0) / scored.length : null;
  return {
    total: scored.length, top: scored.filter(x => x.first === 1).length,
    recall: mean("recall"), mrr: mean("rr"), ndcg: mean("ndcg"),
    empty: negatives.filter(x => x.empty).length, negatives: negatives.length,
  };
}
