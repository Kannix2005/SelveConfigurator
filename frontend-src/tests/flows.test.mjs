import assert from "node:assert/strict";
import test from "node:test";
import * as s from "../src/selve.js";

// Missing modules and helpers must fail their own test, not the whole file.
const session = () => import("../src/session.js");
const loader = () => import("../src/loader.js");

const later = () => {
  let resolve, reject;
  const promise = new Promise((a, b) => ((resolve = a), (reject = b)));
  return { promise, resolve, reject };
};

test("no id is free as long as the list has not been read", () => {
  assert.deepEqual(s.freeIds(null, 4), []);
});

test("the list is only current after a successful read with nothing pending", async () => {
  const { createLoader } = await loader();
  const state = { data: { value: null }, loading: { value: true }, error: { value: null }, current: { value: false } };
  const reads = [];
  const reload = createLoader(() => (reads.push(later()), reads.at(-1).promise), state);
  const first = reload();
  assert.equal(state.current.value, false);
  reads[0].reject(new Error("no"));
  await first;
  assert.equal(state.current.value, false);
  const second = reload();
  reads[1].resolve([0]);
  await second;
  assert.equal(state.current.value, true);
  const third = reload(true);
  assert.equal(state.current.value, false, "while reading again");
  reads[2].reject(new Error("no"));
  await third;
  assert.deepEqual([state.current.value, state.data.value], [false, [0]]);
});

test("a reload asked for during a read reads once more", async () => {
  const { createLoader } = await loader();
  const state = { data: { value: null }, loading: { value: true }, error: { value: null }, current: { value: false } };
  const reads = [];
  const reload = createLoader(() => (reads.push(later()), reads.at(-1).promise), state);
  reload();
  const after = reload(true); // after a write: the running read may have been too early
  const again = reload(true);
  reads[0].resolve("before");
  await new Promise((resolve) => setImmediate(resolve));
  assert.equal(reads.length, 2);
  assert.equal(state.current.value, false);
  reads[1].resolve("after");
  await Promise.all([after, again]);
  assert.deepEqual([reads.length, state.data.value, state.current.value], [2, "after", true]);
});

function gatewayMode() {
  const calls = [];
  const starting = later();
  return {
    calls,
    starting,
    start: () => (calls.push("start"), starting.promise),
    stop: () => (calls.push("stop"), Promise.resolve()),
  };
}

test("leaving while the start is on its way stops it as soon as it has started", async () => {
  const { createSession } = await session();
  const gw = gatewayMode();
  const mode = createSession(gw.start, gw.stop);
  const started = mode.start();
  mode.leave();
  gw.starting.resolve();
  assert.equal(await started, false);
  assert.deepEqual(gw.calls, ["start", "stop"]);
  mode.leave();
  assert.deepEqual(gw.calls, ["start", "stop"]);
});

test("a start that fails after leaving is stopped as well, it may have arrived", async () => {
  const { createSession } = await session();
  const gw = gatewayMode();
  const mode = createSession(gw.start, gw.stop);
  const started = mode.start();
  mode.leave();
  gw.starting.reject(new Error("timeout"));
  await assert.rejects(started);
  assert.deepEqual(gw.calls, ["start", "stop"]);
});

test("leaving stops what runs, but not what the gateway has ended itself", async () => {
  const { createSession } = await session();
  for (const ended of [false, true]) {
    const gw = gatewayMode();
    gw.starting.resolve();
    const mode = createSession(gw.start, gw.stop);
    assert.equal(await mode.start(), true);
    if (ended) mode.ended();
    await mode.leave();
    assert.deepEqual(gw.calls, ended ? ["start"] : ["start", "stop"]);
  }
});

test("a question that is still on its way is not asked again", async () => {
  const { oneAtATime } = await session();
  const answer = later();
  let asked = 0;
  const poll = oneAtATime(() => ((asked += 1), answer.promise));
  const first = poll();
  await poll();
  assert.equal(asked, 1);
  answer.resolve();
  await first;
  poll();
  assert.equal(asked, 2);
});

test("the name None of older libraries means unnamed", () => {
  assert.equal(s.cleanName("None"), "");
  assert.equal(s.cleanName(undefined), "");
  assert.equal(s.cleanName("Büro"), "Büro");
});

test("a failed read does not replace an entry that was read before", () => {
  const old = { id: 1, missing: false };
  assert.equal(s.keepReadable(old, { id: 1, missing: true }), old);
  assert.deepEqual(s.keepReadable(old, { id: 1, missing: false, value: 5 }), { id: 1, missing: false, value: 5 });
});

test("failed reads show under errors even with reads hidden", () => {
  const read = { kind: "call", name: "device_get_info", ok: false };
  assert.equal(s.showLogEntry(read, "error", false), true);
  assert.equal(s.showLogEntry(read, "all", false), true);
  assert.equal(s.showLogEntry({ ...read, ok: true }, "all", false), false);
  assert.equal(s.showLogEntry({ ...read, ok: true }, "all", true), true);
  assert.equal(s.showLogEntry({ kind: "event", name: "x", ok: true }, "call", false), false);
});

test("when every read failed, the reason of the first one is known", () => {
  const failed = { ok: false, kind: "integration", error: "x" };
  assert.deepEqual(s.firstFailure([failed, failed]), { kind: "integration", detail: "x" });
  assert.equal(s.firstFailure([failed, { ok: true }]), null);
});

test("a teach-in whose success was not seen is recognised by the new entry", async () => {
  const { taughtId } = await session();
  assert.equal(taughtId([0, 3], [0, 1, 3]), 1);
  assert.equal(taughtId([], [0]), 0);
  assert.equal(taughtId([0, 3], [0, 3]), null); // nothing new
  assert.equal(taughtId(null, [0, 3]), null); // unknown what was there before
  assert.equal(taughtId([0], null), null);
});
