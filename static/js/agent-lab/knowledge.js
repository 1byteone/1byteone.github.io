import { defaults, preview, questions } from "./analysis.js";

// Overlapping Han bigrams preserve terms like 游标 without a segmenter dependency.
export function terms(value) {
  const words = value.normalize("NFKC").toLowerCase().match(/\p{Script=Han}+|[a-z0-9_]+/gu) ?? [];
  return words.flatMap(word => {
    if (/^[a-z0-9_]/.test(word)) return [word];
    const chars = Array.from(word);
    return chars.slice(1).map((c, i) => chars[i] + c);
  });
}

const stop = new Set(["什么", "怎么", "为什", "如何", "是否", "能不", "可以", "需要", "时候", "一个", "怎样"]);
export function queryTerms(question) {
  const clean = question.replace(/为什么|如何|怎么|什么|是否|还要|处理|[的了吗呢]/g, " ");
  return [...new Set(terms(clean.trim() || question))].filter(t => !stop.has(t));
}

export function buildIndex(docs) {
  if (!Array.isArray(docs) || !docs.length) throw new Error("知识库为空。");
  const rows = [];
  const df = new Map();
  const seen = new Set();
  let total = 0;
  for (const { slug, title, paragraphs } of docs) {
    if (!/^agent-[a-z0-9-]+$/.test(slug) || seen.has(slug) || !Array.isArray(paragraphs)
        || !paragraphs.length || typeof title !== "string") throw new Error("知识库条目不完整。");
    seen.add(slug);
    const heading = new Set(terms(title));
    for (const [offset, paragraph] of paragraphs.entries()) {
      const tokens = terms(paragraph);
      if (!tokens.length) continue;
      const counts = new Map();
      for (const term of tokens) counts.set(term, (counts.get(term) ?? 0) + 1);
      for (const term of counts.keys()) df.set(term, (df.get(term) ?? 0) + 1);
      total += tokens.length;
      rows.push({ slug, title, paragraph, offset, counts, heading, length: tokens.length });
    }
  }
  if (!rows.length) throw new Error("没有可索引的正文。");
  const average = total / rows.length;
  function search(question, limit = 3) {
    const query = queryTerms(question);
    if (!query.length) return [];
    const best = new Map();
    for (const row of rows) {
      const { slug, title, paragraph, counts, heading, length } = row;
      let score = 0;
      const matches = [];
      for (const word of query) {
        const tf = counts.get(word);
        if (!tf) continue;
        matches.push(word);
        const idf = Math.log(1 + (rows.length - df.get(word) + 0.5) / (df.get(word) + 0.5));
        score += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * length / average)) * (heading.has(word) ? 1.4 : 1);
      }
      if (!score || score <= (best.get(slug)?.score ?? 0)) continue;
      best.set(slug, { slug, title, paragraph, offset: row.offset, matches, score });
    }
    const ranked = [...best.values()].sort((a, b) => b.score - a.score);
    const coverage = Math.max(0, ...ranked.map(row => row.matches.length));
    return ranked.filter(row => row.matches.length >= Math.min(2, coverage)).slice(0, limit);
  }
  return { size: docs.length, paragraphs: rows.length, search };
}

export function evidencePrompt(question, hits) {
  if (!hits.length) throw new Error("缺少可引用的证据。");
  const lines = hits.slice(0, 4).map(({ paragraph }, i) => "[" + (i + 1) + "] " + paragraph.slice(0, 280));
  return "根据下面的原文，摘录能回答问题的一句完整原话，在结尾附上方括号里的来源编号。\n"
    + lines.join("\n") + "\n问题：" + question.slice(0, 180) + "\n回答：";
}

export function citationCheck(text, size) {
  const numbers = [...text.matchAll(/\[(\d+)\]/g)].map(match => Number(match[1]));
  const prose = text.replace(/\[\d+\]/g, "").replace(/来源编号|引用编号|来源|引用/g, "");
  return /[\p{L}]{2}/u.test(prose) && numbers.length > 0 && numbers.every(n => n >= 1 && n <= size);
}

export function suite(key) {
  if (key === "full") return questions;
  return questions.filter(([id]) => id === "D1" || (key === "pair" && id === "W1"));
}

export function comparePrompt(question) {
  return "你负责选择处理农户提问的服务。只输出一个分类名。\n问题：明天有暴雨吗？\n分类：工具"
    + "\n问题：茄子叶片发黄是病吗？\n分类：诊断\n问题：谢谢\n分类：通用"
    + "\n问题：怎样分阶段安排春耕？\n分类：拆解\n问题：" + question + "\n分类：";
}

export function ruleAnswer(index, question) {
  return preview(index === 0 ? defaults.baseline : defaults.candidate, question).action;
}

export function grade(answer, expected, reason) {
  if (reason !== "stop") return "未完成";
  const value = answer.trim();
  if (!["诊断", "工具", "通用", "拆解"].includes(value)) return "格式错误";
  return value === expected ? "正确" : "答错";
}

// Count every assigned question, including failures. Keep pending items visible on cancellation.
export function breakdown(grades, total) {
  const count = outcome => grades.filter(g => g === outcome).length;
  return { total, correct: count("正确"), wrong: count("答错"), invalid: count("格式错误"),
    failed: count("失败"), partial: count("未完成"), pending: total - grades.length };
}
