// The HTML is the complete, printable record. Only select among its known IDs.
(() => {
  const cases = [...document.querySelectorAll("[data-case]")];
  if (!cases.length) return;
  const menu = document.querySelector(".pf-index");
  const language = document.querySelector("[data-pf-language]");
  const cover = document.querySelector(".pf-cover img");
  const fallback = () => { cover.hidden = true; };
  cover.addEventListener("error", fallback);
  if (cover.complete && !cover.naturalWidth) fallback();

  // Only enhance the portfolio header. Touch keeps the native details toggle.
  const manager = document.querySelector("[data-theme-manager]");
  if (manager) {
    const trigger = manager.querySelector("summary");
    let timer, preview = false;
    const openPreview = () => {
      clearTimeout(timer);
      if (!manager.open) {
        manager.open = true;
        preview = true;
      }
    };
    const dismiss = () => {
      clearTimeout(timer);
      timer = setTimeout(() => {
        if (preview && !manager.matches(":focus-within, :hover")) manager.open = false;
      }, 180);
    };
    manager.addEventListener("pointerenter", event => {
      if (event.pointerType === "mouse") openPreview();
    });
    manager.addEventListener("pointerleave", dismiss);
    manager.addEventListener("focusout", dismiss);
    trigger.addEventListener("focus", () => {
      if (trigger.matches(":focus-visible")) openPreview();
    });
    trigger.addEventListener("click", event => {
      if (preview && manager.open) event.preventDefault();
      preview = false;
    });
    manager.addEventListener("toggle", () => {
      if (!manager.open) preview = false;
    });
  }

  function select(nav, current) {
    for (const link of nav.querySelectorAll("a")) {
      if (link.hash === "#" + current.id) link.setAttribute("aria-current", "true");
      else link.removeAttribute("aria-current");
    }
  }

  function render() {
    const target = document.getElementById(location.hash.slice(1));
    const trace = target?.matches(".pf-trace") ? target : null;
    const active = trace?.closest("[data-case]") || (cases.includes(target) ? target : cases[0]);
    const choice = trace || active.querySelector(".pf-trace");
    for (const item of cases) item.hidden = item !== active;
    for (const row of active.querySelectorAll(".pf-trace")) row.hidden = row !== choice;
    select(menu, active);
    select(active.querySelector(".pf-choices"), choice);
    language.hash = trace?.id || (active === target ? active.id : "");
    document.body.classList.add("pf-ready");
    document.dispatchEvent(new Event("reading:change"));
  }

  // Keep the comparison controls in place when switching between traces.
  document.querySelector("main").addEventListener("click", event => {
    const link = event.target.closest(".pf-index a, .pf-choices a");
    if (!link || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (location.hash !== link.hash) history.pushState(null, "", link.hash);
    render();
    if (menu.contains(link)) menu.scrollIntoView({block: "start"});
  });
  // In-page navigation must not discard the current comparison or its shareable URL.
  document.querySelectorAll('a[href="#cases"], a[href="#top"]').forEach(link => {
    link.addEventListener("click", event => {
      if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const destination = document.querySelector(link.hash);
      destination.scrollIntoView();
      destination.querySelector("[aria-current], a").focus({preventScroll: true});
    });
  });
  window.addEventListener("hashchange", render);
  window.addEventListener("popstate", render);
  render();
})();
