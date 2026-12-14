(() => {
  const root = document.documentElement;
  const color = document.querySelector(".mt-color");
  const system = matchMedia("(prefers-color-scheme: dark)");
  const key = "ai-minimal-tech-scheme";
  const night = document.querySelector(".mt-cover source");
  const syncColor = () => {
    const dark = root.dataset.scheme ? root.dataset.scheme === "dark" : system.matches;
    color.setAttribute("aria-pressed", String(dark));
    if (night && root.dataset.scheme) night.media = dark ? "all" : "not all";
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

  const search = document.querySelector(".mt-search");
  if (search) {
    const input = search.querySelector("input");
    const count = document.querySelector(".mt-count");
    const empty = document.querySelector(".mt-empty");
    const entries = Array.from(document.querySelectorAll(".mt-row"), row => ({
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
  document.querySelectorAll('.mt-prose li > input[type="checkbox"][disabled]').forEach(box => {
    box.setAttribute("aria-label", box.parentElement.textContent.trim());
  });
  document.querySelectorAll(".mt-prose pre:not([tabindex])").forEach(block => {
    block.tabIndex = 0;
  });

  // Keep native details toggling on touch. A short grace period bridges
  // the gap between the summary and the floating quick-switch panel.
  const menu = document.querySelector(".mt-header [data-theme-manager]");
  const trigger = menu.querySelector("summary");
  let closeTimer;
  let peek = false;
  function show() {
    clearTimeout(closeTimer);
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
      if (peek && !menu.matches(":focus-within")) menu.open = false;
    }, 220);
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
    if (!menu.open) peek = false;
  });
  document.addEventListener("keydown", event => {
    if (event.key === "Escape" && menu.open && menu.matches(":focus-within")) {
      trigger.focus({ preventScroll: true });
      menu.open = false;
    }
  });
})();
