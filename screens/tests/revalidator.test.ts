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
  const refused: string[] = [];
  const revalidator = new SceneRevalidator(runner, (envelope) => drawn.push(envelope), (words) => refused.push(words));
  revalidator.use({ project: "/p", holes: "all" });
  revalidator.track("a".repeat(64));
  return { runner, drawn, refused, revalidator };
}

// P1621 review: an App opened by edit-layout-preview holds part, pin and hole, which show-layout refuses: the re-check asks with the board's own.
test("a re-check after a preview-opened App asks with project, surface and the kind settings only, never the move's part, pin and hole", async () => {
  const { runner, revalidator } = held(CURRENT);
  revalidator.use({ project: "/p", surface: "breadboard", part: "LedRed5mm", pin: "A", hole: "16t.e", turn: 90, trail_spacing: "wide", dry_run: true });
  await revalidator.revalidate();
  expect(runner.calls).toEqual([{ op: "show-layout", values: { project: "/p", surface: "breadboard", trail_spacing: "wide", seen: "a".repeat(64) } }]);
});

// P1761 review: an edit-layout join's holes is a list, which show-layout refuses with "takes one value"
test("a join's list of holes is not asked; the every-hole view's \"all\" is", async () => {
  const { runner, revalidator } = held(CURRENT);
  revalidator.use({ project: "/p", holes: ["20b.j", "32t.c"] });
  await revalidator.revalidate();
  expect(runner.calls).toEqual([{ op: "show-layout", values: { project: "/p", seen: "a".repeat(64) } }]);
});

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
  revalidator.untrack();
  await revalidator.revalidate();
  expect(runner.calls).toEqual([]);
});

test("an App with no arguments of its call asks nothing", async () => {
  const runner = new FakeOperationRunner({ "show-layout": NEW_SCENE });
  const revalidator = new SceneRevalidator(runner, () => {});
  revalidator.track("a".repeat(64));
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
  expect(REVALIDATE_MS).toBe(3000);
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

test("a run that was out when what is on screen changed draws nothing (the race)", async () => {
  const { drawn, refused, runner, revalidator } = held(NEW_SCENE);
  const pending = revalidator.revalidate(); // the run is out, holding fingerprint A
  revalidator.untrack(); // a preview is drawn meanwhile
  await pending;
  expect([runner.calls.length, drawn, refused]).toEqual([1, [], []]);
  const again = held(NEW_SCENE);
  const second = again.revalidator.revalidate();
  again.revalidator.track("c".repeat(64)); // another scene is drawn meanwhile
  await second;
  expect(again.drawn).toEqual([]);
});

const REFUSED: RunResult = { ok: false, refused: false, finding: "nothing is built. Build again" };

test("an Operation that could not run is shown as a refusal, and the asking goes on with no seen until a fixed record gives a scene", async () => {
  const answers: RunResult[] = [REFUSED, REFUSED, NEW_SCENE];
  const calls: Array<Record<string, unknown>> = [];
  const runner = Object.assign(new FakeOperationRunner(), {
    run: async (_op: string, values: Record<string, unknown>) => (calls.push(values), answers.shift() as RunResult),
  });
  const drawn: unknown[] = [];
  const refused: string[] = [];
  const revalidator = new SceneRevalidator(runner, (envelope) => drawn.push(envelope), (words) => refused.push(words));
  revalidator.use({ project: "/p" });
  revalidator.track("a".repeat(64));
  await revalidator.revalidate();
  await revalidator.revalidate();
  expect([refused.length, drawn]).toEqual([2, []]);
  await revalidator.revalidate(); // the record is fixed
  expect(drawn).toEqual([SCENE]);
  expect(calls[0]).toEqual({ project: "/p", seen: "a".repeat(64) });
  expect(calls[1]).toEqual({ project: "/p" }); // the fingerprint was dropped by the refusal
});

test("a could-not-run envelope that is no error result, and one with no words, are refusals too", async () => {
  const bare = held({ ok: true, structured: { op: "show-layout", status: "could-not-run", data: null, unchecked: [{ sentence: "no build", fix: "build" }] }, text: "" });
  await bare.revalidator.revalidate();
  expect(bare.refused).toEqual(["no build. Build."]);
  const empty = held({ ok: false, refused: false, finding: null });
  await empty.revalidator.revalidate();
  expect(empty.refused.length).toBe(1);
  expect(empty.refused[0]).not.toBe("");
});

test("a host that refused the call is no refusal of the layout: the picture stays and the next try asks again", async () => {
  const { refused, runner, revalidator } = held({ ok: false, refused: true, finding: null });
  await revalidator.revalidate();
  await revalidator.revalidate();
  expect([refused, runner.calls.length]).toEqual([[], 2]);
});

test("a scene that had a finding (no fingerprint) is asked for with no seen, and drawn only when the answer has a fingerprint", async () => {
  const stuck = held({ ok: true, structured: { op: "show-layout", status: "problems", data: { schema: 1 } }, text: "" });
  stuck.revalidator.track(null);
  await stuck.revalidator.revalidate();
  expect(stuck.runner.calls).toEqual([{ op: "show-layout", values: { project: "/p", holes: "all" } }]);
  expect(stuck.drawn).toEqual([]); // still has its finding: nothing new
  const fixed = held(NEW_SCENE);
  fixed.revalidator.track(null);
  await fixed.revalidator.revalidate();
  expect(fixed.drawn).toEqual([SCENE]);
});
