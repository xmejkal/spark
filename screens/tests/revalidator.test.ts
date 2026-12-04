import { expect, test } from "bun:test";
import { FakeOperationRunner, type RunResult } from "../src/operation_runner";
import { REVALIDATE_MS, SceneRevalidator } from "../src/revalidator";

const CURRENT: RunResult = { ok: true, structured: { op: "show-layout", status: "ok", data: null }, text: "" };
const SCENE = { op: "show-layout", status: "ok", data: { schema: 1, fingerprint: "b".repeat(64) } };
const NEW_SCENE: RunResult = { ok: true, structured: SCENE, text: "" };

// A revalidator over a fake runner that answers `answer`, holding the scene of fingerprint "a" and the arguments of the call that opened it.
function held(answer: RunResult, canRun = true) {
  const runner = new FakeOperationRunner({ "show-layout": answer });
  runner.canRun = canRun;
  const drawn: unknown[] = [];
  const revalidator = new SceneRevalidator(runner, (envelope) => drawn.push(envelope));
  revalidator.use({ project: "/p", holes: "all" });
  revalidator.hold("a".repeat(64));
  return { runner, drawn, revalidator };
}

test("it asks show-layout again with the call's arguments and the fingerprint it holds as seen", async () => {
  const { runner, revalidator } = held(CURRENT);
  await revalidator.revalidate();
  expect(runner.calls).toEqual([{ op: "show-layout", values: { project: "/p", holes: "all", seen: "a".repeat(64) } }]);
});

test("a current answer draws nothing", async () => {
  const { drawn, revalidator } = held(CURRENT);
  await revalidator.revalidate();
  expect(drawn).toEqual([]);
});

test("a new scene from Python is handed to be drawn again, whole", async () => {
  const { drawn, revalidator } = held(NEW_SCENE);
  await revalidator.revalidate();
  expect(drawn).toEqual([SCENE]);
});

test("a run that failed, or that the host refused, draws nothing and the next revalidate asks again", async () => {
  const { runner, drawn, revalidator } = held({ ok: false, refused: true, finding: null });
  await revalidator.revalidate();
  await revalidator.revalidate();
  expect([runner.calls.length, drawn]).toEqual([2, []]);
});

test("an App that holds no fingerprint (a preview or a written edit drew it) asks nothing", async () => {
  const { runner, revalidator } = held(NEW_SCENE);
  revalidator.hold(null);
  await revalidator.revalidate();
  expect(runner.calls).toEqual([]);
});

test("an App with no arguments of its call asks nothing", async () => {
  const runner = new FakeOperationRunner({ "show-layout": NEW_SCENE });
  const revalidator = new SceneRevalidator(runner, () => {});
  revalidator.hold("a".repeat(64));
  await revalidator.revalidate();
  expect(runner.calls).toEqual([]);
});

test("a host with no server tools is asked nothing", async () => {
  const { runner, revalidator } = held(NEW_SCENE, false);
  await revalidator.revalidate();
  expect(runner.calls).toEqual([]);
});

test("only one revalidation runs at a time", async () => {
  const { runner, revalidator } = held(CURRENT);
  await Promise.all([revalidator.revalidate(), revalidator.revalidate(), revalidator.revalidate()]);
  expect(runner.calls.length).toBe(1);
  await revalidator.revalidate();
  expect(runner.calls.length).toBe(2);
});

// A window that records its listeners, and a timer that records its interval.
function watched() {
  const listeners: Record<string, () => void> = {};
  const win = { addEventListener: (type: string, fn: () => void) => void (listeners[type] = fn) };
  const timers: Array<{ fn: () => void; ms: number }> = [];
  const every = (fn: () => void, ms: number) => void timers.push({ fn, ms });
  return { listeners, win, timers, every };
}

test("it revalidates on focus and every REVALIDATE_MS", async () => {
  const { runner, revalidator } = held(CURRENT);
  const w = watched();
  revalidator.watch(w.win, w.every);
  expect(REVALIDATE_MS).toBe(30000);
  expect(w.timers.map((t) => t.ms)).toEqual([REVALIDATE_MS]);
  w.listeners.focus();
  w.timers[0].fn();
  await Promise.resolve();
  await new Promise((resolve) => setTimeout(resolve, 0));
  expect(runner.calls.length).toBe(1); // the second began while the first ran: one at a time
  await revalidator.revalidate();
  expect(runner.calls.length).toBe(2);
});

// A document that says whether it is visible and records its listener.
function shown(state: "visible" | "hidden") {
  const listeners: Record<string, () => void> = {};
  const doc = { visibilityState: state, addEventListener: (type: string, fn: () => void) => void (listeners[type] = fn) };
  return { doc, listeners };
}

test("it revalidates when the document turns visible, and never while it is hidden (P1579 4b)", async () => {
  const { runner, revalidator } = held(CURRENT);
  const w = watched();
  const d = shown("hidden");
  revalidator.watch(w.win, w.every, d.doc);
  w.listeners.focus();
  w.timers[0].fn();
  d.listeners.visibilitychange();
  await new Promise((resolve) => setTimeout(resolve, 0));
  expect(runner.calls).toEqual([]);
  d.doc.visibilityState = "visible";
  d.listeners.visibilitychange();
  await new Promise((resolve) => setTimeout(resolve, 0));
  expect(runner.calls.length).toBe(1);
});
