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
      total += matches;
    }
    empty.hidden = !query || total > 0;
    status.textContent = query ? (zh ? `找到 ${total} 项` : `${total} results`) : "";
  }

  form.addEventListener("submit", event => event.preventDefault());
  form.addEventListener("reset", () => {
    requestAnimationFrame(filter);
    input.focus();
  });
  input.addEventListener("input", filter);
  window.addEventListener("pageshow", filter);
  form.hidden = false;
  filter();
})();
