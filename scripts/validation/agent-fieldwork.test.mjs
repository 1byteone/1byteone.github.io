import test from "node:test";
import assert from "node:assert/strict";
import { memory, cache, schedule, pictures, device, migrate, fuel } from "../../static/js/agent-lab/fieldwork.js";

test("removing a per-draft preference inherits the current default unless pinned", () => {
  const change = {temporary: "正式", updated: "简短"};
  const timeline = memory({...change, policy: "current"});
  assert.deepEqual(timeline.map(row => row.slice(1)), [
    ["平实", "平实"], ["正式", "平实"], ["正式", "简短"], ["简短", "简短"],
  ]);
  assert.equal(memory({...change, policy: "snapshot"}).at(-1)[1], "平实");
});

test("transfer needs a new grant version even after tenant and viewer isolation", () => {
  for (const [scope, wrong] of [["filter", 3], ["desk", 2], ["reader", 1], ["version", 0]]) {
    const rows = cache({scope, transfer: true});
    assert.equal(rows.filter(row => !row.correct).length, wrong);
    assert.equal(rows[0].hit, false);
  }
  const last = cache({scope: "reader", transfer: false}).at(-1);
  assert.ok(last.hit && last.correct);
});

test("fair dispatch changes waits but cannot preempt the running job", () => {
  for (const [cost, fifo, fair, end] of [[1, 8, 1, 9], [8, 15, 8, 16]]) {
    const a = schedule(8, cost, false);
    const b = schedule(8, cost, true);
    assert.deepEqual([a.starts["乙1"], b.starts["乙1"]], [fifo, fair]);
    assert.equal(a.starts["甲2"] + 1, b.starts["甲2"]);
    assert.equal(a.end, end);
    assert.equal(b.end, end);
  }
});

test("image slots are shared across drafts, never within the same source of one draft", () => {
  assert.deepEqual(pictures(2, 1, 3).finished, [4]);
  assert.deepEqual(pictures(4, 1, 3).finished, [8]);
  assert.deepEqual(pictures(4, 3, 2).finished, [10, 12, 12]);
  assert.deepEqual(pictures(4, 3, 3).finished, [8, 8, 8]);
  assert.deepEqual(pictures(4, 3, 1).finished, [20, 22, 24]);
  assert.throws(() => pictures(2, 3, 0), RangeError);
});

test("all six arrival orders preserve distinct collection times under per-field event time", () => {
  const orders = ["012","021","102","120","201","210"];
  for (const [strategy, passed] of [["device", 0], ["arrival", 3], ["time", 6]]) {
    assert.equal(orders.filter(s => device(strategy, s).ok).length, passed);
  }
  const {values} = device("time", "210");
  assert.equal(values.get("电量").at, 2);
  assert.equal(values.get("信号").at, 1);
});

test("100% backfill hides a divergent URL until a fresh conditional write", () => {
  for (const repair of ["empty", "stale"]) {
    assert.deepEqual(migrate({cover: "帆船", repair}), {changed: 0, filled: 2, mismatches: 1, actual: "灯塔"});
  }
  assert.deepEqual(migrate({cover: "帆船", repair: "fresh"}), {changed: 1, filled: 2, mismatches: 0, actual: "帆船"});
  assert.equal(migrate({cover: "灯塔", repair: "fresh"}).changed, 0);
});

test("fuel is independent per batch and a trap has no numeric result", () => {
  assert.equal(fuel(0, 5).total, 0);
  assert.equal(fuel(0, 4).total, null);
  assert.equal(fuel(41, 500).remaining, 3);
  assert.equal(fuel(42, 500).total, null);
  assert.equal(fuel(80, 2000).remaining, 1035);
  assert.equal(fuel(8, 500).remaining, 399);
  for (const n of [NaN, Infinity, -1, 0.5, 10001]) assert.throws(() => fuel(n, 500), RangeError);
});
