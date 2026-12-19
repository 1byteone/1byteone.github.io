import assert from "node:assert/strict";
import test from "node:test";
import { consume, mcpSession, playback, titleCounts } from "../../static/js/agent-lab/runtime.js";
import { dispatch, localNames, serve, validateOutput } from "../../static/js/agent-lab/station.js";
import { createFlow } from "../../static/js/agent-lab/flow.js";
import { retrieve } from "../../static/js/agent-lab/core.js";

const bytes = new TextEncoder();
function input(lines, split = false) {
  const data = bytes.encode(lines.join("\r\n"));
  return new ReadableStream({
    start(c) {
      if (split) for (const n of data) c.enqueue(Uint8Array.of(n));
      else c.enqueue(data);
      c.close();
    },
  });
}
const row = (content, end = {}) => JSON.stringify({ message: { content }, done: false, ...end });
const final = row("稿", { done: true, done_reason: "stop", eval_count: 3 });
const signal = () => new AbortController().signal;
for (const split of [true, false]) {
  test("stream decodes UTF-8, blank lines and unterminated last frame, split=" + split, async () => {
    const seen = [];
    const result = await consume(input([row(""), row("初"), "", final], split), v => seen.push(v), signal());
    assert.deepEqual(seen, ["初", "初稿"]);
    assert.equal(result.output, 3);
    assert.equal(result.reason, "stop");
  });
}

test("incomplete, malformed and upstream errors cannot finish a run", async () => {
  for (const line of [row("半"), "{", "null", '{"error":"bad"}', row("", { done: true })]) {
    await assert.rejects(consume(input([line]), () => {}, signal()));
  }
  await assert.rejects(consume(playback("drop", 1), () => {}, signal()), /提前结束/);
  assert.equal((await consume(playback("limit", 1), () => {}, signal())).reason, "length");
});

test("abort inside a chunk prevents all later frames", async () => {
  const controller = new AbortController();
  const seen = [];
  await assert.rejects(consume(input([row("半"), final]), v => {
    seen.push(v);
    controller.abort();
  }, controller.signal), { name: "AbortError" });
  assert.deepEqual(seen, ["半"]);
});

test("timeout cancels a stalled reader", async () => {
  let closed = false;
  const controller = new AbortController();
  setTimeout(() => controller.abort(new DOMException("timeout", "TimeoutError")), 10);
  await assert.rejects(consume(new ReadableStream({ cancel() { closed = true; } }),
    () => {}, controller.signal), { name: "TimeoutError" });
  assert.ok(closed);
});

test("numbered duplicate title lines count once", () => {
  assert.deepEqual(titleCounts("标题1：南昌\n标题2：南昌\n3. 九江\n"), { lines: 3, distinct: 2 });
});

test("MCP initialization, empty cursor and zero probability", async () => {
  const session = mcpSession();
  const discovered = await session.discover();
  assert.deepEqual(discovered.map(t => t.name), ["read_outline", "check_weather"]);
  assert.deepEqual(session.log.map(e => e.request.method), ["initialize", "notifications/initialized", "tools/list", "tools/list"]);
  assert.deepEqual(session.log[2].request.params, {});
  assert.deepEqual(session.log[3].request.params, { cursor: "" });
  assert.equal((await session.call("check_weather", { region: "A", day: "2026-12-19" })).rain, 0);
});

const valid = { article_id: 12, version: 4 };
test("no tool calls before discovery or on bad arguments", async () => {
  const session = mcpSession();
  await assert.rejects(session.call("read_outline", valid));
  await session.discover();
  for (const article_id of ["12", null, false, 12.5, 0, -1, 2 ** 53]) {
    await assert.rejects(session.call("read_outline", { ...valid, article_id }), /正整数/);
  }
  await assert.rejects(session.call("read_outline", { ...valid, extra: true }));
  await assert.rejects(session.call("write", valid));
  assert.equal(session.log.length, 4);
  await assert.rejects(session.call("read_outline", { ...valid, version: 3 }), /拒绝/);
  assert.equal((await session.call("read_outline", valid)).sections.length, 3);
});

test("MCP client rejects mismatched IDs, capabilities and repeated cursors", async () => {
  for (const corrupt of [
    r => { r.id = 100; },
    r => { r.result.capabilities = {}; },
    r => { if (r.result.tools) r.result.nextCursor = ""; },
  ]) {
    const client = mcpSession(m => {
      const reply = dispatch(m);
      if (reply) corrupt(reply);
      return reply;
    });
    await assert.rejects(client.discover());
    await assert.rejects(client.call("read_outline", valid));
  }
});

test("wrong version, blank section and boolean probability are rejected", () => {
  for (const reply of [{ version: 3, sections: ["a"] }, { sections: [" "] }, { sections: [] }]) {
    assert.throws(() => validateOutput("read_outline", valid, { structuredContent: { ...valid, ...reply } }));
  }
  const args = { region: "A", day: "2026-12-19" };
  assert.throws(() => validateOutput("check_weather", args, { structuredContent: { ...args, rain: false } }));
});

test("only installed local model names are eligible", () => {
  assert.deepEqual(localNames([{ name: "tiny", size: 10 }, { name: "tiny:cloud", size: 10 },
    { name: "remote", remote_host: "https://example.org", size: 10 }, { name: "empty", size: 0 },
    { name: "alias", remote_model: "other", size: 10 }]), ["tiny"]);
});

async function helper(t, ollama) {
  const { server, pairing } = await serve({ port: 0, ollama });
  t.after(() => server.close());
  return (path, data, headers = {}) => fetch("http://127.0.0.1:" + server.address().port + "/" + path, {
    method: "POST", body: JSON.stringify(data),
    headers: { "Content-Type": "application/json", Authorization: "Bearer " + pairing, ...headers },
  });
}

test("local assistant enforces origin, pairing, methods and parameter allowlist", async t => {
  const post = await helper(t, () => { throw new Error("unexpected model traffic"); });
  const call = { jsonrpc: "2.0", id: 1, method: "tools/call", params: { name: "read_outline", arguments: valid } };
  assert.equal((await post("mcp", call, { Origin: "https://example.org" })).status, 403);
  assert.equal((await post("mcp", call, { Authorization: "" })).status, 401);
  assert.equal((await post("mcp", call, { "MCP-Protocol-Version": "bad" })).status, 400);
  assert.equal((await post("pull", {})).status, 404);
  assert.equal((await (await post("mcp", call)).json()).result.structuredContent.version, 4);
  call.params.arguments = { ...valid, article_id: true };
  assert.equal((await (await post("mcp", call)).json()).error.code, -32602);
  call.params.name = "write";
  assert.equal((await (await post("mcp", call)).json()).error.code, -32602);
});

test("chat limits allowed inputs and forwards NDJSON without buffering into JSON", async t => {
  const post = await helper(t, (url, opts) => {
    assert.equal(opts.redirect, "error");
    if (url.endsWith("/tags")) return Response.json({ models: [{ name: "tiny", size: 42 }] });
    assert.equal(url, "http://127.0.0.1:11434/api/chat");
    assert.equal(JSON.parse(opts.body).stream, true);
    return new Response(input([row("初"), final]));
  });
  for (const bad of [{ model: "other" }, { tools: [] }, { prompt: " " }]) {
    assert.equal((await post("chat", { prompt: "hi", model: "tiny", ...bad })).status, 400);
  }
  const response = await post("chat", { prompt: "hi", model: "tiny" });
  assert.equal((await consume(response.body, () => {}, signal())).text, "初稿");
});

test("upstream connection failure returns an error instead of a demo", async t => {
  const post = await helper(t, () => { throw new Error("offline"); });
  assert.equal((await post("models", {})).status, 502);
});

const config = { city: "南昌", year: 2025, success: "draft", empty: "ask", limit: 2 };
test("flow matches the RAG experiment for both node orders", () => {
  for (const city of ["南昌", "九江"]) for (const year of [2023, 2024, 2025]) {
    for (const limit of [2, 3]) for (const early of [true, false]) {
      const data = retrieve(city, year, limit);
      const run = createFlow({ ...config, city, year, limit, early }).run(true);
      assert.equal(run.choice, data[early ? "early" : "late"].length ? 0 : 1);
    }
  }
});

test("recovery retries only the failed step and preserves references", () => {
  const flow = createFlow({ ...config, early: true, fault: true, outline: true });
  assert.equal(flow.run().current, "filter");
  assert.equal(flow.run(true).failed, true);
  const end = flow.run(true);
  assert.deepEqual(end.attempts, { recall: 1, filter: 1, limit: 1, gate: 2, outline: 1, draft: 1 });
  assert.match(end.history.at(-1), /引用记录 B/);
  assert.deepEqual(flow.run(true), end);
});

test("review redirects a mismatching outline, and empty branch is editable", () => {
  const make = params => createFlow({ ...config, ...params }).run(true).visited.at(-1);
  assert.equal(make({ year: 2024, outline: true }), "review");
  assert.equal(make({ year: 2024 }), "draft");
  assert.equal(make({ empty: "review" }), "review");
});
