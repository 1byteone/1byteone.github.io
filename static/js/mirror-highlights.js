// The mirror hydrates asynchronously and switches languages in place.
(() => {
  const root = document.documentElement;
  const fallback = document.querySelector("[data-home-highlights]");
  const feeds = new Map();
  if (fallback) feeds.set(fallback.lang, fallback);
  const language = () => root.dataset.mirrorLanguage || (root.lang.startsWith("en") ? "en" : "zh");

  async function render() {
    const lang = language();
    if (!feeds.has(lang)) {
      try {
        const response = await fetch(lang === "en" ? "/catalog/mirror-en.html" : "/catalog/mirror-zh.html");
        if (!response.ok) return;
        const doc = new DOMParser().parseFromString(await response.text(), "text/html");
        const feed = doc.querySelector("[data-home-highlights]");
        if (!feed || feed.lang !== lang) return;
        feeds.set(lang, feed);
      } catch {
        return; // Leave the pre-rendered links usable if the network drops.
      }
    }
    if (lang !== language()) return;
    const heading = document.querySelector("#blog")?.closest(".ed3__section-heading");
    const feed = feeds.get(lang);
    const current = document.querySelector("[data-home-highlights]");
    if (current && current !== feed) current.remove();
    if (heading && heading.nextElementSibling !== feed) heading.after(feed);
    else if (!feed.isConnected) document.body.append(feed);
  }

  window.addEventListener("mirror-hydrated", render, { once: true });
  new MutationObserver(render).observe(root, { attributes: true, attributeFilter: ["data-mirror-language"] });
  render();
})();
