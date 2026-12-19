(() => {
  const form = document.querySelector(".map-tools form");
  const input = form.querySelector("input");
  const status = document.querySelector("#notes [role=status]");
  const empty = document.querySelector("[data-map-empty]");
  const links = [...document.querySelectorAll(".map-nav a")];
  const normalize = s => s.normalize("NFKC").trim().toLowerCase();
  const chapters = Array.from(document.querySelectorAll(".map-chapter"), section => ({
    section,
    rows: Array.from(section.querySelectorAll("li"), node => ({
      node, text: normalize([node.id, node.dataset.tags, node.querySelector("strong").textContent].join(" "))
    }))
  }));
  const ids = new Set(chapters.map(({section}) => section.id));
  let active = "";
  function render() {
    const words = normalize(input.value).split(/\s+/);
    const counts = new Map();
    let total = 0;
    for (const { section, rows } of chapters) {
      let visible = 0;
      for (const { node, text } of rows) {
        node.hidden = !words.every(word => text.includes(word));
        if (!node.hidden) visible++;
      }
      counts.set(section.id, visible);
      section.hidden = !visible || !!(active && section.id !== active);
      if (!section.hidden) total += visible;
      const next = section.querySelector(".map-next");
      if (next) next.hidden = !active || !!input.value;
    }
    counts.set("routes", [...counts.values()].reduce((sum, count) => sum + count, 0));
    for (const link of links) {
      link.querySelector("small").textContent = counts.get(link.hash.slice(1));
      if (link.hash === "#" + (active || "routes")) link.setAttribute("aria-current", "location");
      else link.removeAttribute("aria-current");
    }
    status.textContent = input.value ? (total ? "找到 " + total + " 篇笔记" : "没有匹配的笔记") : "";
    empty.hidden = !!total;
    document.dispatchEvent(new Event("reading:change"));
  }

  function restore() {
    const fragment = location.hash.slice(1);
    const params = new URLSearchParams(fragment);
    const selected = params.get("section") || fragment;
    active = ids.has(selected) ? selected : "";
    input.value = params.get("q") || "";
    render();
  }

  // Keep the query in the fragment, out of server logs and saved preferences.
  function change(id, push) {
    active = ids.has(id) ? id : "";
    const params = new URLSearchParams();
    if (input.value) {
      params.set("q", input.value);
      if (active) params.set("section", active);
    }
    const hash = params.toString() || active || "routes";
    history[push ? "pushState" : "replaceState"](null, "", "#" + hash);
    render();
  }
  form.hidden = links[0].hidden = false;
  form.addEventListener("submit", event => {
    event.preventDefault();
    document.getElementById("notes").focus();
  });
  form.addEventListener("reset", event => {
    event.preventDefault();
    input.value = "";
    change(active, false);
    input.focus();
  });
  input.addEventListener("input", () => change(active, false));
  document.addEventListener("click", event => {
    const link = event.target.closest(".map-nav a, .map-next, [data-map-empty] a, .map-hero a, .lib-bottom a[href='#top']");
    if (!link || event.defaultPrevented || event.button || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
    event.preventDefault();
    if (link.hash === "#top") {
      document.querySelector(".lib-brand").focus({preventScroll: true});
      window.scrollTo(0, 0);
      return;
    }
    if (!link.closest(".map-nav")) input.value = "";
    change(link.hash.slice(1), true);
    const target = document.getElementById(link.closest(".map-hero") ? "routes" : "notes");
    target.focus({preventScroll: true});
    target.scrollIntoView();
  });
  window.addEventListener("hashchange", restore);
  window.addEventListener("pageshow", restore);
  restore();
})();
