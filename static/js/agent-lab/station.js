// Shared, read-only teaching tools. Download as station.mjs and run with Node 22+.
// Browser imports execute no server code. No packages, arbitrary proxies or file access.
export const protocol = "2025-11-25";
export const address = "127.0.0.1:18417";
const site = "https://1byteone.github.io";
const schema = properties => ({
  type: "object", required: Object.keys(properties), additionalProperties: false, properties,
});
const positive = { type: "integer", minimum: 1, maximum: Number.MAX_SAFE_INTEGER };
const article = { article_id: positive, version: positive };
const forecast = { region: { type: "string", enum: ["A", "B"] }, day: { type: "string", const: "2026-12-19" } };

export const catalog = [
  {
    name: "read_outline", description: "灵犀写作 · 读取指定版本的大纲样本",
    inputSchema: schema(article),
    outputSchema: schema({ ...article, sections: { type: "array", minItems: 1, items: { type: "string", minLength: 1 } } }),
    annotations: { readOnlyHint: true },
  },
  {
    name: "check_weather", description: "CropWise · 查询指定地区的天气样本",
    inputSchema: schema(forecast),
    outputSchema: schema({ ...forecast, rain: { type: "number", minimum: 0, maximum: 1 } }),
    annotations: { readOnlyHint: true },
  },
];

function exact(value, keys) {
  return value && typeof value === "object" && !Array.isArray(value)
    && Object.keys(value).length === keys.length && keys.every(key => Object.hasOwn(value, key));
}

export function validateArgs(name, args) {
  if (name === "read_outline") {
    if (!exact(args, Object.keys(article)) || !Object.values(args).every(n => Number.isSafeInteger(n) && n > 0)) {
      throw new Error("只接受 article_id 和 version 两个正整数。");
    }
  } else if (name === "check_weather") {
    if (!exact(args, Object.keys(forecast)) || !forecast.region.enum.includes(args.region) || args.day !== forecast.day.const) {
      throw new Error("仅可查 A、B 区 2026-12-19 的样本。");
    }
  } else throw new Error("未授权的工具。");
}

export function validateOutput(name, args, result) {
  validateArgs(name, args);
  const value = result?.structuredContent;
  if (result?.isError) throw new Error("工具拒绝了请求。请检查稿件编号和版本。");
  const outline = name === "read_outline";
  if (!exact(value, [...Object.keys(args), outline ? "sections" : "rain"])
    || Object.entries(args).some(([key, v]) => value[key] !== v)
    || (outline ? !(Array.isArray(value.sections) && value.sections.length
      && value.sections.every(s => typeof s === "string" && s.trim()))
      : !(Number.isFinite(value.rain) && value.rain >= 0 && value.rain <= 1))) {
    throw new Error("回包字段、来源或范围不符，结果已拦截。");
  }
  return value;
}

// Stateless Streamable HTTP subset. One JSON response per request, no subscriptions.
export function dispatch(message) {
  const { id, method, params = {} } = message ?? {};
  const reply = payload => ({ jsonrpc: "2.0", id: id ?? null, ...payload });
  const fail = (code, message) => reply({ error: { code, message } });
  if (message?.jsonrpc !== "2.0" || typeof method !== "string") return fail(-32600, "Invalid request");
  if (id === undefined) return null;
  if (!Number.isSafeInteger(id) && typeof id !== "string") return fail(-32600, "Invalid ID");
  if (method === "initialize") return reply({ result: {
    protocolVersion: protocol, capabilities: { tools: {} }, serverInfo: { name: "field-lab", version: "3.0" },
  } });
  if (method === "ping") return reply({ result: {} });
  if (!params || typeof params !== "object" || Array.isArray(params)) return fail(-32602, "Invalid params");
  if (method === "tools/list") {
    if (params.cursor === undefined) return reply({ result: { tools: [catalog[0]], nextCursor: "" } });
    if (params.cursor === "") return reply({ result: { tools: [catalog[1]] } });
    return fail(-32602, "Invalid cursor");
  }
  if (method !== "tools/call") return fail(-32601, "Method not found");
  const { name, arguments: args } = params;
  try { validateArgs(name, args); } catch (e) { return fail(-32602, e.message); }
  if (name === "read_outline" && (args.article_id !== 12 || args.version !== 4)) {
    return reply({ result: { isError: true, content: [{ type: "text", text: "找不到对应版次。" }] } });
  }
  const data = name === "read_outline" ? { ...args, sections: ["漏掉的南昌记录", "过滤和截断的先后", "复测题单"] }
    : { ...args, rain: args.region === "A" ? 0 : 0.35 };
  return reply({ result: { structuredContent: data, content: [{ type: "text", text: JSON.stringify(data) }] } });
}

export function localNames(models) {
  return models.filter(m => m && typeof m.name === "string" && /^[\w./:-]{1,180}$/.test(m.name)
    && !m.remote_host && !m.remote_model && !/cloud/i.test(m.name) && m.size > 0).map(m => m.name);
}

export async function serve({ origin = site, port = 18417, ollama = fetch } = {}) {
  const { createServer } = await import("node:http");
  const { randomBytes } = await import("node:crypto");
  const { Readable } = await import("node:stream");
  const { pipeline } = await import("node:stream/promises");
  if (origin !== site && !/^http:\/\/127\.0\.0\.1:\d{1,5}$/.test(origin)) throw new Error("Invalid origin");
  const pairing = randomBytes(16).toString("hex");
  let running = false;
  const server = createServer(async (req, res) => {
    const send = (status, data) => {
      res.writeHead(status, { "Content-Type": "application/json" });
      res.end(JSON.stringify(data));
    };
    const headers = req.headers;
    if (headers.host !== "127.0.0.1:" + server.address().port ||
        (headers.origin !== undefined && headers.origin !== origin)) return send(403);
    res.setHeader("Access-Control-Allow-Origin", origin);
    res.setHeader("Access-Control-Allow-Headers", "Authorization, Content-Type, MCP-Protocol-Version");
    res.setHeader("Access-Control-Allow-Methods", "POST, OPTIONS");
    res.setHeader("Access-Control-Allow-Private-Network", "true");
    res.setHeader("Cache-Control", "no-store");
    if (req.method === "OPTIONS") return send(204);
    if (headers.authorization !== "Bearer " + pairing) return send(401);
    if (req.method !== "POST") return send(405);
    if (headers["content-type"]?.split(";")[0] !== "application/json") return send(415);
    const abort = new AbortController();
    res.on("close", () => abort.abort());
    const signal = AbortSignal.any([abort.signal, AbortSignal.timeout(90000)]);
    const api = (path, options = {}) => ollama("http://127.0.0.1:11434/api/" + path,
      { signal, redirect: "error", ...options });
    try {
      let body = "";
      req.setEncoding("utf8");
      for await (const chunk of req) {
        body += chunk;
        if (body.length > 8192) return send(413);
      }
      let data;
      try { data = JSON.parse(body); } catch { return send(400); }
      if (req.url === "/mcp") {
        const version = headers["mcp-protocol-version"];
        if (version && version !== protocol) return send(400);
        const response = dispatch(data);
        return response ? send(200, response) : send(202);
      }
      if (!["/models", "/chat"].includes(req.url)) return send(404);
      const tags = await api("tags");
      if (!tags.ok) return send(502);
      const names = localNames((await tags.json()).models);
      if (req.url === "/models") return send(200, { names });
      if (!exact(data, ["model", "prompt"]) || !names.includes(data.model) ||
          typeof data.prompt !== "string" || !data.prompt.trim() || data.prompt.length > 1600) return send(400);
      if (running) return send(409);
      running = true;
      try {
        const reply = await api("chat", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ model: data.model, messages: [{ role: "user", content: data.prompt }],
            stream: true, options: { temperature: 0, num_predict: 384 } }),
        });
        if (!reply.ok || !reply.body) return send(502);
        res.writeHead(200, { "Content-Type": "application/x-ndjson" });
        await pipeline(Readable.fromWeb(reply.body), res, { signal });
      } finally { running = false; }
    } catch {
      if (!res.headersSent && !res.destroyed) send(signal.aborted ? 504 : 502);
      else res.destroy();
    }
  });
  server.requestTimeout = 15000;
  await new Promise((resolve, reject) => server.once("error", reject).listen(port, "127.0.0.1", resolve));
  return { server, pairing };
}

if (typeof process !== "undefined" && process.versions?.node && process.argv[1]) {
  const { pathToFileURL } = await import("node:url");
  if (import.meta.url === pathToFileURL(process.argv[1]).href) {
    const { pairing } = await serve({ origin: process.argv[2] });
    console.log("Agent Lab · http://" + address + "/mcp\n配对码（只在本机使用） " + pairing + "\nCtrl+C 关闭");
  }
}
