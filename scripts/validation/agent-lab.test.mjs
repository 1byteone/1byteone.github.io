import test from "node:test";
import assert from "node:assert/strict";
import { fuse, retrieve, cases, weather, schedule, startDelivery, deliver } from "../../static/js/agent-lab/core.js";

test("CropWise: late filtering drops the only usable citation", () => {
  const result = retrieve("南昌", 2025, 2);
  assert.deepEqual(result.ranking.map(r => [r.id, r.score.toFixed(8)]), [
    ["A", "0.01626124"], ["C", "0.01626124"], ["B", "0.00793651"], ["D", "0.00793651"],
  ]);
  assert.deepEqual(result.late, []);
  assert.deepEqual(result.early, ["B"]);
  assert.deepEqual(retrieve("南昌", 2025, 3).late, ["B"]);
  assert.deepEqual(retrieve("南昌", 2023, 4).early, []);
  assert.deepEqual(retrieve("九江", 2025, 2).early, ["C"]);
});

test("RRF counts each occurrence, even inside the same ranked list", () => {
  const first = list => fuse([list, ["B"]])[0].id;
  assert.deepEqual(["AB", "AAB", "AAAB"].map(s => first([...s])), ["B", "A", "A"]);
  assert.equal(first([...new Set("AAAB")]), "B");
});

test("weather rejects invalid inputs before invocation and retains zero", () => {
  const [, input, output] = cases[0];
  assert.match(weather(input, () => output).message, /0%/);
  for (const bad of [null, [], {}, { ...input, day: "2026-12-00" }, { ...input, option: 2 }]) {
    assert.equal(weather(bad, assert.fail).code, "INVALID");
  }
  assert.equal(weather({ ...input, region: null }, assert.fail).code, "CLARIFY");
  assert.equal(weather({ ...input, day: "2027-01-01" }, assert.fail).code, "OUT_OF_RANGE");
  for (const rain of [false, true, null, undefined, "1", -1, 1.1, NaN]) {
    assert.equal(weather(input, () => ({ ...output, rain })).code, "BAD_VALUE");
  }
  assert.equal(weather(input, () => ({ ...output, day: "2026-12-18" })).code, "MISMATCH");
});

for (const [name, input, output, expected] of cases) {
  test("weather fixture: " + name, () => assert.equal(weather(input, () => output).code, expected));
}

test("the join preserves provenance and retries only the failed branch", () => {
  for (const first of ["archive", "search"]) {
    for (const fault of [true, false]) {
      const frames = schedule(first, 3, fault);
      const end = frames.at(-1);
      assert.equal(end.pages.filter(row => row.page === "p7").length, 2);
      assert.deepEqual(end.calls, { archive: 1, search: fault ? 2 : 1 });
      assert.deepEqual(end.result.merge, ["p7", "p8", "p9"]);
      assert.deepEqual(end.result.truncate, ["p7", first === "archive" || fault ? "p9" : "p8"]);
      assert.ok(frames.slice(0, -1).every(frame => !frame.result));
    }
  }
  assert.deepEqual(schedule("search", 1, false).at(-1).result.merge, ["p7"]);
});

for (const fault of ["before", "gap", "after", "none"]) {
  test("reboot after " + fault, () => {
    for (const stable of [true, false]) {
      const crashed = deliver(startDelivery(), fault, stable);
      assert.equal(crashed.phase, fault === "none" ? "done" : "crashed");
      const end = deliver(crashed, fault, stable);
      assert.equal(end.phase, "done");
      assert.equal(end.attempts, fault === "gap" ? 2 : 1);
      assert.equal(end.inbox.length, fault === "gap" && !stable ? 2 : 1);
      assert.equal(end.receipt, end.inbox.length);
      assert.equal(deliver(end, fault, stable), end);
    }
  });
}
