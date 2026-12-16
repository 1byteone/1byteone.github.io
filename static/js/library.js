(() => {
  const form = document.querySelector(".lib-heading form");
  const input = form.querySelector("input");
  const status = form.querySelector("[role=status]");
  const empty = document.querySelector("[data-no-results]");
  const zh = document.documentElement.lang.startsWith("zh");
  const normalize = value => value.normalize("NFKC").toLowerCase();
  const groups = Array.from(document.querySelectorAll(".lib-sections section"), section => {
    const link = document.querySelector(`.lib-nav a[href="#${section.id}"]`);
    const entries = Array.from(section.querySelectorAll("[data-entry]"), node => ({
      node, text: normalize(node.textContent + " " + (node.dataset.tags || ""))
    }));
    return { section, link, entries };
  });

  function filter() {
    const query = normalize(input.value).trim();
    const words = query.split(/\s+/);
    let total = 0;
    for (const { section, link, entries } of groups) {
      let matches = 0;
      for (const { node, text } of entries) {
        node.hidden = !words.every(word => text.includes(word));
        if (!node.hidden) matches++;
      }
      const count = link.querySelector("small");
      if (count) count.textContent = matches;
      section.hidden = link.hidden = Boolean(query) && !matches;
      link.hash = query ? new URLSearchParams({ q: input.value.trim(), section: section.id }) : section.id;
      total += matches;
    }
    const originals = document.querySelector("[data-originals]");
    if (originals) {
      let found = 0;
      originals.querySelectorAll("[data-original]").forEach(link => {
        link.hidden = !words.every(word => normalize(link.textContent).includes(word));
        if (!link.hidden) found++;
      });
      originals.hidden = found === 0;
      total += found;
    }
    empty.hidden = !query || total > 0;
    status.textContent = query ? (zh ? `找到 ${total} 项` : `${total} results`) : "";
  }

  // Keep keywords out of HTTP requests, including when changing theme.
  function search() {
    const url = new URL(location.href);
    url.hash = input.value.trim() ? new URLSearchParams({ q: input.value.trim() }) : "";
    history.replaceState(history.state, "", url);
    filter();
    document.dispatchEvent(new Event("reading:change"));
  }
  function restore() {
    const params = new URLSearchParams(location.hash.slice(1));
    input.value = params.get("q") || "";
    filter();
    const target = groups.find(({ section }) => section.id === params.get("section"));
    if (target && !target.section.hidden) target.section.scrollIntoView();
  }
  form.addEventListener("submit", event => event.preventDefault());
  form.addEventListener("reset", () => {
    requestAnimationFrame(search);
    input.focus();
  });
  input.addEventListener("input", search);
  window.addEventListener("pageshow", restore);
  window.addEventListener("hashchange", restore);
  form.hidden = false;
  restore();
})();
