// P1629 #2313: Undo and Redo on the History line. The pure functions of history_line.ts, and the press on an AppDrawer with a fake runner.
import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { AppDrawer } from "../src/app_draw";
import { blocked, historyOf, historyWords, stepValues } from "../src/history_line";
import { FakeOperationRunner, McpHostRunner } from "../src/operation_runner";
import { previewOf, isRefusedMove } from "../src/move_envelope";
import { sceneOf } from "../src/scene";

const fixture = (name: string): any => JSON.parse(readFileSync(join(import.meta.dir, "fixtures", name), "utf8"));
const FP = "a".repeat(64);
const FP2 = "b".repeat(64);
const HISTORY = { last: "Last kept: LedRed5mm, pin A, in hole 19b.f", redo_last: null, undo: 1, redo: 0 };
const BASE = fixture("button-light-xiao.scene.json");
const SHOW = { ...BASE, data: { ...BASE.data, fingerprint: FP, history: HISTORY } };
const MOVE = fixture("edit-layout-move-preview.answer.json");
const UNDONE = {
  ...MOVE,
  op: "undo-layout-edit",
  data: { ...MOVE.data, written: true, tell: "The kept edit on breadboard is undone: LedRed5mm.", fingerprint: FP2,
    history: { last: null, redo_last: "Redo brings back: LedRed5mm", undo: 0, redo: 1 }, preview: { ...MOVE.data.preview, written: true, words: "Undone. LedRed5mm, pin A, is back where it was before." } },
};
const STALE = { envelope: 1, op: "undo-layout-edit", status: "problems", data: null, problems: [{ code: "scene_changed", sentence: "Not undone.", fix: "Look again." }], unchecked: [] };
const PREVIEW = { ...MOVE, data: { ...MOVE.data, fingerprint: FP, history: HISTORY } };

test("historyOf reads the block of any answer, historyWords joins what Python wrote, and blocked says why a button cannot run", () => {
  expect([historyOf(SHOW), historyOf(UNDONE)?.redo_last, historyOf({ data: { history: { last: null, undo: 0, redo: 0 } } }), historyOf(null)]).toEqual([HISTORY, "Redo brings back: LedRed5mm", null, null]);
  expect([historyWords(HISTORY), historyWords({ last: "A", redo_last: "B", undo: 1, redo: 1 }), historyWords({ last: null, redo_last: null, undo: 0, redo: 0 })]).toEqual([HISTORY.last, "A · B", null]);
  expect([blocked(0, FP), blocked(2, null), blocked(2, FP), blocked(2, null, true), blocked(0, null, true)]).toEqual(["none", "proof", null, "listing", "none"]);
});

test("stepValues is the board's project, surface and settings with seen, and null with no project or no fingerprint", () => {
  expect(stepValues("/p", "breadboard", { trail_spacing: "wide" }, FP)).toEqual({ project: "/p", surface: "breadboard", trail_spacing: "wide", seen: FP });
  expect([stepValues(undefined, "breadboard", {}, FP), stepValues("/p", "breadboard", {}, null)]).toEqual([null, null]);
});

test("an undo answer is drawn as a written edit: its scene, its marks, and a refused one as a refusal", () => {
  expect(sceneOf(UNDONE).surface.id).toBe("breadboard");
  expect(previewOf(UNDONE)?.words).toStartWith("Undone.");
  expect([isRefusedMove(STALE), isRefusedMove(UNDONE)]).toEqual([true, false]);
});

function drawer(runner: FakeOperationRunner, onWritten?: (envelope: any) => void) {
  const told: string[] = [];
  const refusals: string[] = [];
  const opens: string[] = [];
  const stays: Array<number | null> = [];
  const els = () => ({
    hidden: true,
    textContent: "",
    dataset: {} as Record<string, string>,
    attrs: {} as Record<string, string>,
    setAttribute(k: string, v: string) {
      this.attrs[k] = v;
    },
    removeAttribute(k: string) {
      delete this.attrs[k];
    },
  });
  const history: any = {
    line: { hidden: true },
    words: { textContent: "", dataset: { nothing: "NOTHING" } },
    undo: Object.assign(els(), { textContent: "Undo", dataset: { busy: "Undoing…", keeping: "Undoing…", failed: "SHELL-U", toldRefused: "TOLD-R", toldFailed: "TOLD-F" } }),
    redo: Object.assign(els(), { textContent: "Redo", dataset: { busy: "Redoing…", keeping: "Redoing…", failed: "SHELL-R", toldRefused: "TOLD-R2", toldFailed: "TOLD-F2" } }),
    undoWhy: { hidden: true, textContent: "", dataset: { none: "NO-UNDO", proof: "NO-PROOF", listing: "NO-LISTING" } },
    redoWhy: { hidden: true, textContent: "", dataset: { none: "NO-REDO", proof: "NO-PROOF", listing: "NO-LISTING" } },
  };
  const strip: any = { hidden: true, textContent: "", dataset: {} as Record<string, string>, tabIndex: 0, focused: 0, focus() { this.focused++; } };
  const d = new AppDrawer({
    doc: { getElementById: (id: string) => (id === "strip" ? strip : null) } as any,
    host: { runner, sink: { tell: (t: string) => void told.push(t) } },
    revalidator: { track: () => {}, untrack: () => {} },
    open: ((_s: any, _d: any, _h: any, preview: any, stay: number | null) => (stays.push(stay), opens.push(preview?.written ? "written" : preview ? "preview" : "board"), () => 1)) as any,
    refuse: (_doc: any, words: string) => void refusals.push(words),
    tell: () => {},
    afterDraw: () => {},
    history,
    onWritten,
  });
  d.use({ project: "/p", trail_spacing: "wide" });
  return { d, told, refusals, opens, history, strip, stays };
}
const ok = (structured: any) => ({ ok: true as const, structured, text: "" });

test("the line shows on a board as it stands and on a written edit, shows Python's words, and is hidden on an unkept preview and with no runner", () => {
  const off = new FakeOperationRunner();
  off.canRun = false;
  const line = (runner: FakeOperationRunner, answer: any) => {
    const { d, history } = drawer(runner);
    d.draw({ structuredContent: answer });
    return [!history.line.hidden, history.words.textContent];
  };
  expect(line(new FakeOperationRunner(), SHOW)).toEqual([true, HISTORY.last]);
  expect(line(new FakeOperationRunner(), UNDONE)).toEqual([true, "Redo brings back: LedRed5mm"]);
  expect(line(new FakeOperationRunner(), PREVIEW)[0]).toBe(false);
  expect(line(off, SHOW)[0]).toBe(false);
  const empty = { ...SHOW, data: { ...SHOW.data, history: { last: null, redo_last: null, undo: 0, redo: 0 } } };
  expect(line(new FakeOperationRunner(), empty)).toEqual([true, "NOTHING"]);
});

test("a button with nothing to step, or with no fingerprint, is aria-disabled and says why; the other is enabled", () => {
  const { d, history } = drawer(new FakeOperationRunner());
  d.draw({ structuredContent: SHOW });
  expect([history.undo.attrs["aria-disabled"], history.redo.attrs["aria-disabled"], history.undoWhy.hidden, history.redoWhy.hidden, history.redoWhy.textContent]).toEqual([undefined, "true", true, false, "NO-REDO"]);
  const none = drawer(new FakeOperationRunner());
  none.d.draw({ structuredContent: { ...SHOW, data: { ...SHOW.data, fingerprint: null } } });
  expect([none.history.undo.attrs["aria-disabled"], none.history.undoWhy.textContent]).toEqual(["true", "NO-PROOF"]);
});

test("a press runs the operation once with the board's project, surface, settings and seen; the answer is drawn, Claude is told its tell once, the focus is on the strip", async () => {
  const runner = new FakeOperationRunner({ "undo-layout-edit": ok(UNDONE) });
  const { d, told, opens, strip, history } = drawer(runner);
  d.draw({ structuredContent: SHOW });
  await d.historyStep("undo");
  expect(runner.calls).toEqual([{ op: "undo-layout-edit", values: { project: "/p", surface: "breadboard", trail_spacing: "wide", seen: FP } }]);
  expect([opens, told.filter((t) => t !== ""), strip.dataset.state, strip.focused]).toEqual([["board", "written"], [UNDONE.data.tell], "kept", 1]);
  expect([history.undo.attrs["aria-disabled"], history.redo.attrs["aria-disabled"], history.words.textContent]).toEqual(["true", undefined, "Redo brings back: LedRed5mm"]); // the new board's line
  await d.historyStep("undo"); // nothing to undo now: no run
  expect(runner.calls.length).toBe(1);
});

test("a disabled button and a missing project run nothing", async () => {
  const runner = new FakeOperationRunner();
  const { d } = drawer(runner);
  d.draw({ structuredContent: SHOW });
  await d.historyStep("redo");
  d.use({});
  await d.historyStep("undo");
  expect(runner.calls).toEqual([]);
});

test("a refusal re-reads the board with the same values and no seen, draws it, then shows Python's words and tells the shell's refused line", async () => {
  const runner = new FakeOperationRunner({ "undo-layout-edit": ok(STALE), "show-layout": ok(SHOW) });
  const { d, told, opens, strip, refusals } = drawer(runner);
  d.draw({ structuredContent: SHOW });
  await d.historyStep("undo");
  expect(runner.calls.map((c) => c.op)).toEqual(["undo-layout-edit", "show-layout"]);
  expect(runner.calls[1].values).toEqual({ project: "/p", surface: "breadboard", trail_spacing: "wide" });
  expect([opens, strip.textContent, strip.dataset.state, strip.hidden, strip.focused, refusals, told.at(-1)]).toEqual([["board", "board"], "Not undone. Look again.", "refused", false, 1, [], "TOLD-R"]);
});

test("a refusal whose re-read fails shows the finding in the strip, never through refuse (P1621: refuse stops the walk)", async () => {
  const runner = new FakeOperationRunner({ "undo-layout-edit": ok(STALE), "show-layout": { ok: false, refused: false, finding: "Could not read." } });
  const { d, refusals, strip } = drawer(runner);
  d.draw({ structuredContent: SHOW });
  await d.historyStep("undo");
  expect([refusals, strip.textContent, strip.dataset.state]).toEqual([[], "Could not read.", "refused"]);
});

test("P1621: a redraw after a refusal (P1579's re-check) keeps the strip's words, its state and the focus", async () => {
  const runner = new FakeOperationRunner({ "undo-layout-edit": ok(STALE), "show-layout": ok(SHOW) });
  const { d, strip } = drawer(runner);
  d.draw({ structuredContent: SHOW });
  await d.historyStep("undo");
  const focused = strip.focused;
  strip.ownerDocument = { activeElement: strip }; // the focus is on the strip
  strip.hidden = true; // open() hides the strip on a redraw
  d.draw({ structuredContent: SHOW }, true);
  expect([strip.textContent, strip.dataset.state, strip.hidden, strip.focused - focused]).toEqual(["Not undone. Look again.", "refused", false, 1]);
  d.draw({ structuredContent: SHOW }); // a new answer from Claude or a drag clears it
  expect(strip.dataset.state).toBe("");
});

test("P1621: a proof view (every hole) gives its own why, not the finding's", () => {
  const one = drawer(new FakeOperationRunner());
  one.d.use({ project: "/p", holes: "all" });
  one.d.draw({ structuredContent: SHOW });
  expect([one.history.undoWhy.textContent, one.history.undoWhy.hidden]).toEqual(["NO-LISTING", false]);
  const two = drawer(new FakeOperationRunner());
  two.d.draw({ structuredContent: { ...SHOW, data: { ...SHOW.data, fingerprint: null } } });
  expect(two.history.undoWhy.textContent).toBe("NO-PROOF");
});

test("a failed run shows the shell's words and tells the shell's failed line, and does not re-read the board", async () => {
  const runner = new FakeOperationRunner();
  const { d, told, strip, refusals, history } = drawer(runner);
  d.draw({ structuredContent: SHOW });
  await d.historyStep("undo");
  expect(runner.calls.map((c) => c.op)).toEqual(["undo-layout-edit"]);
  expect([strip.textContent, strip.dataset.state, strip.focused, refusals, told.filter((t) => t !== ""), history.undo.attrs]).toEqual(["SHELL-U", "failed", 0, [], ["TOLD-F"], {}]);
});

test("a second press while the run is out runs nothing, and the busy words show", async () => {
  let release: (r: any) => void = () => {};
  const runner = new FakeOperationRunner();
  runner.run = (op, values) => (runner.calls.push({ op, values }), new Promise((r) => (release = r)));
  const { d, history, strip } = drawer(runner);
  d.draw({ structuredContent: SHOW });
  const first = d.historyStep("undo");
  const second = d.historyStep("undo");
  expect([history.undo.textContent, strip.textContent, history.undo.attrs["aria-busy"], runner.calls.length]).toEqual(["Undoing…", "Undoing…", "true", 1]);
  release(ok(UNDONE));
  await Promise.all([first, second]);
  expect(runner.calls.length).toBe(1);
  expect(history.undo.textContent).toBe("Undo");
});

test("a new draw while the run is out drops a refusal's re-read but not a written step's drawing", async () => {
  for (const [answer, shown] of [[STALE, 0], [UNDONE, 1]] as const) {
    let release: (r: any) => void = () => {};
    const runner = new FakeOperationRunner({ "show-layout": ok(SHOW) });
    const inner = runner.run.bind(runner);
    runner.run = (op, values) => (op === "undo-layout-edit" ? new Promise((r) => (release = r)) : inner(op, values));
    const { d, opens, told } = drawer(runner);
    d.draw({ structuredContent: SHOW });
    const pending = d.historyStep("undo");
    d.draw({ structuredContent: SHOW });
    release(ok(answer));
    await pending;
    expect([opens.filter((o) => o === "written").length, told.filter((t) => t !== "").length]).toEqual([shown, shown]);
  }
});

test("the App's runner with the new list runs undo and redo and still refuses anything else", async () => {
  const calls: string[] = [];
  const bridge = { hostCan: () => true, callTool: async (n: string) => (calls.push(n), { answered: false } as any) };
  const runner = new McpHostRunner(bridge, ["edit-layout-preview", "show-layout", "edit-layout", "undo-layout-edit", "redo-layout-edit"]);
  await runner.run("undo-layout-edit", {});
  expect(await runner.run("add-surface", {})).toEqual({ ok: false, refused: true, finding: null });
  expect(calls).toEqual(["undo-layout-edit"]);
});

test("a press sends every kind setting of the tool input, and a proof view (every hole) gives no fingerprint to guard with", async () => {
  const runner = new FakeOperationRunner({ "undo-layout-edit": ok(UNDONE) });
  const { d, history } = drawer(runner);
  d.use({ project: "/p", trail_spacing: "wide", track_routing: "bus-together" });
  d.draw({ structuredContent: SHOW });
  await d.historyStep("undo");
  expect(runner.calls[0].values).toEqual({ project: "/p", surface: "breadboard", track_routing: "bus-together", trail_spacing: "wide", seen: FP });
  const proof = drawer(new FakeOperationRunner());
  proof.d.use({ project: "/p", holes: "all" });
  proof.d.draw({ structuredContent: SHOW });
  expect([proof.history.undo.attrs["aria-disabled"], proof.history.undoWhy.textContent]).toEqual(["true", "NO-LISTING"]);
  expect(history.line.hidden).toBe(false);
});

test("the answer of a dry run of an undo does not show the History line", () => {
  const dry = { ...UNDONE, data: { ...UNDONE.data, written: false } };
  const { d, history } = drawer(new FakeOperationRunner());
  d.draw({ structuredContent: dry });
  expect(history.line.hidden).toBe(true);
});

test("a refusal's re-read stays on the step the person is at, not step 1", async () => {
  const runner = new FakeOperationRunner({ "undo-layout-edit": ok(STALE), "show-layout": ok(SHOW) });
  const { d, stays } = drawer(runner);
  d.draw({ structuredContent: SHOW });
  await d.historyStep("undo");
  expect(stays).toEqual([null, 1]); // the first draw opens at its own step; the re-read is a revalidated draw that keeps the walk's step (here 1)
});

test("P1980: a written press hands its envelope to onWritten once, and a refused press does not", async () => {
  const written: any[] = [];
  const done = drawer(new FakeOperationRunner({ "undo-layout-edit": ok(UNDONE) }), (envelope) => void written.push(envelope));
  done.d.draw({ structuredContent: SHOW });
  await done.d.historyStep("undo");
  expect(written).toEqual([UNDONE]);
  const refused = drawer(new FakeOperationRunner({ "undo-layout-edit": ok(STALE), "show-layout": ok(SHOW) }), (envelope) => void written.push(envelope));
  refused.d.draw({ structuredContent: SHOW });
  await refused.d.historyStep("undo");
  expect(written.length).toBe(1);
});
