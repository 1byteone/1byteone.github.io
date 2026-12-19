import { address, catalog, dispatch, protocol, validateArgs, validateOutput } from "./station.js";

export async function post(path, data, key, signal) {
  if (!/^[a-f0-9]{32}$/.test(key)) throw new Error("请填写本机助手显示的 32 位配对码。");
  const headers = { "Content-Type": "application/json", Authorization: "Bearer " + key };
  if (path === "mcp") {
    headers.Accept = "application/json, text/event-stream";
    if (data.method !== "initialize") headers["MCP-Protocol-Version"] = protocol;
  }
  const response = await fetch("http://" + address + "/" + path, {
    method: "POST", headers, signal, body: JSON.stringify(data),
    credentials: "omit", cache: "no-store", redirect: "error", referrerPolicy: "no-referrer",
  });
  if (!response.ok) throw new Error(({
    401: "配对码不正确或已过期。", 409: "助手正在生成，请稍后重试。",
    502: "请确认 Ollama 已启动，所选模型支持对话。", 504: "本机助手等待超时。",
  })[response.status] || "本机助手返回 HTTP " + response.status);
  return response;
}

export function mcpSession(exchange = dispatch) {
  let id = 0;
  let allowed = [];
  const log = [];
  async function send(method, params, signal) {
    const msg = { jsonrpc: "2.0", method, params };
    if (method !== "notifications/initialized") msg.id = ++id;
    log.push({ request: msg });
    if (log.length > 24) log.shift();
    const entry = log.at(-1);
    const answer = await exchange(msg, signal);
    entry.response = answer;
    if (!msg.id && answer === null) return;
    if (!msg.id || answer?.jsonrpc !== "2.0" || answer.id !== msg.id || answer.error || !answer.result) {
      throw new Error("MCP 响应错误，请核对协议记录。");
    }
    return answer.result;
  }
  async function discover(signal) {
    allowed = [];
    const hello = await send("initialize", {
      clientInfo: { name: "agent-lab", version: "3.0" }, capabilities: {}, protocolVersion: protocol,
    }, signal);
    if (hello.protocolVersion !== protocol || !hello.capabilities?.tools) throw new Error("版本或工具能力不匹配。");
    await send("notifications/initialized", {}, signal);
    const cursors = new Set();
    const found = [];
    let params = {};
    while (true) {
      const { tools, nextCursor } = await send("tools/list", params, signal);
      if (!Array.isArray(tools)) throw new Error("工具列表格式错误。");
      for (const tool of tools) {
        const known = catalog.find(item => item.name === tool?.name);
        if (known && tool.annotations?.readOnlyHint === true && tool.inputSchema?.type === "object"
          && !found.includes(known)) found.push(known);
      }
      if (nextCursor === undefined) break;
      if (typeof nextCursor !== "string" || cursors.has(nextCursor) || cursors.size >= 7) {
        throw new Error("工具分页游标异常，停止发现。");
      }
      cursors.add(nextCursor);
      params = { cursor: nextCursor };
    }
    if (!found.length) throw new Error("没有发现允许调用的只读工具。");
    allowed = found;
    return found;
  }
  async function call(name, args, signal) {
    if (!allowed.some(tool => tool.name === name)) throw new Error("请先发现只读工具。");
    validateArgs(name, args);
    const result = await send("tools/call", { name, arguments: args }, signal);
    return validateOutput(name, args, result);
  }
  return { log, discover, call };
}

// NDJSON framing is independent of network chunks, including split UTF-8 sequences.
export async function consume(stream, onText, signal) {
  const decoder = new TextDecoder("utf-8", { fatal: true });
  let pending = "";
  let size = 0;
  let text = "";
  let count = 0;
  const reader = stream.getReader();
  const cancel = () => reader.cancel().catch(() => {});
  signal.addEventListener("abort", cancel, { once: true });
  try {
    while (true) {
      signal.throwIfAborted();
      const { value, done } = await reader.read();
      signal.throwIfAborted();
      size += value?.length ?? 0;
      if (size > 2_000_000) throw new Error("响应过大，停止读取。");
      pending += decoder.decode(value, { stream: !done });
      const lines = pending.split("\n");
      pending = done ? "" : lines.pop();
      for (const line of lines) {
        if (!line.trim()) continue;
        let part;
        try { part = JSON.parse(line); } catch { throw new Error("流中出现不完整的 JSON。"); }
        if (part?.error) throw new Error("生成端报告错误。");
        const delta = part?.message?.content;
        if (typeof part?.done !== "boolean" || typeof delta !== "string") throw new Error("无法识别的输出格式。");
        if (delta) {
          text += delta;
          onText(text, ++count);
          signal.throwIfAborted();
        }
        if (part.done) {
          if (!text.trim()) throw new Error("本次没有可用的正文。");
          return { text, count, reason: part.done_reason ?? "unknown",
            input: part.prompt_eval_count, output: part.eval_count };
        }
      }
      if (done) throw new Error("连接提前结束，未收到完成信号。");
    }
  } finally {
    signal.removeEventListener("abort", cancel);
    void cancel();
    reader.releaseLock();
  }
}

export function titleCounts(text) {
  const lines = text.split("\n").map(s => s.trim().replace(/^(?:标题\s*)?\d+\s*[：:.、)]\s*/, "").trim()).filter(Boolean);
  return { lines: lines.length, distinct: new Set(lines).size };
}

export function playback(ending, interval = 240) {
  const blocks = ["南昌", " 2025 年", "的水稻记录，", "为什么", "排到了第三？", "\n只取两条，", "我漏掉了", "哪份田间记录？",
    "\n先筛年份，", "再做排序：", "一次漏召回复盘"];
  let timer;
  return new ReadableStream({
    start(controller) {
      let index = 0;
      timer = setInterval(() => {
        const done = index === (ending === "ok" ? blocks.length : 4);
        if (!done || ending !== "drop") {
          const row = { message: { content: done ? "" : blocks[index++] }, done };
          if (done) row.done_reason = ending === "limit" ? "length" : "stop";
          controller.enqueue(new TextEncoder().encode(JSON.stringify(row) + "\n"));
        }
        if (done) {
          clearInterval(timer);
          controller.close();
        }
      }, interval);
    },
    cancel() { clearInterval(timer); },
  });
}
