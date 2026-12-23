(() => {
  // v2 invalidates the pre-preview preference that could redirect the root
  // page to the incomplete Minimal shell from an earlier build.
  const preferenceKey = "ai-engineering-theme-default-v2";
  const favoritesKey = "ai-engineering-theme-favorites-v2";
  const recentKey = "ai-engineering-theme-recent-v2";
  const script = document.currentScript;

  if (script?.src) {
    const stylesheet = document.createElement("link");
    stylesheet.rel = "stylesheet";
    stylesheet.href = new URL("../css/theme-manager.css", script.src).href;
    const hasStylesheet = Array.from(document.querySelectorAll('link[rel="stylesheet"]')).some((link) => {
      try { return new URL(link.href, document.baseURI).href === stylesheet.href; } catch { return false; }
    });
    if (!hasStylesheet) document.head.append(stylesheet);
  }

  const managers = Array.from(document.querySelectorAll("[data-theme-manager]"));
  if (!managers.length) return;

  // Home and theme-center also expose the directory in the original HTML.
  const directory = /* hugo:index */ null;
  for (const manager of managers) {
    const source = manager.querySelector(".theme-manager-option-source");
    if (!directory || !source || source.querySelector("[data-theme-option]")) continue;
    for (const entry of directory) {
      const option = document.createElement("span");
      option.dataset.themeOption = "";
      Object.assign(option.dataset, entry);
      source.append(option);
    }
  }

  // The manager can live at the top of the document (Minimal family) or
  // inside a right-aligned header (the other themes). Keep the fixed panel
  // inside the viewport in both cases instead of anchoring it to a narrow
  // parent and allowing it to be clipped.
  const positionPanel = (manager) => {
    if (!manager.open) return;
    const panel = manager.querySelector(".theme-manager-panel");
    if (!panel) return;
    const anchor = manager.getBoundingClientRect();
    const padding = 12;
    // A blurred or transformed header establishes its own fixed positioning
    // origin. Convert the viewport target back into that coordinate system.
    const { width, height, x, y } = panel.getBoundingClientRect();
    const style = getComputedStyle(panel);
    const originX = x - parseFloat(style.left);
    const originY = y - parseFloat(style.top);
    const left = Math.max(padding, Math.min(anchor.right - width, window.innerWidth - width - padding));
    // A fragment jump can scroll the trigger offscreen while the menu is open.
    // Clamp the visible box, independent of the length of the scrollable list.
    const maxTop = window.innerHeight - height - padding;
    const preferredTop = anchor.bottom + 8 <= maxTop ? anchor.bottom + 8 : anchor.top - height - 8;
    const top = Math.max(padding, Math.min(preferredTop, maxTop));
    panel.style.setProperty("--tm-panel-left", `${Math.round(left - originX)}px`);
    panel.style.setProperty("--tm-panel-top", `${Math.round(top - originY)}px`);
  };

  const positionOpenPanels = () => managers.forEach(positionPanel);
  const schedulePosition = (manager) => window.requestAnimationFrame(() => positionPanel(manager));

  managers.forEach((manager) => {
    const panel = manager.querySelector(".theme-manager-panel");
    if (panel) new ResizeObserver(() => schedulePosition(manager)).observe(panel);
    manager.addEventListener("toggle", () => {
      if (manager.open) schedulePosition(manager);
    });
  });
  window.addEventListener("resize", positionOpenPanels, { passive: true });
  window.addEventListener("scroll", positionOpenPanels, { passive: true });

  const readPreference = () => {
    try { return window.localStorage.getItem(preferenceKey) || ""; } catch { return ""; }
  };

  const readList = (key) => {
    try {
      const value = JSON.parse(window.localStorage.getItem(key) || "[]");
      return Array.isArray(value) ? value.filter((item, index) => typeof item === "string" && value.indexOf(item) === index) : [];
    } catch { return []; }
  };

  const writeValue = (key, value) => {
    try { window.localStorage.setItem(key, value); return true; } catch { return false; }
  };

  const writeList = (key, list) => writeValue(key, JSON.stringify(list));

  // Language links must keep the visual theme selected on the source page.
  // Without this, a persisted default (for example Cyberpunk) can redirect
  // the translated home route before the user gets to read it.
  document.addEventListener("click", (event) => {
    const languageLink = event.target?.closest?.("[data-theme-language-switch]");
    if (languageLink?.dataset.themeId) writeValue(preferenceKey, languageLink.dataset.themeId);
  }, true);

  const themeOptions = (manager) => Array.from(manager.querySelectorAll("[data-theme-option]"));
  const getTheme = (manager, id) => themeOptions(manager).find((option) => option.dataset.themeId === id);

  // On the theme center the inline reader has already validated the path.
  const reading = managers[0].dataset.themeContent;

  const recordRecent = (id) => {
    if (!id) return;
    const recent = [id, ...readList(recentKey).filter((item) => item !== id)].slice(0, 5);
    writeList(recentKey, recent);
  };

  const updateFavoriteButtons = () => {
    const favorites = new Set(readList(favoritesKey));
    const isChinese = document.documentElement.lang.startsWith("zh");
    document.querySelectorAll("[data-theme-favorite]").forEach((button) => {
      const saved = favorites.has(button.dataset.themeId);
      button.setAttribute("aria-pressed", String(saved));
      button.textContent = saved ? "★" : "☆";
      const label = button.dataset.themeLabel || button.getAttribute("aria-label") || "theme";
      button.setAttribute("aria-label", isChinese ? (saved ? `取消收藏${label}` : `收藏${label}`) : (saved ? `Remove ${label} from favorites` : `Add ${label} to favorites`));
    });
  };

  const getButtonLabel = (id) => Array.from(document.querySelectorAll("[data-theme-set-default]"))
    .find((button) => button.dataset.themeId === id)?.dataset.themeLabel;

  const updateDefaultButtons = (id) => {
    document.querySelectorAll("[data-theme-set-default]").forEach((button) => {
      const selected = button.dataset.themeId === id;
      button.setAttribute("aria-pressed", String(selected));
      button.textContent = selected ? button.dataset.labelDefault : button.dataset.labelSet;
    });

    managers.forEach((manager) => {
      const option = getTheme(manager, id);
      const label = option?.dataset.themeLabel || getButtonLabel(id);
      const status = manager.querySelector("[data-theme-default-status]");
      if (status && label) {
        status.textContent = manager.dataset.themeUiLang === "zh"
          ? `浏览器默认：${label}`
          : `Browser default: ${label}`;
      }
    });

    document.querySelectorAll("[data-theme-catalog] [data-theme-default-status]").forEach((status) => {
      const manager = managers[0];
      const option = manager && getTheme(manager, id);
      const button = Array.from(document.querySelectorAll("[data-theme-set-default]")).find((item) => item.dataset.themeId === id);
      const label = option?.dataset.themeLabel || button?.dataset.themeLabel;
      if (label) status.textContent = document.documentElement.lang.startsWith("zh") ? `当前浏览器默认主题：${label}` : `Browser default: ${label}`;
    });
  };

  const renderList = (manager, listName, ids, emptyText) => {
    const target = manager.querySelector(`[data-theme-${listName}-list]`);
    if (!target) return;
    const query = (manager.querySelector("[data-theme-quick-search]")?.value || "").trim().toLocaleLowerCase();
    const options = themeOptions(manager);
    const matching = ids.map((id) => options.find((option) => option.dataset.themeId === id)).filter(Boolean).filter((option) => {
      const text = `${option.dataset.themeId} ${option.dataset.themeLabel} ${option.dataset.themeDescription}`.toLocaleLowerCase();
      return !query || text.includes(query);
    });

    target.replaceChildren();
    if (listName === "more") manager.querySelector("[data-theme-more]").hidden = !matching.length;
    if (!matching.length) {
      const empty = document.createElement("p");
      empty.className = "theme-manager-empty";
      empty.textContent = query ? (manager.dataset.themeUiLang === "zh" ? "没有匹配的主题。" : "No matching themes.") : emptyText;
      target.append(empty);
      return;
    }

    matching.forEach((option) => {
      const item = document.createElement("div");
      item.className = "theme-manager-quick-item";
      const link = document.createElement("a");
      link.className = "theme-manager-quick-link";
      link.href = reading ? option.dataset.themePath + reading : option.dataset.themePath;
      link.dataset.themeVisit = "";
      link.dataset.themeId = option.dataset.themeId;
      const title = document.createElement("strong");
      title.textContent = option.dataset.themeLabel;
      const description = document.createElement("small");
      description.textContent = option.dataset.themeDescription;
      link.append(title, description);

      const star = document.createElement("button");
      star.className = "theme-manager-star";
      star.type = "button";
      star.dataset.themeFavorite = "";
      star.dataset.themeId = option.dataset.themeId;
      star.dataset.themeLabel = option.dataset.themeLabel;
      star.setAttribute("aria-label", manager.dataset.themeUiLang === "zh" ? `收藏${option.dataset.themeLabel}` : `Favorite ${option.dataset.themeLabel}`);
      star.setAttribute("aria-pressed", String(readList(favoritesKey).includes(option.dataset.themeId)));
      star.textContent = star.getAttribute("aria-pressed") === "true" ? "★" : "☆";
      item.append(link, star);
      target.append(item);
    });
  };

  const renderManagers = () => {
    const recent = readList(recentKey);
    const favorites = readList(favoritesKey);
    const favoriteIDs = new Set(favorites);
    // A theme should appear once in the panel even when it is both visited
    // recently and saved. Favorites take precedence over the recent list.
    const recentOnly = recent.filter((id) => !favoriteIDs.has(id));
    managers.forEach((manager) => {
      const isChinese = manager.dataset.themeUiLang === "zh";
      const more = manager.querySelector("[data-theme-more]");
      if (more) {
        const searching = Boolean(manager.querySelector("[data-theme-quick-search]")?.value.trim());
        const used = new Set([...recentOnly, ...favorites]);
        const remaining = themeOptions(manager).map(option => option.dataset.themeId).filter(id => !used.has(id));
        more.hidden = !(reading || searching) || !remaining.length;
        if (!more.hidden) renderList(manager, "more", remaining, "");
      }
      renderList(manager, "recent", recentOnly, isChinese ? "浏览主题后会显示在这里。" : "Themes you visit will appear here.");
      renderList(manager, "favorites", favorites, isChinese ? "收藏的主题会显示在这里。" : "Your saved themes will appear here.");
    });
    updateFavoriteButtons();
    document.dispatchEvent(new Event("reading:change"));
  };

  managers.forEach((manager) => {
    manager.querySelector("[data-theme-quick-search]")?.addEventListener("input", renderManagers);
  });

  document.addEventListener("click", (event) => {
    const visit = event.target?.closest?.("[data-theme-visit]");
    if (visit) recordRecent(visit.dataset.themeId);

    const favorite = event.target?.closest?.("[data-theme-favorite]");
    if (favorite) {
      const favorites = readList(favoritesKey);
      const id = favorite.dataset.themeId;
      const next = favorites.includes(id) ? favorites.filter((item) => item !== id) : [id, ...favorites];
      const manager = favorite.closest("[data-theme-manager]");
      const restoreFocus = manager && document.activeElement === favorite;
      writeList(favoritesKey, next);
      renderManagers();
      if (restoreFocus) {
        const replacement = Array.from(manager.querySelectorAll("[data-theme-favorite]"))
          .find((button) => button.dataset.themeId === id);
        (replacement || manager.querySelector("[data-theme-quick-search]"))?.focus();
      }
    }

    const button = event.target?.closest?.("[data-theme-set-default]");
    if (button) {
      const id = button.dataset.themeId;
      const persisted = writeValue(preferenceKey, id);
      updateDefaultButtons(id);
      if (!persisted) {
        const status = button.closest("[data-theme-manager]")?.querySelector("[data-theme-default-status]");
        if (status) status.textContent = managerLabel(button, status);
      }
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") managers.forEach((manager) => { manager.open = false; });
  });

  document.addEventListener("click", (event) => {
    managers.forEach((manager) => {
      // A favorite click replaces its own button before reaching this listener.
      if (!event.composedPath().includes(manager)) manager.open = false;
    });
  });

  const managerLabel = (button, status) => status.closest("[data-theme-manager]")?.dataset.themeUiLang === "zh"
    ? `浏览器无法保存设置；${button.dataset.themeLabel}仅为当前页面的默认主题。`
    : `Browser storage is unavailable; ${button.dataset.themeLabel} is only the page default.`;

  const preferredId = readPreference();
  const rootHome = managers.find((manager) => manager.hasAttribute("data-theme-root-home"));

  if (rootHome && preferredId && preferredId !== rootHome.dataset.themeCurrent) {
    const selected = getTheme(rootHome, preferredId);
    if (selected) {
      const target = selected.dataset.themePath;
      if (window.location.pathname.replace(/\/$/, "") !== target.replace(/\/$/, "")) {
        // Theme previews are home pages. Clear the previous page's scroll
        // position so a redirect cannot land in the empty middle of a hero.
        try { window.history.scrollRestoration = "manual"; } catch {}
        window.scrollTo(0, 0);
        window.location.replace(target);
        return;
      }
    }
  }

  updateDefaultButtons(preferredId || "lzw-archive");
  managers.forEach((manager) => recordRecent(manager.dataset.themeCurrent));
  renderManagers();
})();
