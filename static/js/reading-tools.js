(() => {
  const root = document.documentElement;
  const color = document.querySelector("[data-reader-color]");
  const system = matchMedia("(prefers-color-scheme: dark)");
  const key = document.body.dataset.reader + "-scheme";
  const syncColor = () => {
    const dark = root.dataset.scheme ? root.dataset.scheme === "dark" : system.matches;
    color.setAttribute("aria-pressed", String(dark));
    if (root.dataset.scheme) document.dispatchEvent(new CustomEvent("reader:color", { detail: { dark } }));
  };
  try {
    const saved = localStorage.getItem(key);
    if (saved === "dark" || saved === "light") root.dataset.scheme = saved;
  } catch { /* Use the system setting when storage is disabled. */ }
  syncColor();
  color.hidden = false;
  system.addEventListener("change", syncColor);
  color.addEventListener("click", () => {
    const scheme = color.getAttribute("aria-pressed") === "true" ? "light" : "dark";
    root.dataset.scheme = scheme;
    syncColor();
    try { localStorage.setItem(key, scheme); } catch { /* Page-local preference. */ }
  });

  const search = document.querySelector("[data-reader-search]");
  if (search && document.querySelector("[data-theme-manager]")?.dataset.themeContent !== "blog/") {
    const input = search.querySelector("input");
    const count = document.querySelector("[data-reader-count]");
    const empty = document.querySelector("[data-reader-empty]");
    const entries = Array.from(document.querySelectorAll("[data-reader-row]"), row => ({
      row, text: (row.querySelector("a").textContent + " " + row.dataset.tags).toLowerCase()
    }));
    const filter = () => {
      const query = input.value.trim().toLowerCase();
      let visible = 0;
      for (const { row, text } of entries) {
        row.hidden = !text.includes(query);
        if (!row.hidden) visible++;
      }
      count.textContent = visible;
      empty.hidden = visible !== 0;
    };
    input.addEventListener("input", filter);
    window.addEventListener("pageshow", filter);
    empty.querySelector("button").addEventListener("click", () => {
      input.value = "";
      filter();
      input.focus();
    });
    search.hidden = false;
  }

  // Goldmark renders task lists as read-only checkboxes without labels.
  document.querySelectorAll('[data-reader-prose] li > input[type="checkbox"][disabled]').forEach(box => {
    box.setAttribute("aria-label", box.parentElement.textContent.trim());
  });
  document.querySelectorAll("[data-reader-prose] pre:not([tabindex])").forEach(block => {
    block.tabIndex = 0;
  });

  // Preserve the text link if a feature illustration cannot load.
  document.querySelectorAll("img[data-reader-art]").forEach(image => {
    const fallback = () => {
      image.hidden = true;
      image.parentElement.classList.add("art-missing");
    };
    image.addEventListener("error", fallback, { once: true });
    if (image.complete && !image.naturalWidth) fallback();
  });

  // Keep native details toggling on touch. A short grace period bridges
  // the gap between the summary and the floating quick-switch panel.
  const menu = document.querySelector("header [data-theme-manager]");
  const trigger = menu.querySelector("summary");
  let closeTimer;
  let peek = false;
  function show() {
    clearTimeout(closeTimer);
    menu.classList.remove("is-leaving");
    if (!menu.open) {
      peek = true;
      menu.open = true;
    }
  }
  menu.addEventListener("pointerenter", event => {
    if (event.pointerType === "mouse") show();
  });
  menu.addEventListener("pointerleave", event => {
    if (event.pointerType !== "mouse") return;
    closeTimer = setTimeout(() => {
      if (!peek || menu.matches(":focus-within")) return;
      menu.classList.add("is-leaving");
      closeTimer = setTimeout(() => {
        if (peek && !menu.matches(":focus-within")) menu.open = false;
        menu.classList.remove("is-leaving");
      }, 110);
    }, 175);
  });
  trigger.addEventListener("focus", () => {
    if (trigger.matches(":focus-visible")) show();
  });
  trigger.addEventListener("click", event => {
    if (peek && menu.open) event.preventDefault();
    peek = false;
  });
  menu.addEventListener("focusout", event => {
    if (event.relatedTarget && !menu.contains(event.relatedTarget)) menu.open = false;
  });
  menu.addEventListener("toggle", () => {
    if (!menu.open) {
      clearTimeout(closeTimer);
      menu.classList.remove("is-leaving");
      peek = false;
    }
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && menu.open && menu.matches(":focus-within")) {
      trigger.focus({ preventScroll: true });
      menu.open = false;
    }
  });
})();
