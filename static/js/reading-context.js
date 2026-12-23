// Only pass reading state between links on the same site. Never persist the
// search string in a cookie, server request, or browser preference.
(() => {
  // Next changes pages without reloading the document. Dispose the previous
  // page's listeners when its React link is unmounted.
  let cleanup;
  function mount() {
    cleanup?.();
    cleanup = bindReadingContext();
  }
  document.addEventListener("reading:mount", mount);
  document.addEventListener("reading:unmount", () => cleanup?.());
  if (document.querySelector("[data-theme-manager]")) mount();
})();

function bindReadingContext() {
  const lifetime = new AbortController();
  const { signal } = lifetime;
  const manager = document.querySelector("[data-theme-manager]");
  const center = document.getElementById("theme-content-paths");
  // During Next hydration a hidden server copy may precede the active route.
  // Keep the link and the measured article in the same main element.
  const nextLink = document.querySelector("[data-reading-center]:not([hidden] *)")
    || document.querySelector("[data-reading-center]");
  const requested = new URLSearchParams(location.search).get("read");
  const path = center ? (JSON.parse(center.textContent).includes(requested) ? requested : "")
    : manager?.dataset.themeContent || nextLink?.dataset.readingCenter;
  if (!path) return;
  // Catalog links are usable as soon as they are parsed, even when the
  // deferred menu hasn't loaded. Always resolve from the original theme root.
  const roots = new Map();
  if (center) {
    manager.dataset.themeContent = path;
    manager.querySelectorAll("[data-theme-option]").forEach(({ dataset }) => {
      roots.set(dataset.themeId, dataset.themePath);
    });
  }

  const index = path === "blog/";
  const library = path === "library/";
  const fragmentPage = path === "portfolio/" || path === "agent-roadmap/" || path === "agent-lab/";
  const zh = document.documentElement.lang.startsWith("zh") || Boolean(nextLink);
  const resume = /^#resume=(\d{1,5})\.(\d{1,4})\.(\d{1,4})$/;
  function state() {
    const params = new URLSearchParams(location.search);
    const section = location.pathname.match(/\/blog\/page\/(\d+)\/?$/);
    const page = params.get("page") || (!params.get("tag") && section?.[1]);
    const hash = new URLSearchParams(location.hash.slice(1));
    const query = hash.get("q") || params.get("q") || "";
    return { query, section: hash.get("section"), tag: params.get("tag") || "", page: /^[1-9]\d{0,5}$/.test(page) ? Number(page) : 1 };
  }

  // Keep existing hrefs (including encoded slashes) intact when there is no
  // filter. Never resolve a user-provided URL as a destination.
  function transfer(link) {
    const url = new URL(link.href);
    if (url.origin !== location.origin) return;
    if (center && link.hasAttribute("data-theme-visit")) {
      const root = roots.get(link.dataset.themeId);
      if (!root) return;
      url.pathname = root + path;
      if (link.classList.contains("tc-preview-link") && link.querySelector("span")) {
        link.textContent = zh ? "用此主题阅读 ↗" : "Read in this theme ↗";
      }
    } else if (center && link.classList.contains("theme-manager-center-link")) {
      url.searchParams.set("read", path);
    }
    if (fragmentPage) {
      // The guide uses anchors for chapters and notes, plus fragment-only filters.
      url.hash = location.hash;
    } else if (index || library) {
      const { query, tag, page, section } = state();
      if (index) {
        if (tag) url.searchParams.set("tag", tag);
        else if (url.searchParams.has("tag")) url.searchParams.delete("tag");
        if (page > 1) url.searchParams.set("page", page);
        else if (url.searchParams.has("page")) url.searchParams.delete("page");
      }
      const sections = ["articles", "projects", "profile", "resources", "labs"];
      const hash = new URLSearchParams({ q: query });
      if (library && sections.includes(section)) hash.set("section", section);
      url.hash = query ? hash.toString()
        : library && sections.includes(location.hash.slice(1)) ? location.hash : "";
    } else if (center) {
      url.hash = resume.test(location.hash) ? location.hash : "";
    } else {
      url.hash = bookmark();
    }
    if (url.href !== link.href) link.href = url;
  }
  const targets = "[data-theme-visit], .theme-manager-center-link, [data-reading-center], [data-continue-reading]";
  const update = () => document.querySelectorAll(targets).forEach(transfer);
  // The inline reader can run before the menu links and catalog cards are parsed.
  if (document.readyState === "loading") {
    document.addEventListener("readystatechange", update, { once: true, signal });
  }
  document.addEventListener("reading:change", update, { signal });
  window.addEventListener("popstate", update, { signal });
  window.addEventListener("hashchange", update, { signal });
  for (const type of ["click", "auxclick", "contextmenu"]) {
    document.addEventListener(type, event => {
      const link = event.target.closest?.(targets);
      if (link) transfer(link);
    }, { capture: true, signal });
  }

  // Read the chapter and the fraction inside it, since fonts and line breaks
  // vary by theme. The whole-text fraction covers missing or unmatched headings.
  const reader = nextLink?.closest("main") || document;
  const prose = !center && !index && !library && !fragmentPage && reader.querySelector(
    "[data-reader-prose], .jr-prose, .et-prose, .cp77-prose, .at-prose, .ep-prose, .aps-prose, " +
    ".minimal-core-body, [class$='-article-body'], .post-body, .post-content"
  );
  const line = () => Math.min(140, innerHeight * 0.24);
  const clamp = n => Math.min(1, Math.max(0, n));
  const permille = n => Math.round(clamp(n) * 1000);
  function points() {
    const rect = prose.getBoundingClientRect();
    return [rect.top, ...Array.from(prose.querySelectorAll("h2,h3"), h => h.getBoundingClientRect().top), rect.bottom];
  }
  function bookmark() {
    if (!prose || scrollY < 80) return "";
    const ys = points();
    const y = line();
    if (y < ys[0]) return "";
    const i = Math.min(ys.length - 2, ys.findLastIndex(v => v <= y));
    const part = permille((y - ys[i]) / Math.max(1, ys[i + 1] - ys[i]));
    const total = permille((y - ys[0]) / Math.max(1, ys.at(-1) - ys[0]));
    return "resume=" + [i, part, total].join(".");
  }
  function restore() {
    const match = location.hash.match(resume);
    if (!match || !prose) return;
    const [i, part, total] = match.slice(1).map(Number);
    if (part > 1000 || total > 1000) return;
    function move() {
      const ys = points();
      const y = i + 1 < ys.length ? ys[i] + (ys[i+1] - ys[i]) * part / 1000
        : ys[0] + (ys.at(-1) - ys[0]) * total / 1000;
      window.scrollBy({ top: y - line(), behavior: "instant" });
    }
    const observer = new ResizeObserver(move);
    const control = new AbortController();
    const stop = () => { observer.disconnect(); control.abort(); };
    for (const type of ["wheel", "touchstart", "pointerdown", "keydown", "pagehide", "hashchange"]) {
      window.addEventListener(type, stop, { signal: control.signal, passive: true });
    }
    signal.addEventListener("abort", stop);
    observer.observe(prose);
    setTimeout(stop, 5000);
    move();
  }

  if (prose) {
    const note = manager?.querySelector("[data-translation-note]");
    if (note) {
      const fallback = note.querySelector("a");
      const label = zh ? "暂无英文版，浏览英文目录" : "No Chinese translation. Browse the Chinese library";
      document.querySelectorAll("header a, nav a, a[lang]").forEach(a => {
        if (/^(EN|English|中|中文)$/i.test(a.textContent.trim())) {
          a.href = fallback.href;
          a.title = label;
          a.setAttribute("aria-label", label);
        }
      });
      prose.before(note);
    }
    const routes = manager?.querySelectorAll(".agent-route-link");
    if (routes?.length) prose.after(...routes);
    restore();
    const link = nextLink || manager.querySelector(".theme-manager-center-link");
    const button = document.createElement("a");
    button.dataset.continueReading = "";
    button.href = link.href;
    button.textContent = zh ? "换主题续读" : "Switch theme";
    document.body.append(button);
    const actions = [...prose.querySelectorAll("button, [data-rich-code-copy]")];
    const show = () => {
      const rect = prose.getBoundingClientRect();
      button.hidden = scrollY < 80 || rect.top > line() || rect.bottom < line();
      if (button.hidden || !actions.length) return;
      // Keep code-copy controls reachable at the lower edge of narrow pages.
      const left = button.getBoundingClientRect().left;
      const overlaps = actions.some(action => {
        const box = action.getBoundingClientRect();
        return box.right > left && box.top < innerHeight && box.bottom > innerHeight - 64;
      });
      button.classList.toggle("above-action", overlaps);
    };
    window.addEventListener("scroll", show, { passive: true, signal });
    window.addEventListener("resize", show, { passive: true, signal });
    signal.addEventListener("abort", () => button.remove());
    show();
  }
  manager?.addEventListener("toggle", update, { signal });
  update();
  return () => lifetime.abort();
}
