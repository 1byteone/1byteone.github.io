(() => {
  const zh = document.documentElement.lang === "zh";
  const isles = document.querySelector("#isles");
  const button = document.querySelector("[data-node]");
  const lab = document.querySelector("#lab");

  document.addEventListener("reader:color", event => {
    for (const source of document.querySelectorAll(".pw-station source, .pw-art source")) {
      source.media = event.detail.dark ? "all" : "not all";
    }
  });
  for (const image of document.querySelectorAll(".pw-icon, .pw-art img, .pw-station img, .pw-device, .pw-mark")) {
    function fallback() {
      image.hidden = true;
      image.parentElement.classList.add("art-missing");
    }
    image.addEventListener("error", fallback);
    image.addEventListener("load", () => {
      image.hidden = false;
      image.parentElement.classList.remove("art-missing");
    });
    if (image.complete && !image.naturalWidth) fallback();
  }

  function revealRoute() {
    const target = document.getElementById(location.hash.slice(1));
    if (!isles || !target || !isles.contains(target)) return;
    isles.open = true;
    if (target.matches("details")) target.open = true;
    target.scrollIntoView({ block: "start" });
  }
  if (isles) {
    window.addEventListener("hashchange", revealRoute);
    for (const link of document.querySelectorAll(".pin, .pw-header a[href$='#isles']")) {
      link.addEventListener("click", () => {
        if (location.hash === link.hash) revealRoute();
      });
    }
    revealRoute();
  }

  function completed(slug) {
    try {
      return localStorage.getItem("pw-node-" + slug) === "true";
    } catch {
      return false;
    }
  }

  function refresh() {
    if (button) {
      const done = completed(button.dataset.node);
      button.hidden = false;
      button.setAttribute("aria-pressed", String(done));
      button.textContent = done ? (zh ? "已完成 · 撤销" : "Completed · Undo") : (zh ? "标记完成" : "Mark complete");
    }
    if (!isles) return;
    let total = 0;
    let count = 0;
    for (const route of isles.querySelectorAll(".pw-map details")) {
      const nodes = route.querySelectorAll("[data-route-node]");
      let done = 0;
      for (const node of nodes) {
        const checked = completed(node.dataset.routeNode);
        node.classList.toggle("done", checked);
        if (checked) done++;
      }
      const status = route.querySelector(".pw-progress");
      status.hidden = false;
      status.textContent = done + " / " + nodes.length;
      total += nodes.length;
      count += done;
    }
    const meter = isles.querySelector(".pw-total");
    meter.hidden = false;
    meter.querySelector("progress").max = total;
    meter.querySelector("progress").value = count;
    meter.querySelector("output").textContent = count + " / " + total;
  }
  button?.addEventListener("click", () => {
    const done = !completed(button.dataset.node);
    const status = button.parentElement.querySelector("[role=status]");
    try {
      localStorage.setItem("pw-node-" + button.dataset.node, String(done));
      status.textContent = zh ? "进度已保存在此浏览器。" : "Progress saved in this browser.";
      refresh();
    } catch {
      status.textContent = zh ? "浏览器存储不可用，进度保存失败。" : "Browser storage unavailable. Progress could not be saved.";
    }
  });
  window.addEventListener("pageshow", refresh);
  window.addEventListener("storage", refresh);
  refresh();

  if (!lab) return;
  const docs = JSON.parse(document.querySelector("#pw-corpus").textContent);
  const form = lab.querySelector("form");
  const input = form.querySelector("#query");
  const limit = form.querySelector("#limit");
  const results = form.querySelector("ol");
  const status = form.querySelector("#pw-status");
  const modes = form.querySelectorAll("[data-mode]");
  const router = form.querySelector("#pw-router");
  const scope = form.querySelector("#pw-scope");
  const trace = form.querySelector("#pw-trace");
  const coding = form.querySelector("#pw-coding");
  const prompt = form.querySelector("#pw-prompt");
  const copyStatus = coding.querySelector("[role=status]");
  const scoreNote = form.querySelector("#pw-score");
  let mode = "search";

  function routeQuery(query) {
    if (mode !== "agent") return { query, section: "all" };
    const prefix = query.match(/^(项目|文章|projects?\b|articles?\b)\s*/i);
    let section = scope.value;
    if (section === "auto") {
      section = prefix ? (/^(项目|project)/i.test(prefix[1]) ? "projects" : "blog") : "all";
    }
    return { query: query.slice(prefix?.[0].length || 0), section };
  }

  function rank(keywords, section, corpus = docs) {
    const ranked = [];
    for (const doc of corpus) {
      if (section !== "all" && doc.section !== section) continue;
      const points = (field, weight) => {
        const value = field.toLowerCase();
        return keywords.reduce((sum, word) => sum + (value.includes(word) ? weight : 0), 0);
      };
      const title = points(doc.title, 4);
      const tags = points(doc.tags, 2);
      const summary = points(doc.summary, 1);
      const score = title + tags + summary;
      if (score) ranked.push({ doc, score, title, tags, summary });
    }
    return ranked.sort((a, b) => b.score - a.score);
  }

  function buildPrompt(query, hits) {
    const task = zh
      ? "请为「" + query + "」设计一个最小可运行示例，给出实现、边界条件和测试命令。逐条标注参考编号，资料不足时列出需确认的假设。"
      : "Build a minimal runnable example for “" + query + "”. Include code, edge cases and test commands. Cite sources by number and flag assumptions when evidence is missing.";
    return [task, ...hits.map(({ doc }, i) =>
      "[" + (i + 1) + "] " + doc.title + "\n" + doc.summary + "\n" + new URL(doc.url, location.href).href
    )].join("\n\n");
  }

  function search() {
    const start = performance.now();
    const { query, section } = routeQuery(input.value.trim());
    const keywords = [...new Set(query.toLowerCase().split(/\s+/).filter(Boolean))];
    const ranked = rank(keywords, section);
    const hits = ranked.slice(0, Number(limit.value));
    const elapsed = performance.now() - start;
    const duration = elapsed < 0.1 ? "<0.1" : elapsed.toFixed(1);
    results.replaceChildren();
    status.textContent = keywords.length
      ? ranked.length + (zh ? " 条命中" : " matches") + " · " + duration + " ms"
      : (zh ? "输入关键词或选择示例。" : "Enter keywords or pick an example.");
    if (keywords.length && !hits.length) {
      status.textContent += zh ? " · 没有可用证据，试试其他关键词或来源。" : " · No evidence. Try another keyword or source.";
    }
    for (const { doc, score } of hits) {
      const item = document.createElement("li");
      const link = document.createElement("a");
      const points = document.createElement("span");
      link.href = doc.url;
      link.textContent = doc.title;
      points.textContent = score + (zh ? " 分" : " pts");
      item.append(link, points);
      results.append(item);
    }

    const best = hits[0];
    scoreNote.textContent = best ? [
      (zh ? "标题 " : "Title ") + best.title,
      (zh ? "标签 " : "Tags ") + best.tags,
      (zh ? "摘要 " : "Summary ") + best.summary
    ].join(" + ") + " = " + best.score : "";
    scoreNote.parentElement.hidden = !best;
    router.hidden = mode !== "agent";
    trace.textContent = "route → search." + section + " → " + (hits.length ? "select(" + hits.length + ")" : "stop");
    coding.hidden = mode !== "coding" || !best;
    prompt.value = coding.hidden ? "" : buildPrompt(query, hits);
    copyStatus.textContent = "";
  }

  function setMode(next) {
    mode = next;
    for (const button of modes) button.setAttribute("aria-pressed", String(button.dataset.mode === mode));
    search();
  }

  form.hidden = false;
  form.addEventListener("submit", event => {
    event.preventDefault();
    search();
  });
  input.addEventListener("input", search);
  limit.addEventListener("change", search);
  scope.addEventListener("change", search);
  for (const button of modes) {
    button.addEventListener("click", () => setMode(button.dataset.mode));
  }
  for (const sample of form.querySelectorAll(".pw-samples button")) {
    sample.addEventListener("click", () => {
      input.value = sample.textContent;
      search();
    });
  }
  for (const button of document.querySelectorAll(".pw-topics [data-query]")) {
    button.hidden = false;
    button.addEventListener("click", () => {
      input.value = button.dataset.query;
      setMode("search");
      lab.scrollIntoView({ block: "start" });
      input.focus({ preventScroll: true });
      input.select();
    });
  }
  async function copyText(prompt, feedback) {
    const value = prompt.value;
    try {
      await navigator.clipboard.writeText(value);
      if (prompt.value === value) feedback.textContent = zh ? "已复制" : "Copied";
    } catch {
      if (prompt.value !== value) return;
      prompt.focus();
      prompt.select();
      feedback.textContent = zh ? "已选中，请手动复制。" : "Selected. Copy the text manually.";
    }
  }
  form.querySelector("#pw-copy").addEventListener("click", () => copyText(prompt, copyStatus));
  const comparison = document.querySelector("#retrieval");
  if (comparison) {
    import(new URL("pixel-retrieval.js", document.currentScript.src).href)
      .then(module => module.initComparison(comparison, docs.filter(doc => doc.indexed), rank, copyText, zh))
      .catch(error => console.warn("Pixel Lab comparison unavailable", error));
  }
  document.addEventListener("keydown", event => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      input.focus();
      input.select();
    }
  });
  const params = new URLSearchParams(location.search);
  const initial = [...modes].find(button => button.dataset.mode === params.get("mode"));
  if (initial && location.hash === "#lab") {
    input.value = (params.get("q") || input.value).slice(0, input.maxLength);
    setMode(initial.dataset.mode);
  } else {
    search();
  }
  window.addEventListener("pageshow", event => {
    if (event.persisted) search();
  });
})();

;(() => {
  const zh = document.documentElement.lang.startsWith("zh");
  for (const group of document.querySelectorAll("#drills [data-choices]")) {
    const trial = group.closest(".pw-trial");
    const answer = trial.querySelector(".pw-answer");
    const expected = answer.querySelector("strong").textContent;
    group.hidden = false;
    group.addEventListener("click", event => {
      const selected = event.target.closest("button");
      if (!selected) return;
      for (const button of group.children) button.setAttribute("aria-pressed", String(button === selected));
      const hit = selected.textContent === expected;
      trial.querySelector('[role="status"]').textContent = hit
        ? (zh ? "与记录一致。" : "Matches the trace.")
        : (zh ? "与记录不同，看看哪一步改变了结果。" : "Different outcome. Inspect the steps below.");
      answer.open = true;
    });
  }
})();