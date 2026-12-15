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
  for (const image of document.querySelectorAll(".pw-icon, .pw-art img, .pw-station img")) {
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
  const input = form.querySelector("input");
  const limit = form.querySelector("select");
  const results = form.querySelector("ol");
  const status = form.querySelector("[role=status]");

  function search() {
    const start = performance.now();
    const keywords = new Set(input.value.toLowerCase().trim().split(/\s+/).filter(Boolean));
    const ranked = [];
    for (const doc of docs) {
      let score = 0;
      for (const word of keywords) {
        if (doc.title.toLowerCase().includes(word)) score += 4;
        if (doc.tags.toLowerCase().includes(word)) score += 2;
        if (doc.summary.toLowerCase().includes(word)) score++;
      }
      if (score) ranked.push({ doc, score });
    }
    ranked.sort((a, b) => b.score - a.score);
    const elapsed = performance.now() - start;
    const duration = elapsed < 0.1 ? "<0.1" : elapsed.toFixed(1);
    results.replaceChildren();
    status.textContent = keywords.size
      ? ranked.length + (zh ? " 条命中" : " matches") + " · " + duration + " ms"
      : (zh ? "输入关键词或选择示例。" : "Enter keywords or pick an example.");
    for (const { doc, score } of ranked.slice(0, Number(limit.value))) {
      const item = document.createElement("li");
      const link = document.createElement("a");
      const points = document.createElement("span");
      link.href = doc.url;
      link.textContent = doc.title;
      points.textContent = score + (zh ? " 分" : " pts");
      item.append(link, points);
      results.append(item);
    }
  }

  form.hidden = false;
  form.addEventListener("submit", event => {
    event.preventDefault();
    search();
  });
  input.addEventListener("input", search);
  limit.addEventListener("change", search);
  for (const sample of form.querySelectorAll("button[type=button]")) {
    sample.addEventListener("click", () => {
      input.value = sample.textContent;
      search();
    });
  }
  document.addEventListener("keydown", event => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      input.focus();
      input.select();
    }
  });
  window.addEventListener("pageshow", search);
  search();
})();
