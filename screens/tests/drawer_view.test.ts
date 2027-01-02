// story: story-find-a-part-in-the-drawer
// story: story-say-what-i-own
import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { Clock } from "../src/drag";
import { DrawerView, PREVIEW_MS, SEARCH_MS } from "../src/drawer_view";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";
import { MAKER_MODE } from "../src/maker_mode";
import { doc, El } from "./fake_dom";

// P1769: the store screen. Every fact and sentence is Python's (the `drawer` answer below has the keys of `ListDrawer`); the view keeps only its state.
const tools: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;
const WORDS: Record<string, string> = {
  refused: "The page could not reach spark: nothing ran.", busy: "Running…", keep: "Keep", cancel: "Cancel", home: "Home", homeDrawer: "Your drawer",
  needsInShelf: "On your shelf", needsInLibrary: "In the library", needsInCatalog: "In the catalog", needsNoPicture: "No picture for this part yet.",
  drawerPart: "Part", drawerHave: "You have", drawerKnown: "Spark knows it", drawerHeld: "Held by", drawerUnknown: "not known yet", drawerInNamed: "In {x}",
  drawerFree: "{free} free", drawerNoCount: "count not known", drawerChange: "Change", drawerLess: "One less", drawerMore: "One more", drawerMany: "many",
  drawerPreview: "Preview", drawerFind: "Find a part", drawerClear: "Clear the search", drawerYes: "Yes, I own it", drawerNo: "No",
  drawerFilterAll: "All", drawerFilterHeld: "Held", drawerFilterKnown: "Spark knows it", drawerFilterUnsure: "Maybe owned",
};
const done = (structured: Record<string, unknown>): RunResult => ({ ok: true, structured, text: "" });
const row = (entry: string, more: Record<string, unknown> = {}) => ({ entry, label: entry.toUpperCase(), count: 2, is: null, in: null, unsure: false, skip: null, holds: {}, free: 2, ...more });
const ROWS = [
  row("amp", { is: { part: "max98357a-dfr0954" }, in: "library", holds: { "p581-sound-joystick": 1 }, free: 1 }),
  row("probe", { is: { part: "sen0193-soil-moisture" }, in: "catalog" }),
  row("xiao", { is: { board: "xiao-esp32-c6" }, in: "irrigation", count: "many", free: "many" }),
  row("mp3", { unsure: true, count: 1, free: 1 }),
];
const COUNTS = { all: 4, held: 1, known: 3, unsure: 1, skipped: 0 };
const QUESTION = { entry: "mp3", sentence: "Do you own MP3? Your drawer says “maybe owned”.", yes: [{ entry: "mp3", unsure: false }], no: [{ entry: "mp3", count: 0, unsure: false }] };
const drawerOf = (entries = ROWS, more: Record<string, unknown> = {}) =>
  ({ op: "drawer", status: "ok", data: { entries, counts: COUNTS, summary: "4 parts you own. Spark knows 3 of them, and 1 is held by your projects.", question: QUESTION, ...more }, next: [], truncated: null });
const changed = (written: boolean) => done({ op: "drawer-set", status: "ok", data: { changes: [{ entry: "amp", holds: { "p581-sound-joystick": 1 }, free: 2,
  says: written ? "Kept. AMP: you have 3." : "AMP: 2 → 3. p581-sound-joystick holds 1, so 2 will be free. Everything else stays." }], written }, next: [] });

class ScriptRunner implements OperationRunner {
  calls: Array<{ op: string; values: Record<string, unknown> }> = [];
  constructor(private script: (op: string, values: Record<string, unknown>, n: number) => RunResult) {}
  available = () => true;
  onChanged = () => {};
  async run(op: string, values: Record<string, unknown>): Promise<RunResult> {
    this.calls.push({ op, values });
    return this.script(op, values, this.calls.filter((c) => c.op === op).length);
  }
  of = (op: string) => this.calls.filter((c) => c.op === op);
}
const usual = (op: string): RunResult =>
  op === "drawer" ? done(drawerOf()) : op === "drawer-set-preview" ? changed(false) : op === "drawer-set" ? changed(true) : done({ op, status: "problems", data: {}, problems: [{ subject: null, sentence: "no picture" }] });

// A clock whose timers run when the test says (drag.ts's `Clock`).
class FakeClock implements Clock {
  timers = new Map<number, () => void>();
  pauses: number[] = []; // the ms of each timer set
  private n = 0;
  set(fn: () => void, ms: number): unknown { this.pauses.push(ms); this.timers.set(++this.n, fn); return this.n; }
  clear(handle: unknown): void { this.timers.delete(handle as number); }
  runAll(): void { const due = [...this.timers.values()]; this.timers.clear(); due.forEach((fn) => fn()); }
}

// The journey's screen with this view, made as app.ts makes it: one factory of ToolScreens, the root holding the shell's words.
function page(script: (op: string, values: Record<string, unknown>, n: number) => RunResult = usual) {
  const runner = new ScriptRunner(script);
  const clock = new FakeClock();
  const root = new El("section");
  root.attached = true;
  root.dataset = { ...WORDS };
  const views: Record<string, ToolView> = {};
  const screenFor = (render: () => void) => new ToolScreen({ runner, tools, views, mode: MAKER_MODE, draw: () => {}, refused: WORDS.refused, render });
  const view = new DrawerView((render) => screenFor(render), clock);
  views.drawer = view;
  const screen: ToolScreen = screenFor(() => screen.state && view.paint(doc, root as unknown as HTMLElement, screen.state, screen, tools));
  const repaint = () => view.paint(doc, root as unknown as HTMLElement, screen.state!, screen, tools);
  return { runner, view, screen, root, clock, repaint };
}
const settle = async (n = 40) => { for (let i = 0; i < n; i++) await Promise.resolve(); };
const texts = (root: El) => root.all().map((e) => e.textContent);
const buttonOf = (root: El, focus: string) => root.all().find((e) => e.name === "button" && e.dataset.focus === focus)!;

test("the rows and the chips come from the drawer's answer: each row's label, key, count, pill and holds, each chip with Python's count", async () => {
  const p = page();
  p.screen.open("drawer", true);
  await settle();
  const rows = p.root.all().filter((e) => e.name === "tr").slice(1);
  expect(rows.length).toBe(4);
  expect(rows[0].children.map((td) => td.all().map((e) => e.textContent).filter(Boolean))).toEqual([
    ["No picture for this part yet.", "AMP", "amp"], ["2", "Change"], ["In the library"], ["p581-sound-joystick 1", "1 free"]]);
  expect(rows[0].attrs.get("title")).toBe("max98357a-dfr0954"); // the record id on hover
  expect(p.root.find("chip").map((c) => c.children.map((x) => x.textContent))).toEqual([["All", "4"], ["Held", "1"], ["Spark knows it", "3"], ["Maybe owned", "1"]]);
  expect(p.root.find("drawer-summary")[0].textContent).toBe("4 parts you own. Spark knows 3 of them, and 1 is held by your projects.");
  expect(texts(p.root).some((t) => t.includes("{"))).toBe(false);
});

test("P1964: the count, known and held cells carry their column's name, for the phone's cards with no header row", async () => {
  const p = page();
  p.screen.open("drawer", true);
  await settle();
  const heads = p.root.all().filter((e) => e.name === "th").map((e) => e.textContent);
  expect(p.root.find("drawer-have")[0].attrs.get("data-label")).toBe(heads[1]);
  expect(p.root.find("drawer-held")[0].attrs.get("data-label")).toBe(heads[3]);
  expect(p.root.find("drawer-known")[0].attrs.get("data-label")).toBe(heads[2]);
});

test("the pill says the catalog's word and a project's name, and a row spark does not know gets no picture slot", async () => {
  const p = page();
  p.screen.open("drawer", true);
  await settle();
  const rows = p.root.all().filter((e) => e.name === "tr").slice(1);
  expect(rows.map((r) => r.find("drawer-known")[0].all().map((e) => e.textContent).filter(Boolean)[0])).toEqual(["In the library", "In the catalog", "In irrigation", "not known yet"]);
  expect(rows.map((r) => r.find("picture").length)).toEqual([1, 1, 1, 0]);
  expect(p.runner.of("make-picture").map((c) => c.values.part_id)).toEqual(["max98357a-dfr0954", "sen0193-soil-moisture", "xiao-esp32-c6"]);
});

test("a chip opens the drawer with its filter, and a search with the words, after a pause or at once on Enter", async () => {
  const p = page();
  p.screen.open("drawer", true);
  await settle();
  buttonOf(p.root, "chip:held").click();
  await settle();
  expect(p.runner.of("drawer").at(-1)!.values).toEqual({ search: "", filter_by: "held" });
  const input = p.root.all().find((e) => e.dataset.focus === "search")! as El & { value: string };
  input.value = "beetle";
  input.listeners.input.forEach((f) => f());
  expect([p.runner.of("drawer").length, p.clock.pauses.at(-1)]).toEqual([2, SEARCH_MS]); // nothing before the pause
  p.clock.runAll();
  await settle();
  expect(p.runner.of("drawer").at(-1)!.values).toEqual({ search: "beetle", filter_by: "held" });
  const box = p.root.all().find((e) => e.name === "form")!;
  (box.all().find((e) => e.dataset.focus === "search")! as El & { value: string }).value = "c6";
  box.listeners.submit.forEach((f) => f());
  await settle();
  expect(p.runner.of("drawer").at(-1)!.values).toEqual({ search: "c6", filter_by: "held" });
});

test("the home's open starts afresh: no search and the All filter", async () => {
  const p = page();
  p.view.search = "old";
  p.view.filterBy = "held";
  p.screen.open("drawer", true);
  await settle();
  expect([p.view.search, p.view.filterBy, p.runner.of("drawer")[0].values]).toEqual(["", "all", {}]);
});

test("\"0 free\" is drawn neutral, any other free count green (Python's free, the review of PR #2534)", async () => {
  const p = page((op) => (op === "drawer" ? done(drawerOf([row("a", { holds: { x: 2 }, free: 0 }), row("b", { holds: { x: 1 }, free: 1 })])) : usual(op)));
  p.screen.open("drawer", true);
  await settle();
  expect(p.root.find("free").map((e) => [e.textContent, e.className])).toEqual([["0 free", "free none"], ["1 free", "free"]]);
});

test("a held part with none left shows Python's words on its row, and a row without them shows none (P1869)", async () => {
  const p = page((op) => (op === "drawer" ? done(drawerOf([row("a", { count: 0, holds: { x: 2 }, free: 0, none_left: "none left, held by x" }), row("b", { holds: { x: 1 }, free: 1 })])) : usual(op)));
  p.screen.open("drawer", true);
  await settle();
  expect(p.root.find("none-left").map((e) => e.textContent)).toEqual(["none left, held by x"]);
});

test("Change, then Preview, runs drawer-set-preview with the entry and the new count, and the bar shows Python's sentence with Keep", async () => {
  const p = page();
  p.screen.open("drawer", true);
  await settle();
  buttonOf(p.root, "change:amp").click();
  buttonOf(p.root, "more").click();
  buttonOf(p.root, "preview").click();
  await settle();
  expect(p.runner.of("drawer-set-preview").map((c) => c.values)).toEqual([{ items: [{ entry: "amp", count: 3 }] }]);
  const bar = p.root.find("drawer-preview")[0];
  expect(bar.all().map((e) => e.textContent).filter(Boolean)).toEqual(["AMP: 2 → 3. p581-sound-joystick holds 1, so 2 will be free. Everything else stays.", "Keep", "Cancel"]);
});

test("when the preview bar opens, the focus moves to Keep once, and the row in change is marked (the Chrome look of PR #2534)", async () => {
  const p = page();
  p.screen.open("drawer", true);
  await settle();
  buttonOf(p.root, "change:amp").click();
  expect(p.root.all().filter((e) => e.name === "tr" && e.has("editing")).length).toBe(1);
  buttonOf(p.root, "preview").click();
  await settle();
  expect(buttonOf(p.root, "keep").focused).toBe(1);
  p.repaint();
  expect(buttonOf(p.root, "keep").focused).toBe(0); // a repaint does not take the focus again
});

test("a pause after a count change runs the preview once, with the last count", async () => {
  const p = page();
  p.screen.open("drawer", true);
  await settle();
  p.view.change("amp");
  p.view.setDraft(3);
  p.view.setDraft(5);
  p.view.setDraft("many");
  expect([p.runner.of("drawer-set-preview").length, p.clock.pauses.at(-1)]).toEqual([0, PREVIEW_MS]);
  p.clock.runAll();
  await settle();
  expect(p.runner.of("drawer-set-preview").map((c) => c.values)).toEqual([{ items: [{ entry: "amp", count: "many" }] }]);
  p.clock.runAll();
  await settle();
  expect(p.runner.of("drawer-set-preview").length).toBe(1);
});

test("Keep runs drawer-set with the preview's items, opens the drawer again with the same search and filter, and shows the kept line", async () => {
  const p = page();
  p.view.show(p.screen, "amp", "held");
  await settle();
  p.view.change("amp");
  p.view.setDraft(3);
  await p.view.preview();
  await settle();
  buttonOf(p.root, "keep").click();
  await settle();
  expect(p.runner.of("drawer-set").map((c) => c.values)).toEqual([{ items: [{ entry: "amp", count: 3 }], seen: "", yes_to: "drawer-set" }]);
  expect(p.runner.of("drawer").map((c) => c.values)).toEqual([{ search: "amp", filter_by: "held" }, { search: "amp", filter_by: "held" }]);
  expect([p.view.changeFlow, p.view.editing, p.root.find("drawer-kept")[0]?.textContent]).toEqual([null, null, "Kept. AMP: you have 3."]);
});

test("P1809: a Keep refused as changed since the preview shows the strip in the bar above the new preview, with Keep", async () => {
  const sentence = "Not kept. Your drawer changed since this preview, so nothing was written.";
  const fix = "The new preview is below. Press Keep to write it.";
  const p = page((op) => (op === "drawer-set" ? done({ op, status: "problems", data: null, problems: [{ code: "changed_since_preview", sentence, fix }], unchecked: [] }) : usual(op)));
  p.view.show(p.screen, "amp", "held");
  await settle();
  p.view.change("amp");
  p.view.setDraft(3);
  await p.view.preview();
  await settle();
  buttonOf(p.root, "keep").click();
  await settle();
  expect(p.runner.of("drawer-set-preview").length).toBe(2);
  const bar = p.root.find("drawer-preview")[0];
  const strips = bar.find("refusal-strip");
  expect([strips.length, strips[0].has("problems"), strips[0].children.map((c) => c.textContent)]).toEqual([1, true, [sentence]]);
  expect(bar.children[1].className).toBe("refusal-fix");
  expect(bar.children[1].textContent).toBe(fix);
  expect(bar.children[0]).toBe(strips[0]); // first in the bar, above the new preview
  expect(bar.all().some((e) => e.dataset.focus === "keep")).toBe(true);
});

test("a refused preview keeps Keep off and Cancel on, with Python's words", async () => {
  const p = page((op) => op === "drawer-set-preview"
    ? done({ op, status: "problems", data: { changes: [], written: false }, problems: [{ subject: "amp", sentence: "a count is whole pieces" }], next: [] }) : usual(op));
  p.screen.open("drawer", true);
  await settle();
  await p.view.preview([{ entry: "amp", count: -1 }]);
  await settle();
  const bar = p.root.find("drawer-preview")[0];
  expect(bar.all().some((e) => e.dataset.focus === "keep")).toBe(false);
  expect(buttonOf(p.root, "cancel").disabled).toBe(false);
  expect(bar.find("findings")[0].textContent).toContain("a count is whole pieces");
});

test("No shows once Python gives its items (count 0 and not unsure, the PO's option A), and previews them", async () => {
  const no = [{ entry: "mp3", count: 0, unsure: false }];
  const p = page((op) => (op === "drawer" ? done(drawerOf(ROWS, { question: { ...QUESTION, no } })) : usual(op)));
  p.screen.open("drawer", true);
  await settle();
  buttonOf(p.root, "no").click();
  await settle();
  expect(p.runner.of("drawer-set-preview").map((c) => c.values)).toEqual([{ items: no }]);
});

test("loading: the shell's busy words while page 1 loads, and the rows so far while the rest load, by Python's truncated", async () => {
  let release: () => void = () => {};
  const later = new Promise<void>((resolve) => (release = resolve));
  const p = page((op, values) => op !== "drawer" ? usual(op)
    : values.start === undefined ? done({ ...drawerOf(ROWS.slice(0, 2)), truncated: { shown: 2, total: 4 } }) : done({ ...drawerOf(ROWS.slice(2)), truncated: { shown: 2, total: 4 } }));
  const run = p.runner.run.bind(p.runner);
  p.runner.run = async (op, values) => { if (values.start === 2) await later; return run(op, values); };
  p.screen.open("drawer", true);
  expect(p.root.find("status")[0]?.textContent).toBe("Running…");
  await settle();
  expect([p.view.rows.length, p.root.find("status").length]).toEqual([2, 1]);
  release();
  await settle();
  expect(p.view.rows.map((r) => r.entry)).toEqual(["amp", "probe", "xiao", "mp3"]);
  expect(p.runner.of("drawer").map((c) => c.values)).toEqual([{}, { search: "", filter_by: "all", start: 2 }]);
  expect(p.root.find("status").length).toBe(0);
});

test("an empty drawer shows Python's sentence and no chips, no search and no rows", async () => {
  const p = page((op) => op === "drawer" ? done(drawerOf([], { counts: { all: 0, held: 0, known: 0, unsure: 0, skipped: 0 }, summary: "Your drawer is empty.", question: null })) : usual(op));
  p.screen.open("drawer", true);
  await settle();
  expect(p.root.find("drawer-summary")[0].textContent).toBe("Your drawer is empty.");
  expect([p.root.find("chip").length, p.root.all().some((e) => e.name === "input" || e.name === "table")]).toEqual([0, false]);
});

test("no match: Python's sentence and Clear the search, which opens the drawer with no search", async () => {
  const p = page((op, values) => op === "drawer" && values.search === "x"
    ? done(drawerOf([], { counts: { all: 0, held: 0, known: 0, unsure: 0, skipped: 0 }, summary: "No part matches “x”." })) : usual(op));
  p.view.show(p.screen, "x");
  await settle();
  expect(p.root.find("drawer-summary")[0].textContent).toBe("No part matches “x”.");
  buttonOf(p.root, "clear").click();
  await settle();
  expect(p.runner.of("drawer").at(-1)!.values).toEqual({ search: "", filter_by: "all" });
  expect(p.view.rows.length).toBe(4);
});

test("spark not reached: the screen's refusal, the last rows greyed, and every button off", async () => {
  let reached = true;
  const p = page((op) => (reached ? usual(op) : { ok: false, refused: true, finding: null }));
  p.screen.open("drawer", true);
  await settle();
  reached = false;
  buttonOf(p.root, "chip:held").click();
  await settle();
  expect(p.root.find("refusal")[0].textContent).toBe(WORDS.refused);
  expect(p.root.all().find((e) => e.name === "table")!.has("stale")).toBe(true);
  expect(p.root.all().filter((e) => e.name === "button" && !("home" in e.dataset)).every((b) => b.disabled)).toBe(true);
});

test("Yes previews the question's yes items, Keep writes them, and the drawer asks about the next maybe-owned entry, or no more", async () => {
  const next = { ...QUESTION, entry: "other", sentence: "Do you own OTHER? Your drawer says “maybe owned”.", yes: [{ entry: "other", unsure: false }] };
  const p = page((op, _v, n) => op === "drawer" ? done(drawerOf(ROWS, { question: n === 1 ? QUESTION : n === 2 ? next : null })) : usual(op));
  p.screen.open("drawer", true);
  await settle();
  buttonOf(p.root, "yes").click();
  await settle();
  expect(p.runner.of("drawer-set-preview").map((c) => c.values)).toEqual([{ items: QUESTION.yes }]);
  buttonOf(p.root, "keep").click();
  await settle();
  expect(p.runner.of("drawer-set").map((c) => c.values)).toEqual([{ items: QUESTION.yes, seen: "", yes_to: "drawer-set" }]);
  expect(p.root.find("question")[0].all()[1].textContent).toBe(next.sentence);
  await p.view.preview(next.yes);
  await settle();
  await p.view.keep(p.screen);
  await settle();
  expect(p.root.find("question").length).toBe(0);
});
