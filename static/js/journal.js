(() => {
  const toc = document.querySelector(".jr-toc details");
  if (toc) {
    const wide = matchMedia("(min-width: 1024px)");
    const resize = () => { toc.open = wide.matches; };
    resize();
    wide.addEventListener("change", resize);
  }

  const index = document.querySelector(".jr-index");
  const native = !index && document.querySelector("[data-reader-search]");
  if (!index && !native) return;
  const size = index ? Number(index.dataset.size) : 7;
  const root = index ? index.dataset.root : location.pathname;
  const search = index ? index.querySelector(".jr-query") : native.querySelector("input");
  const list = index ? index.querySelector(".jr-rows") : document.querySelector("[data-reader-row]").parentElement;
  const rows = index ? [...index.querySelector(".jr-others").content.children] : [...list.children];
  const select = index ? index.querySelector(".jr-filter") : document.createElement("select");
  const empty = document.querySelector(index ? ".jr-empty" : "[data-reader-empty]");
  const total = document.querySelector(index ? ".jr-count b" : "[data-reader-count]");
  const pages = [...document.querySelectorAll(".jr-pages a")];
  if (index) {
    // Reinsert the static page in its original order, including ties by date.
    rows.splice((Number(index.dataset.page) - 1) * size, 0, ...list.children);
  } else {
    // Keep the three full-list themes' original markup and no-script behavior.
    const zh = document.documentElement.lang.startsWith("zh");
    const controls = document.createElement("div");
    controls.className = "reading-filter";
    const labels = new Set(rows.flatMap(row => JSON.parse(row.dataset.readerTags) || []));
    select.setAttribute("aria-label", zh ? "按标签筛选" : "Filter by tag");
    select.add(new Option(zh ? "全部标签" : "All tags", ""));
    [...labels].sort().forEach(tag => select.add(new Option(tag, tag)));
    controls.append(select);
    list.before(controls);
    const nav = document.createElement("nav");
    nav.className = "reading-pages";
    nav.setAttribute("aria-label", zh ? "文章分页" : "Article pages");
    for (let i = 1; i <= Math.ceil(rows.length / size); i++) {
      const link = document.createElement("a");
      link.textContent = i;
      link.href = root + "?page=" + i;
      pages.push(link);
      nav.append(link);
    }
    list.after(nav);
    native.hidden = false;
    empty.querySelector("button").addEventListener("click", () => {
      search.value = select.value = "";
      change("pushState");
      search.focus();
    });
  }
  const normalize = value => value.normalize("NFKC").trim().toLowerCase();
  const tags = new Map(rows.map(row => [row, (JSON.parse(row.dataset.readerTags || row.dataset.tags) || []).map(normalize)]));
  const archive = document.body.classList.contains("jr-archive");
  if (archive && search) search.placeholder = document.documentElement.lang.startsWith("zh") ? "标题、标签或档案号" : "Title, tag or ID";
  const prompts = index?.querySelector(".jr-prompts");
  if (prompts) {
    prompts.hidden = false;
    search.placeholder = document.documentElement.lang.startsWith("zh") ? "标题、摘要或标签" : "Title, summary or tag";
    prompts.addEventListener("click", event => {
      const button = event.target.closest("[data-jr-query]");
      if (!button) return;
      select.value = "";
      search.value = button.dataset.jrQuery;
      change("pushState");
      search.focus();
    });
  }
  const toggle = index?.querySelector(".jr-toggle");
  if (toggle) {
    toggle.hidden = false;
    index.classList.add("jr-compact");
    toggle.addEventListener("click", () => {
      toggle.setAttribute("aria-pressed", String(!index.classList.toggle("jr-compact")));
    });
  }
  const urls = pages.map(link => link.href);

  function render() {
    const params = new URLSearchParams(location.search);
    const requested = normalize(params.get("tag") || "");
    const tag = requested === "all" ? "" : requested;
    const query = new URLSearchParams(location.hash.slice(1)).get("q") || params.get("q") || "";
    if (search.value !== query) search.value = query;
    const words = normalize(query).split(/\s+/);
    const matches = rows.filter(row => {
      const fields = tags.get(row);
      const ref = archive ? row.querySelector(".jr-reference")?.textContent || "" : "";
      const text = normalize([row.querySelector("a").textContent, ...fields, ref, prompts ? row.querySelector("p")?.textContent : ""].join(" "));
      return (!tag || fields.includes(tag)) && words.every(word => text.includes(word));
    });
    const count = Math.ceil(matches.length / size);
    const requestedPage = Number(params.get("page") || (tag || query || location.pathname === root ? 1 : index.dataset.page));
    const page = Math.min(count || 1, Number.isInteger(requestedPage) && requestedPage > 0 ? requestedPage : 1);
    select.value = [...select.options].find(option => normalize(option.value) === tag)?.value || "";
    total.textContent = matches.length;
    empty.hidden = matches.length !== 0;
    list.replaceChildren(...matches.slice((page - 1) * size, page * size));
    pages.forEach((link, i) => {
      const url = new URL(tag || query ? root : urls[i], location.origin);
      if (tag || query) {
        if (tag) url.searchParams.set("tag", select.value);
        if (query) url.hash = new URLSearchParams({ q: query });
        url.searchParams.set("page", i + 1);
      }
      link.href = url;
      link.hidden = i >= count;
      if (i + 1 === page) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
    document.dispatchEvent(new Event("reading:change"));
  }

  function change(method) {
    const url = new URL(root, location.origin);
    if (select.value) url.searchParams.set("tag", select.value);
    if (search.value) url.hash = new URLSearchParams({ q: search.value });
    // The static page may have been opened at /page/2/. Keep history
    // consistent when the selector resets it to the first page.
    history[method](null, "", url);
    render();
  }
  select.addEventListener("change", () => change("pushState"));
  search.addEventListener("input", () => change("replaceState"));
  window.addEventListener("popstate", render);
  render();
  select.hidden = false;
  search.hidden = false;
})();
