// P1577 #2240: Keep this move. The pure functions of keep.ts, and the press on an AppDrawer with a fake runner.
import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { AppDrawer } from "../src/app_draw";
import { fingerprintOf, writeOutcome, keepValues, refusalLines, STALE_CODES, withRefusal } from "../src/keep";
import { FakeOperationRunner, McpHostRunner } from "../src/operation_runner";

const fixture = (name: string): any => JSON.parse(readFileSync(join(import.meta.dir, "fixtures", name), "utf8"));
const FP = "f".repeat(64);
const SHOW = fixture("button-light-xiao.scene.json");
const BASE = fixture("edit-layout-move-preview.answer.json");
const PREVIEW = { ...BASE, data: { ...BASE.data, fingerprint: FP } };
const WRITTEN = { ...BASE, data: { ...BASE.data, written: true, tell: "Kept LedRed5mm.", fingerprint: null, preview: { ...BASE.data.preview, written: true } } };
const STALE = { envelope: 1, op: "edit-layout", status: "problems", data: null, problems: [{ code: "scene_changed", sentence: "S.", fix: "F." }], unchecked: [] };
const VALUES = { project: "/p", surface: "breadboard", part: "LedRed5mm", pin: "A", hole: "16t.e", dry_run: true };

test("keepValues drops dry_run, adds seen, and is null with no fingerprint", () => {
  expect(keepValues(VALUES, FP)).toEqual({ project: "/p", surface: "breadboard", part: "LedRed5mm", pin: "A", hole: "16t.e", seen: FP });
  expect(keepValues(VALUES, null)).toBeNull();
  expect([fingerprintOf(PREVIEW), fingerprintOf(BASE), fingerprintOf(null)]).toEqual([FP, null, null]);
});

test("writeOutcome tells a kept move, a refused one and a failed run apart", () => {
  expect(writeOutcome({ ok: true, structured: WRITTEN, text: "" })).toEqual({ kind: "written", envelope: WRITTEN });
  expect(writeOutcome({ ok: true, structured: STALE, text: "" })).toEqual({ kind: "refused", words: "S. F.", code: "scene_changed" });
  expect(writeOutcome({ ok: false, refused: false, finding: "Words." })).toEqual({ kind: "failed", words: "Words." });
  expect(writeOutcome({ ok: false, refused: true, finding: null })).toEqual({ kind: "failed", words: null });
  expect(writeOutcome({ ok: true, structured: PREVIEW, text: "" })).toEqual({ kind: "failed", words: null }); // ok but nothing written
});

function drawer(runner: FakeOperationRunner) {
  const told: string[] = [];
  const refusals: string[] = [];
  const opens: string[] = [];
  const hosts: any[] = [];
  const row = { hidden: true, dataset: {} as Record<string, string> };
  const kept = { ownerDocument: { getElementById: () => null }, parentElement: row, dataset: {}, setAttribute: () => {} };
  const attrs: Record<string, string> = {};
  const keep: any = {
    hidden: false,
    attrs,
    dataset: { failed: "SHELL", toldRefused: "TOLD-R", toldFailed: "TOLD-F", busy: "BUSY" },
    textContent: "Keep this move",
    setAttribute: (k: string, v: string) => void (attrs[k] = v),
    removeAttribute: (k: string) => void delete attrs[k],
  };
  const strip: any = { hidden: true, textContent: "Preview: nothing is kept yet.", dataset: {} as Record<string, string>, tabIndex: 0, focused: 0, focus() { this.focused++; } };
  const note = { hidden: true };
  const d = new AppDrawer({
    doc: { getElementById: (id: string) => (id === "strip" ? strip : null) } as any,
    host: { runner, sink: { tell: (t: string) => void told.push(t) } },
    revalidator: { track: () => {}, untrack: () => {} },
    open: ((_s: any, _d: any, h: any, preview: any) => (hosts.push(h), opens.push(preview?.written ? "kept" : "move"), () => 1)) as any,
    refuse: (_doc: any, words: string) => void refusals.push(words),
    tell: () => {},
    afterDraw: () => {},
    kept: kept as any,
    keep,
    keepNote: note as any,
  });
  d.use({ project: "/p", part: "LedRed5mm", pin: "A", hole: "16t.e" });
  return { d, told, refusals, opens, keep, row, hosts, note, strip };
}

test("a press runs edit-layout once with the preview's values and seen; a kept move is drawn and Claude is told its tell once", async () => {
  const runner = new FakeOperationRunner({ "edit-layout": { ok: true, structured: WRITTEN, text: "" } });
  const { d, told, opens, keep, row } = drawer(runner);
  d.draw({ structuredContent: PREVIEW });
  expect(keep.hidden).toBe(false);
  await d.keep();
  expect(runner.calls).toEqual([{ op: "edit-layout", values: { project: "/p", part: "LedRed5mm", pin: "A", hole: "16t.e", seen: FP } }]);
  expect([opens, told.filter((t) => t !== "")]).toEqual([["move", "kept"], ["Kept LedRed5mm."]]);
  expect([row.hidden, keep.attrs]).toEqual([true, {}]);
});

test("a drop's own values are what Keep resends, not the tool input's", async () => {
  const runner = new FakeOperationRunner({ "edit-layout": { ok: true, structured: WRITTEN, text: "" } });
  const { d } = drawer(runner);
  d.draw({ structuredContent: PREVIEW }, false, { project: "/p", surface: "breadboard", part: "R1", pin: "1", hole: "5t.e" });
  await d.keep();
  expect(runner.calls[0].values).toEqual({ project: "/p", surface: "breadboard", part: "R1", pin: "1", hole: "5t.e", seen: FP });
});

test("a scene_changed refusal shows Python's words, hides Keep and tells Claude the shell's refused line", async () => {
  const runner = new FakeOperationRunner({ "edit-layout": { ok: true, structured: STALE, text: "" } });
  const { d, told, refusals, keep, strip } = drawer(runner);
  d.draw({ structuredContent: PREVIEW });
  await d.keep();
  // P1621: the words show in the strip once, never also in #words (no refuse call), and the strip says it is a refusal
  expect([refusals, told.at(-1), keep.hidden, keep.textContent, strip.textContent, strip.dataset.state, strip.hidden]).toEqual([[], "TOLD-R", true, "Keep this move", "S. F.", "refused", false]);
});

test("a failed run with a finding shows and tells it, and Keep stays; with none it shows the shell's words and tells the shell's failed line", async () => {
  const runner = new FakeOperationRunner({ "edit-layout": { ok: false, refused: false, finding: "Could not." } });
  const { d, told, refusals, keep, strip } = drawer(runner);
  d.draw({ structuredContent: PREVIEW });
  await d.keep();
  expect([refusals, told.at(-1), keep.hidden, strip.textContent, strip.dataset.state]).toEqual([[], "Could not.", false, "Could not.", "failed"]);
  const two = drawer(new FakeOperationRunner());
  two.d.draw({ structuredContent: PREVIEW });
  await two.d.keep();
  expect([two.refusals, two.told.filter((t) => t !== ""), two.keep.hidden, two.strip.textContent, two.strip.dataset.state]).toEqual([[], ["TOLD-F"], false, "SHELL", "failed"]);
});

test("a run that throws shows its message in the strip as a failure, never through refuse (P1621)", async () => {
  const runner = new FakeOperationRunner();
  runner.run = () => Promise.reject(new Error("The bridge broke."));
  const { d, refusals, strip } = drawer(runner);
  d.draw({ structuredContent: PREVIEW });
  await d.keep();
  expect([refusals, strip.textContent, strip.dataset.state]).toEqual([[], "The bridge broke.", "failed"]);
});

test("a second press while the run is out runs nothing, and the drag is busy until it ends", async () => {
  let release: (r: any) => void = () => {};
  const runner = new FakeOperationRunner();
  runner.run = (op, values) => (runner.calls.push({ op, values }), new Promise((r) => (release = r)));
  const { d, keep, hosts } = drawer(runner);
  d.draw({ structuredContent: PREVIEW });
  const drag = hosts[0].drag;
  expect(drag.busy()).toBe(false);
  const first = d.keep();
  const second = d.keep();
  expect([keep.attrs["aria-disabled"], keep.textContent, drag.busy(), runner.calls.length]).toEqual(["true", "BUSY", true, 1]);
  release({ ok: true, structured: WRITTEN, text: "" });
  await Promise.all([first, second]);
  expect([runner.calls.length, drag.busy()]).toEqual([1, false]);
});

test("a new draw while the run is out drops a refusal's drawing but not a kept move's", async () => {
  for (const [answer, shown] of [[STALE, 0], [WRITTEN, 1]] as const) {
    let release: (r: any) => void = () => {};
    const runner = new FakeOperationRunner();
    runner.run = () => new Promise((r) => (release = r));
    const { d, told, refusals, opens } = drawer(runner);
    d.draw({ structuredContent: PREVIEW });
    const pending = d.keep();
    d.draw({ structuredContent: PREVIEW });
    release({ ok: true, structured: answer, text: "" });
    await pending;
    expect([refusals.length, opens.filter((o) => o === "kept").length, told.filter((t) => t !== "").length]).toEqual([0, shown, shown]);
  }
});

test("Keep is hidden with no fingerprint, and the bar is hidden on show-layout, on a written edit and with no runner", () => {
  const off = new FakeOperationRunner();
  off.canRun = false;
  const bar = (runner: FakeOperationRunner, answer: any) => {
    const { d, row, keep, note } = drawer(runner);
    row.hidden = false;
    d.draw({ structuredContent: answer });
    return [!row.hidden, keep.hidden, note.hidden];
  };
  expect(bar(new FakeOperationRunner(), BASE)).toEqual([true, true, false]); // no fingerprint: Keep is hidden and the row says why
  expect(bar(new FakeOperationRunner(), PREVIEW)).toEqual([true, false, true]);
  expect([bar(new FakeOperationRunner(), SHOW)[0], bar(new FakeOperationRunner(), WRITTEN)[0], bar(off, PREVIEW)[0]]).toEqual([false, false, false]);
});

test("the App's runner with its list refuses undo before the bridge", async () => {
  const calls: string[] = [];
  const bridge = { hostCan: () => true, callTool: async (n: string) => (calls.push(n), { answered: false } as any) };
  const runner = new McpHostRunner(bridge, ["edit-layout-preview", "show-layout", "edit-layout"]);
  expect(await runner.run("undo-layout-edit", {})).toEqual({ ok: false, refused: true, finding: null });
  expect(calls).toEqual([]);
});

test("the strip takes the kept move's teal and the focus after a Keep; a refusal's words and the focus; a failure's words and the button keeps the focus", async () => {
  const kept = drawer(new FakeOperationRunner({ "edit-layout": { ok: true, structured: WRITTEN, text: "" } }));
  kept.d.draw({ structuredContent: PREVIEW });
  await kept.d.keep();
  expect([kept.strip.dataset.state, kept.strip.focused, kept.strip.tabIndex]).toEqual(["kept", 1, -1]);
  const refused = drawer(new FakeOperationRunner({ "edit-layout": { ok: true, structured: STALE, text: "" } }));
  refused.d.draw({ structuredContent: PREVIEW });
  await refused.d.keep();
  expect([refused.strip.dataset.state, refused.strip.textContent, refused.strip.hidden, refused.strip.focused]).toEqual(["refused", "S. F.", false, 1]);
  const failed = drawer(new FakeOperationRunner());
  failed.d.draw({ structuredContent: PREVIEW });
  await failed.d.keep();
  expect([failed.strip.dataset.state, failed.strip.textContent, failed.strip.focused, failed.keep.hidden, failed.keep.attrs]).toEqual(["failed", "SHELL", 0, false, {}]);
});

test("a new draw puts the strip back to its amber state", () => {
  const { d, strip } = drawer(new FakeOperationRunner());
  strip.dataset.state = "refused";
  d.draw({ structuredContent: PREVIEW });
  expect(strip.dataset.state).toBe("");
  d.draw({ structuredContent: WRITTEN });
  expect(strip.dataset.state).toBe("kept");
});

test("Keep does nothing before the host's tool input has a project, and sends the call once it has", async () => {
  const runner = new FakeOperationRunner({ "edit-layout": { ok: true, structured: WRITTEN, text: "" } });
  const { d } = drawer(runner);
  d.use({});
  d.draw({ structuredContent: PREVIEW });
  await d.keep();
  expect(runner.calls).toEqual([]);
  d.use({ project: "/p" });
  await d.keep();
  expect(runner.calls.length).toBe(1);
});

test("P1696: withRefusal puts the refusal's lines before the new preview's findings, and a null refusal leaves the preview as it is", () => {
  const view = { op: "pick", status: "ok", findings: "Held by x.", notes: [], truncated: null, data: [], steps: [] };
  expect(withRefusal(view, ["Not kept.", "Press Keep."])).toEqual({ ...view, refused: ["Not kept.", "Press Keep."] }); // the preview's own findings stay as they were
  expect(withRefusal({ ...view, findings: null }, ["Not kept."]).findings).toBeNull();
  expect(withRefusal({ ...view, status: "problems" }, ["Not kept.", "Press Keep."]).refused).toEqual(["Not kept."]); // R1: a preview with no Keep keeps the sentence only
  expect(withRefusal(view, null)).toBe(view);
  expect(STALE_CODES).toEqual(["changed_since_preview"]);
});

test("P1809: refusalLines is the first problem's sentence and fix, as Python wrote them, and null when there is none", () => {
  const found = (item: object) => ({ status: "problems", problems: [item], unchecked: [] });
  expect(refusalLines(found({ code: "changed_since_preview", sentence: "Not kept.", fix: "Press Keep." }))).toEqual(["Not kept.", "Press Keep."]);
  expect(refusalLines(found({ sentence: "Not kept." }))).toEqual(["Not kept."]);
  expect(refusalLines(found({ sentence: "Not kept.", fix: "" }))).toEqual(["Not kept."]);
  expect(refusalLines({ status: "problems", problems: [], unchecked: [{ sentence: "Not tried." }] })).toBeNull();
  expect(refusalLines(null)).toBeNull();
  expect(refusalLines("x")).toBeNull();
});
