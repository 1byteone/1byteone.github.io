// Only the fixed questions have embeddings. Keep follow-up text out of ranking.
function rankings(docs, example, rank) {
  const lexical = rank([...new Set(example.keywords.toLowerCase().split(/\s+/))], "all", docs);
  const dense = docs.map(doc => ({
    doc, score: example.scores[doc.url.split("/").filter(Boolean).at(-1)]
  })).sort((a, b) => b.score - a.score);
  const positions = rows => new Map(rows.map(({ doc }, i) => [doc, i + 1]));
  const keywordRank = positions(lexical);
  const semanticRank = positions(dense);
  const contribution = position => position ? 1 / (60 + position) : 0;
  const fused = docs.map(doc => {
    const keyword = keywordRank.get(doc);
    const semantic = semanticRank.get(doc);
    return { doc, keyword, semantic, score: contribution(keyword) + contribution(semantic) };
  }).sort((a, b) => b.score - a.score);
  return { lexical, dense, fused };
}

function setupModel(root, zh, prompt) {
  const get = id => root.querySelector("#pw-" + id);
  const check = get("check-model");
  const generate = get("generate");
  const stop = get("stop");
  const answer = get("answer");
  const status = get("model-status");
  const text = [{ type: "text", languages: [zh ? "zh" : "en"] }];
  const options = { expectedInputs: text, expectedOutputs: text };
  const unavailable = zh
    ? "此浏览器没有已就绪的中文模型。仍可查看来源和复制提示词。"
    : "No English model is ready in this browser. You can still inspect sources and copy the prompt.";
  const ready = zh ? "本地模型就绪。" : "On-device model ready.";
  let active = null;
  let available = null;

  function reset() {
    active?.abort();
    active = null;
    answer.textContent = "";
    answer.hidden = true;
    check.hidden = !!available;
    generate.hidden = !available;
    generate.disabled = !prompt.value;
    stop.hidden = true;
    status.textContent = available === null ? "" : (available ? ready : unavailable);
  }

  check.addEventListener("click", async () => {
    check.disabled = true;
    try {
      // Avoid requesting unsupported language options when no model is installed.
      const model = window.LanguageModel;
      available = await model?.availability() === "available"
        && await model.availability(options) === "available";
    } catch {
      available = false;
    }
    check.disabled = false;
    reset();
    if (available && !generate.disabled) generate.focus({ preventScroll: true });
  });
  root.querySelector(".pw-ask").addEventListener("toggle", event => {
    if (!event.target.open) reset();
  });
  window.addEventListener("pagehide", reset);
  stop.addEventListener("click", () => {
    reset();
    status.textContent = zh ? "已停止。" : "Stopped.";
    generate.focus();
  });
  generate.addEventListener("click", async () => {
    if (!available || !prompt.value || active) return;
    const task = new AbortController();
    active = task;
    const { signal } = task;
    const input = prompt.value;
    answer.textContent = "";
    answer.hidden = true;
    generate.hidden = true;
    stop.hidden = false;
    stop.focus({ preventScroll: true });
    status.textContent = zh ? "正在本地生成…" : "Generating on this device…";
    let session;
    try {
      session = await window.LanguageModel.create({ ...options, signal });
      if (signal.aborted) return;
      const output = await session.prompt(input, { signal });
      if (signal.aborted) return;
      if (!output.trim()) throw new Error("Empty answer");
      answer.textContent = output;
      answer.hidden = false;
      status.textContent = zh ? "本地模型回答，请核对引用。" : "On-device answer. Verify the citations.";
    } catch {
      if (!signal.aborted) status.textContent = zh
        ? "生成失败。可以减少引用条数，或复制提示词。"
        : "Generation failed. Try fewer sources or copy the prompt.";
    } finally {
      session?.destroy();
      if (active === task) {
        active = null;
        generate.hidden = false;
        if (document.activeElement === stop) generate.focus({ preventScroll: true });
        stop.hidden = true;
      }
    }
  });

  return reset;
}

export function initComparison(root, docs, rank, copyText, zh) {
  const get = id => root.querySelector("#pw-" + id);
  const examples = JSON.parse(get("examples").textContent);
  const buttons = root.querySelectorAll(".pw-case button");
  const limit = get("k");
  const source = get("evidence");
  const prompt = get("context");
  const question = get("followup");
  const clipboard = get("clipboard");
  const reset = setupModel(root, zh, prompt);
  let lists;

  function updatePrompt() {
    const query = question.value.trim();
    const hits = lists[source.value].slice(0, Number(limit.value));
    const instruction = zh
      ? "只依据以下资料摘要回答问题，按编号引用证据。资料不足时明确指出缺失的信息。"
      : "Answer using only the supplied summaries. Cite sources by number and state what is missing if evidence is insufficient.";
    prompt.value = query && hits.length ? [instruction, query, ...hits.map(({ doc }, i) =>
      "[" + (i + 1) + "] " + doc.title + "\n" + doc.summary + "\n" + new URL(doc.url, location.href).href
    )].join("\n\n") : "";
    get("copy-context").disabled = !prompt.value;
    clipboard.textContent = "";
    reset();
  }

  function showRankings() {
    for (const [method, rows] of Object.entries(lists)) {
      const items = rows.slice(0, Number(limit.value)).map(({ doc, score }) => {
        const item = document.createElement("li");
        const link = document.createElement("a");
        link.href = doc.url;
        link.textContent = doc.title;
        const value = document.createElement("span");
        value.textContent = method === "lexical" ? String(score) : score.toFixed(5);
        item.append(link, value);
        return item;
      });
      const list = get(method);
      list.replaceChildren(...items);
      if (!items.length) {
        const empty = document.createElement("li");
        empty.textContent = zh ? "没有匹配的关键词" : "No keyword matches";
        list.append(empty);
      }
    }
    const keywordOption = source.querySelector('[value="lexical"]');
    keywordOption.disabled = !lists.lexical.length;
    if (keywordOption.disabled && source.value === "lexical") source.value = "fused";
    const first = lists.fused[0];
    const term = n => n ? "1 / (60 + " + n + ")" : "0";
    get("equation").textContent = first.doc.title + " · " + term(first.keyword)
      + " + " + term(first.semantic) + " = " + first.score.toFixed(5);
    updatePrompt();
  }

  function choose(index) {
    const example = examples[index];
    buttons.forEach((button, i) => button.setAttribute("aria-pressed", String(i === index)));
    get("question").textContent = example.question;
    get("terms").textContent = example.keywords;
    question.value = example.question;
    lists = rankings(docs, example, rank);
    showRankings();
  }

  buttons.forEach((button, i) => button.addEventListener("click", () => choose(i)));
  limit.addEventListener("change", showRankings);
  source.addEventListener("change", updatePrompt);
  question.addEventListener("input", updatePrompt);
  get("copy-context").addEventListener("click", () => copyText(prompt, clipboard));
  // Start with a question where the two methods surface different sources.
  choose(zh ? 1 : 5);
  root.hidden = false;
  document.querySelector('#lab a[href="#retrieval"]').hidden = false;
  if (location.hash === "#retrieval") root.scrollIntoView();
}
