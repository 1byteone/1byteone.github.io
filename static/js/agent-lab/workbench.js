import { defaults, evaluate, horizon, invoice, nextEvent, preview, traceAt } from "./analysis.js";
import { node, rows, table } from "./render.js";

function link(hash, text) {
  const anchor = node("a", text);
  anchor.href = "#" + hash;
  return anchor;
}

function warn(out, error) {
  out.replaceChildren(node("h3", "请检查输入"), node("p", error.message));
}

function timeline(request, cursor) {
  const line = node("div");
  line.className = "trace-line";
  const { stages } = request;
  const last = stages.at(-1);
  const status = last.label === "已提交" ? "等待消息" : last.label;
  line.append(node("strong", request.id), node("span", status));
  const track = node("div");
  track.className = "trace-track";
  track.setAttribute("aria-hidden", "true");
  for (const [i, event] of stages.entries()) {
    const stop = stages[i + 1]?.time ?? (request.ended ? event.time : cursor);
    const bar = node("span");
    bar.style.left = event.time / horizon * 100 + "%";
    bar.style.width = (stop - event.time) / horizon * 100 + "%";
    bar.dataset.stage = String(i);
    track.append(bar);
  }
  line.append(track);
  line.append(node("small", request.ended ? last.time + " ms" : cursor === horizon ? "无终态" : "进行中"));
  return line;
}

export function trace(form, out, submit) {
  const { cursor, task } = form.elements;
  cursor.max = horizon;
  function draw() {
    const ms = cursor.valueAsNumber;
    form.querySelector("output").textContent = ms + " ms";
    const data = traceAt(ms);
    const selected = data.find(row => row.id === task.value);
    const chart = node("div");
    chart.className = "trace-chart";
    chart.style.setProperty("--cursor", ms / horizon * 100 + "%");
    for (const request of data) {
      const line = timeline(request, ms);
      if (request === selected) line.classList.add("selected");
      chart.append(line);
    }
    const log = selected.stages.map(({ time, label }, i, stages) =>
      time + " ms · " + label + (i ? "（+" + (time - stages[i - 1].time) + " ms）" : ""));
    if (!selected.ended) log.push(ms === horizon ? "观察结束，未收到终态" : "等待后续事件");
    submit.textContent = ms === horizon ? "回到起点" : "下一事件";
    out.replaceChildren(node("h3", "已有标题 " + data.filter(r => r.ready).length + " / 4"),
      node("p", "0 — 2,500 ms　竖线为观察时刻，色段依次表示等待、收到消息、已有标题。"),
      chart, node("h4", "请求 " + task.value + " · 浏览器事件"), rows("ol", log));
    if (task.value === "B") {
      const backend = node("details");
      backend.append(node("summary", "查看 B 的服务端记录 · T7 / 第 2 次尝试"),
        table(["节点", "服务端时刻", "阶段耗时"], [
          ["入队", "0 ms", "—"], ["线程开始", "90 ms", "90 ms"], ["解码完成", "430 ms", "340 ms"],
        ]), node("p", "这是独立的完整服务端样本。两侧计时起点不同，不能把 650 − 430 当作网络耗时。"));
      out.append(backend);
    }
  }
  form.addEventListener("input", draw);
  return {
    reset: draw,
    run() { cursor.value = nextEvent(cursor.valueAsNumber); draw(); },
    all() { cursor.value = horizon; draw(); },
  };
}

function templates() {
  const { baseline, candidate } = document.querySelector("#prompt form").elements;
  return { baseline: baseline.value, candidate: candidate.value };
}

export function promptLab(form, out) {
  const { question, baseline, candidate } = form.elements;
  function draw() {
    const outputs = [];
    for (const [version, field] of [["A", baseline], ["B", candidate]]) {
      const card = node("div");
      card.className = "prompt-preview";
      try {
        const result = preview(field.value, question.value);
        card.append(node("h3", version + " → " + result.action),
          node("p", result.reason), node("pre", result.prompt));
      } catch (error) {
        card.append(node("h3", version + " · 规则未生效"), node("p", error.message));
      }
      outputs.push(card);
    }
    out.replaceChildren(...outputs, node("p", "用关键词规则在本地演练。进入模型实测后可带入 B 版。"),
      link("eval", "用这两版跑自动评测 →"), node("br"), link("inference", "去模型实测 →"));
  }
  form.addEventListener("input", draw);
  return {
    run: draw,
    activate: draw,
    reset() {
      baseline.value = defaults.baseline;
      candidate.value = defaults.candidate;
      draw();
    },
    all() {
      const guard = "诊断：下雨后";
      if (candidate.value.split("\n")[0].trim() !== guard) {
        candidate.value = guard + "\n" + candidate.value;
      }
      draw();
    },
  };
}

const points = n => n.toLocaleString("zh-CN", { minimumFractionDigits: 2, maximumFractionDigits: 5 });

export function cost(form, out) {
  function draw() {
    // A blank numeric input has valueAsNumber NaN. Never silently bill it as zero.
    const data = Object.fromEntries([...form.querySelectorAll("input")].map(input =>
      [input.name, input.valueAsNumber]));
    try {
      const result = invoice(data);
      const { prefix, inputTokens, rounds } = data;
      const delta = result.savings < 0 ? "多花 " : "节省 ";
      const attempts = [["不缓存", inputTokens, 0, 0, points(result.uncached)],
        ["首轮", result.fresh, prefix, 0, points(result.write)]];
      if (rounds > 1) attempts.push(["后续每轮", result.fresh, 0, prefix, points(result.read)]);
      out.replaceChildren(node("h3", rounds + " 轮共 " + points(result.total) + " 点"),
        node("p", "全部不缓存 " + points(result.baseline) + " 点 · " + delta + points(Math.abs(result.savings)) + " 点"),
        table(["场景", "普通输入", "写入", "读取", "点数"], attempts),
        node("h4", "每份验收成本"),
        node("p", result.perAccepted === null ? "未验收，保留总花费，不计算单价。" :
          points(result.total) + " ÷ " + data.accepted + " = " + points(result.perAccepted) + " 点 / 份"),
        node("h4", "首轮明细 · 每千 Token"),
        rows("ul", [
          "普通输入 " + result.fresh + " × " + data.fresh,
          "写入缓存 " + prefix + " × " + data.write,
          "模型输出 " + data.outputTokens + " × " + data.output,
        ]),
        node("p", "三项之和除以 1,000。后续轮次以读取单价 " + data.read + " 替代写入单价，缓存部分只计一次。"));
    } catch (error) {
      warn(out, error);
    }
  }
  form.addEventListener("input", draw);
  return { run: draw, reset: draw };
}

export function evaluation(form, out, submit, download) {
  const { threshold, protect, extra, expected } = form.elements;
  function draw() {
    let report;
    try {
      report = evaluate(templates(), {
        threshold: threshold.valueAsNumber, protect: protect.checked,
        extra: extra.value, expected: expected.value,
      });
    } catch (error) {
      download.disabled = true;
      warn(out, error);
      out.append(link("prompt", "检查两版 Prompt →"));
      return;
    }
    download.disabled = false;
    const { correctA, correctB, gains, losses, blockers, passed, results } = report;
    const total = results.length;
    const grid = table(["题号", "期望", "A", "B", "变化"], results.map(r =>
      [r.id, r.target, r.before, r.after, r.change]));
    for (const [i, row] of results.entries()) {
      const tr = grid.tBodies[0].rows[i];
      const jump = link("prompt", row.id);
      jump.title = row.question;
      jump.setAttribute("aria-label", row.id + " " + row.question + "，在 Prompt 对照中打开");
      jump.addEventListener("click", () => {
        document.querySelector("#prompt [name=question]").value = row.question;
      });
      tr.cells[0].replaceChildren(jump);
      if (row.after !== row.target) tr.classList.add("miss");
    }
    out.replaceChildren(node("h3", (passed ? "通过" : "拦截") + " · B 答对 " + correctB + " / " + total),
      node("p", "A 答对 " + correctA + " / " + total + "　改对 " + gains + " 题 · 退步 " + losses + " 题"),
      node("p", passed ? "满足本次设定的放行条件。" : blockers.join("，")), grid);
    const missed = results.filter(row => row.after !== row.target);
    if (missed.length) out.append(node("h4", "候选错题"),
      rows("ul", missed.map(row => row.id + " · " + row.question)));
    out.append(link("prompt", "调整 Prompt →"));
    return report;
  }
  form.addEventListener("input", draw);
  return {
    run: draw, activate: draw, reset: draw,
    all() {
      const report = draw();
      if (!report) return;
      const file = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
      const anchor = node("a");
      anchor.download = "cropwise-routing.json";
      anchor.href = URL.createObjectURL(file);
      anchor.click();
      setTimeout(() => URL.revokeObjectURL(anchor.href), 1000);
    },
  };
}
