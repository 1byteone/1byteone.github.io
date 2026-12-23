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
    language.hash = trace?.id || (active === target || target?.id === "service" ? target.id : "");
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
  document.querySelectorAll('a[href="#cases"], a[href="#top"], a[href="#service"]').forEach(link => {
    link.addEventListener("click", event => {
      if (event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      const destination = document.querySelector(link.hash);
      destination.scrollIntoView();
      const focus = destination.id === "service" ? destination : destination.querySelector("[aria-current], a");
      focus.focus({preventScroll: true});
    });
  });
  window.addEventListener("hashchange", render);
  window.addEventListener("popstate", render);
  render();

  const zh = document.documentElement.lang.startsWith("zh");
  const copy = document.querySelector("[data-copy-command]");
  if (copy && navigator.clipboard?.writeText) {
    copy.hidden = false;
    copy.addEventListener("click", async () => {
      const code = copy.previousElementSibling;
      const status = copy.nextElementSibling;
      try {
        await navigator.clipboard.writeText(code.textContent);
        status.textContent = zh ? "已复制" : "Copied";
      } catch {
        const selection = window.getSelection();
        selection.selectAllChildren(code);
        status.textContent = zh ? "请手动复制选中内容" : "Copy the selected text manually";
      }
    });
  }
  const calculations = {
    rank(value) {
      const k = Number(value);
      const a = 0.5 / (k + 1) + 0.5 / (k + 10);
      const b = 0.5 / (k + 3) + 0.5 / (k + 4);
      const first = a > b ? "A" : "B";
      return [zh ? `${first} 排在前面` : `${first} ranks first`,
        `A  ${a.toFixed(6)}\nB  ${b.toFixed(6)}`];
    },
    stream(order) {
      const retained = zh ? "B 可接收" : "B reachable";
      const missing = zh ? "B 映射丢失" : "B missing";
      const byKey = order === "late" ? missing : retained;
      return [zh ? "按实例清理 · " + retained : "By instance · " + retained,
        (zh ? "仅按键清理 · " : "By key only · ") + byKey];
    },
    stock(value) {
      if (!/^[ab]{1,8}$/i.test(value)) {
        return [zh ? "请输入 1 至 8 个 A 或 B" : "Enter 1–8 letters A or B", ""];
      }
      let stock = 10;
      const seen = new Set();
      const steps = [...value.toUpperCase()].map(key => {
        if (seen.has(key)) return key + (zh ? " 跳过" : " skipped");
        seen.add(key);
        const before = key === "A" ? 10 : 9;
        if (before !== stock) return key + (zh ? " 冲突 (2)" : " conflict (2)");
        stock--;
        return key + (zh ? " 成功 (1)" : " applied (1)");
      });
      return [zh ? `库存 ${stock} · ${seen.size} 笔流水` : `${stock} left · ${seen.size} logged`, steps.join(" → ")];
    },
    device(order) {
      const battery = zh ? "电量" : "Battery";
      const signal = zh ? "信号" : "Signal";
      const d7 = {1: [battery, 71, "10:00"], 2: [signal, 9, "10:01"], 3: [battery, 70, "10:02"]};
      const latest = new Map();
      for (const id of order) {
        const [key,, time] = d7[id];
        if (!latest.has(key) || latest.get(key)[2] < time) latest.set(key, d7[id]);
      }
      return [(zh ? "整批 · " : "Batch · ") + d7[order[2]].join(" "),
        (zh ? "按属性保留最新值" : "Newest per property") + "\n" +
        [battery, signal].map(key => latest.get(key).join(" ")).join("\n")];
    }
  };

  for (const bench of document.querySelectorAll(".pf-bench")) {
    const form = bench.querySelector("form");
    const control = form.elements.namedItem("value");
    function update() {
      const [headline, detail] = calculations[bench.dataset.run](control.value);
      if (control.type === "range") form.querySelector("b").textContent = control.value;
      control.setAttribute("aria-invalid", String(!control.validity.valid));
      bench.querySelector("output strong").textContent = headline;
      bench.querySelector("output span").textContent = detail;
    }
    form.addEventListener("input", update);
    form.addEventListener("submit", event => event.preventDefault());
    form.addEventListener("reset", () => requestAnimationFrame(update));
    update();
    bench.hidden = false;
  }
})();
