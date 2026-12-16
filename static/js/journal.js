(() => {
  const toc = document.querySelector(".jr-toc details");
  if (toc) {
    const wide = matchMedia("(min-width: 1024px)");
    const resize = () => { toc.open = wide.matches; };
    resize();
    wide.addEventListener("change", resize);
  }

  const index = document.querySelector(".jr-index");
  if (!index) return;
  const select = index.querySelector(".jr-filter");
  const list = index.querySelector(".jr-rows");
  const pages = [...index.querySelectorAll(".jr-pages a")];
  const size = Number(index.dataset.size);
  const offset = (Number(index.dataset.page) - 1) * size;
  // Reinsert the static page at its original position, including ties by date.
  const rows = [...index.querySelector(".jr-others").content.children];
  rows.splice(offset, 0, ...list.children);
  const normalize = value => value.trim().toLowerCase();
  const tags = new Map(rows.map(row => [row, (JSON.parse(row.dataset.tags) || []).map(normalize)]));
  const urls = pages.map(link => link.href);

  function render() {
    const params = new URLSearchParams(location.search);
    const requested = normalize(params.get("tag") || "");
    const tag = requested === "all" ? "" : requested;
    const matches = tag ? rows.filter(row => tags.get(row).includes(tag)) : rows;
    const count = Math.ceil(matches.length / size);
    const requestedPage = Number(params.get("page") || (tag || location.pathname === index.dataset.root ? 1 : index.dataset.page));
    const page = Math.min(count || 1, Number.isInteger(requestedPage) && requestedPage > 0 ? requestedPage : 1);
    select.value = [...select.options].find(option => normalize(option.value) === tag)?.value || "";
    index.querySelector(".jr-count b").textContent = matches.length;
    index.querySelector(".jr-empty").hidden = matches.length !== 0;
    list.replaceChildren(...matches.slice((page - 1) * size, page * size));
    pages.forEach((link, i) => {
      const url = new URL(tag ? index.dataset.root : urls[i], location.origin);
      if (tag) {
        url.searchParams.set("tag", select.value);
        url.searchParams.set("page", i + 1);
      }
      link.href = url;
      link.hidden = i >= count;
      if (i + 1 === page) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    });
  }

  select.addEventListener("change", () => {
    const url = new URL(index.dataset.root, location.origin);
    if (select.value) url.searchParams.set("tag", select.value);
    // The static page may have been opened at /page/2/. Keep history
    // consistent when the selector resets it to the first page.
    history.pushState(null, "", url);
    render();
  });
  window.addEventListener("popstate", render);
  render();
  select.hidden = false;
})();
