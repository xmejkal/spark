// story: story-build-the-design
import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { BuildView, type Timers } from "../src/build_view";
import { stageClass } from "../src/view_parts";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";
import { MAKER_MODE } from "../src/maker_mode";

const tools: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;

// A fake element with what paintScreen and BuildView use; `isConnected` follows the parent links up to an attached root.
class El {
  children: El[] = [];
  parent: El | null = null;
  attached = false;
  attrs = new Map<string, string>();
  dataset: Record<string, string | undefined> = {};
  listeners: Record<string, Array<() => void>> = {};
  className = "";
  textContent = "";
  disabled = false;
  constructor(public name: string) {}
  get isConnected(): boolean {
    return this.attached || (this.parent?.isConnected ?? false);
  }
  setAttribute(k: string, v: string) { this.attrs.set(k, v); }
  append(...c: Array<El | string>) { for (const x of c) { if (typeof x === "string") this.textContent += x; else { x.parent = this; this.children.push(x); } } }
  replaceChildren(...c: El[]) { this.children.forEach((x) => (x.parent = null)); this.children = []; this.append(...c); }
  addEventListener(n: string, f: () => void) { (this.listeners[n] ??= []).push(f); }
  click() { this.listeners.click?.forEach((f) => f()); }
  all(): El[] { return [this, ...this.children.flatMap((c) => c.all())]; }
  remove() { if (this.parent) this.parent.children = this.parent.children.filter((x) => x !== this); this.parent = null; }
  has(cls: string) { return this.className.split(" ").includes(cls); }
  find(cls: string): El[] { return this.all().filter((e) => e.has(cls)); }
}
const doc = { createElement: (n: string) => new El(n) } as unknown as Document;

// Timers a test drives: `tick()` runs the interval once, `at` is the clock.
class FakeTimers implements Timers {
  fn: (() => void) | null = null;
  at = 0;
  started = 0;
  every(fn: () => void) { this.fn = fn; this.started++; return 1; }
  stop() { this.fn = null; }
  now() { return this.at; }
  tick() { this.fn?.(); }
}

const WORDS = { refused: "Not passed on.", buildStopped: "Stopped.", buildWorking: "Building {seconds} s", buildBuilt: "Built", buildFailed: "Build failed", buildRun: "Build", yes: "Yes, run it", buildAgain: "Again", buildCameBack: "A build is running. This page came back to it: it started at {time} ({zone}), {n} s ago.", buildLastEnded: "The last build ended at {time} ({zone}). spark keeps it only until it restarts.", buildBoard: "Board", cancel: "Cancel", yesSays: "{effects}: {project}" };
const ok = (data: Record<string, unknown>, more: Record<string, unknown> = {}): RunResult => ({ ok: true, structured: { op: "build-board", status: "ok", data, next: [], ...more }, text: "" });

class Gate implements OperationRunner {
  calls: string[] = [];
  waiting: Array<(r: RunResult) => void> = [];
  constructor(private answer: (op: string) => RunResult | Promise<RunResult> | "wait") {}
  available = () => true;
  onChanged = () => {};
  async run(op: string): Promise<RunResult> {
    this.calls.push(op);
    const said = this.answer(op);
    return said === "wait" ? new Promise<RunResult>((r) => this.waiting.push(r)) : said;
  }
}

function page(answer: ConstructorParameters<typeof Gate>[0], maker = false, progress: (() => Promise<unknown>) | null = null) {
  const runner = new Gate(answer);
  const timers = new FakeTimers();
  const view = new BuildView(timers, progress);
  const root = new El("section");
  root.attached = true;
  root.dataset = { ...WORDS };
  const views: Record<string, ToolView> = { "build-board": view };
  const screen: ToolScreen = new ToolScreen({ runner, tools, render: (state) => screen.viewFor(state.tool.name).paint(doc, root as unknown as HTMLElement, state, screen, tools), views, draw: () => {}, refused: WORDS.refused, mode: maker ? MAKER_MODE : undefined });
  return { runner, timers, view, root, screen };
}
const settle = async (n = 20) => { for (let i = 0; i < n; i++) await Promise.resolve(); };
const ready = async (p: ReturnType<typeof page>) => { p.screen.open("build-board"); await p.screen.submit({}); };

const STAGES = [
  { name: "requirements", status: "ok", detail: "the file holds a board" },
  { name: "simulation", status: "skipped", detail: "no wokwi token", code: "no_token" },
  { name: "build", status: "could-not-run", detail: "tsci stopped", code: "stage_crashed" },
];
const KEPT = [
  { file: "/p/dist/board.json", did: "wrote", why: "the board" },
  { file: "/p/breadboard.svg", did: "not written", why: "no drawing", code: "not_drawn_yet" },
  { file: "/p/sheet.md", did: "changed", why: "R1 moved", code: "part_moved" },
];
const answer = (status = "ok", stages: unknown[] = STAGES, kept: unknown[] = KEPT) => ok({ stages, kept }, { status });

test("every chip comes from the answer, in its order, and the page adds none", async () => {
  const p = page(() => answer());
  await ready(p);
  await p.screen.yes();
  expect(p.root.find("chip").map((c) => c.children[0].textContent)).toEqual(["requirements", "simulation", "build"]);
  expect(p.root.find("chip")[0].children[1].textContent).toBe("the file holds a board");
});

test("a skipped chip is no done chip, and a could-not-run chip is failed with its status and code", async () => {
  const p = page(() => answer());
  await ready(p);
  await p.screen.yes();
  const [done, skipped, failed] = p.root.find("chip");
  expect([done.has("done"), skipped.has("done"), skipped.has("skipped"), failed.has("failed"), failed.has("done")]).toEqual([true, false, true, true, false]);
  expect(failed.children.map((c) => c.textContent)).toEqual(["build", "tsci stopped", "could-not-run", "stage_crashed"]);
  expect(failed.dataset.stageStatus).toBe("could-not-run");
  expect([stageClass("ok"), stageClass("skipped"), stageClass("problems")]).toEqual(["done", "skipped", "failed"]);
});

test("a status that is not ok paints Python's findings and notes", async () => {
  const p = page(() => ok({ stages: STAGES }, { status: "problems", problems: [{ sentence: "part_unusable: x" }], notes: [{ sentence: "a note" }] }));
  await ready(p);
  await p.screen.yes();
  expect(p.root.find("findings")[0].textContent).toBe("part_unusable: x");
  expect(p.root.find("notes")[0].children[0].textContent).toBe("a note");
});

test("the working state shows the label with the seconds, and the same state has no Build to press", async () => {
  const p = page(() => "wait");
  await ready(p);
  void p.screen.yes();
  await settle();
  expect(p.root.find("working")[0].textContent).toBe("Building  s"); // the label's two pieces around the seconds span
  expect(p.root.find("working")[0].children[0].textContent).toBe("0");
  p.timers.at = 41500;
  p.timers.tick();
  expect(p.root.find("working")[0].children[0].textContent).toBe("41");
  const [run] = p.root.find("build-run");
  expect(run.disabled).toBe(true);
  expect(p.root.find("bar").length).toBe(1);
});

test("the timer stops after the answer, after an open of another tool, and on a tick once its span is gone", async () => {
  const p = page(() => "wait");
  await ready(p);
  const built = p.screen.yes();
  await settle();
  expect(p.timers.fn).not.toBeNull();
  p.runner.waiting[0](answer());
  await built;
  expect(p.timers.fn).toBeNull();

  const q = page(() => "wait");
  await ready(q);
  void q.screen.yes();
  await settle();
  q.screen.open("show-flow"); // the screen is no longer busy and no longer this tool's: the next tick clears the interval
  q.timers.tick();
  expect(q.timers.fn).toBeNull();

  const r = page(() => "wait");
  await ready(r);
  void r.screen.yes();
  await settle();
  r.root.attached = false; // the span is gone from the page: the tick stops, though the screen is busy
  r.root.replaceChildren();
  r.timers.tick();
  expect(r.timers.fn).toBeNull();
});

test("a call the host did not pass on, after the working state, shows the stopped label and ends the timer", async () => {
  const p = page(() => ({ ok: false, refused: true, finding: null }));
  await ready(p);
  await p.screen.yes();
  expect(p.root.find("refusal")[0].textContent).toBe("Stopped.");
  expect(p.timers.fn).toBeNull();
});

test("a runner that throws ends busy with the stopped label too", async () => {
  const p = page(() => { throw new Error("boom"); });
  await ready(p);
  await p.screen.yes();
  expect(p.screen.state?.stage).toBe("answer");
  expect(p.root.find("refusal")[0].textContent).toBe("Stopped.");
  expect(p.timers.fn).toBeNull();
});

test("a refusal with Python's words (write_running) keeps them, not the stopped label", async () => {
  const p = page(() => ({ ok: false, refused: false, finding: "build-board: another run is still running" }));
  await ready(p);
  await p.screen.yes();
  expect(p.root.find("refusal")[0].textContent).toBe("build-board: another run is still running");
});

test("each kept entry is a row by its did and its file name, a not-written one in its own style, a changed one by its code", async () => {
  const p = page(() => answer());
  await ready(p);
  await p.screen.yes();
  const rows = p.root.find("kept-row");
  expect(rows.map((r) => r.children.map((c) => c.textContent))).toEqual([["wrote", "board.json", "the board"], ["not written", "breadboard.svg", "no drawing"], ["changed", "sheet.md", "R1 moved"]]);
  expect([rows[1].has("not-written"), rows[1].has("code-not_drawn_yet"), rows[2].has("code-part_moved")]).toEqual([true, true, true]);
});

test("the Build button is ready on the form and the yes stage, disabled when busy, and Build again after an answer", async () => {
  const p = page(() => "wait");
  p.screen.open("build-board");
  expect(p.root.find("build-run").length).toBe(1);
  await p.screen.submit({});
  expect(p.screen.state?.stage).toBe("yes");
  expect(p.root.find("yes-says").length).toBe(1);
  expect(p.root.find("build-run")[0].disabled).toBe(false);
  const built = p.screen.yes();
  await settle();
  expect(p.root.find("build-run")[0].disabled).toBe(true);
  p.runner.waiting[0](answer());
  await built;
  expect(p.root.find("build-run").length).toBe(0);
  expect(p.root.find("build-again").length).toBe(1);
});

test("P1852: a press that opens the build while it runs shows the disabled Build and no yes words", async () => {
  const p = page(() => "wait");
  await ready(p);
  const built = p.screen.yes();
  await settle();
  p.screen.open("show-flow");
  p.screen.open("build-board", true);
  await settle();
  expect([p.root.find("yes-says").length, p.root.find("build-run")[0].disabled, p.root.find("build-cancel").length]).toEqual([0, true, 0]);
  p.runner.waiting[0](answer());
  await built;
});

test("Build again ends on the yes stage with no field asked for", async () => {
  const p = page(() => answer());
  await ready(p);
  await p.screen.yes();
  p.root.find("build-again")[0].click();
  await settle();
  expect(p.screen.state?.stage).toBe("yes");
  expect(p.runner.calls).toEqual(["build-board"]);
});

test("The board shows only on an ok answer with show-layout listed, and it opens and runs show-layout", async () => {
  const bad = page(() => answer("problems"));
  await ready(bad);
  await bad.screen.yes();
  expect(bad.root.find("build-board").length).toBe(0);

  const good = page((op) => (op === "show-layout" ? ok({}, {}) : answer()));
  await ready(good);
  await good.screen.yes();
  good.root.find("build-board")[0].click();
  await settle();
  expect(good.screen.state?.tool.name).toBe("show-layout");
  expect(good.runner.calls).toEqual(["build-board", "show-layout"]);
});

test("away and back mid-build: the working chip and its seconds are there, and the answer lands in the view", async () => {
  const p = page((op) => (op === "build-board" ? "wait" : ok({})));
  await ready(p);
  void p.screen.yes();
  await settle();
  p.timers.at = 5000;
  p.screen.open("show-flow");
  await settle();
  p.screen.open("build-board"); // a fresh screen, the build still out
  await settle();
  expect(p.root.find("working").length).toBe(1);
  p.timers.at = 9000;
  p.timers.tick();
  expect(p.root.find("working")[0].children[0].textContent).toBe("9");
  expect(p.root.find("build-run")[0].disabled).toBe(true);
  p.runner.waiting[0](answer()); // the answer lands for the screen that has moved on: the view still gets it
  await settle();
  expect(p.root.find("chip").map((c) => c.children[0].textContent)).toEqual(["requirements", "simulation", "build"]);
  expect(p.root.find("kept-row").length).toBe(3);
  expect(p.timers.fn).toBeNull();
});

test("away and back after the build: the stages and the kept rows are drawn again, with Build again", async () => {
  const p = page((op) => (op === "build-board" ? answer() : ok({})));
  await ready(p);
  await p.screen.yes();
  p.screen.open("show-flow");
  await settle();
  p.screen.open("build-board");
  await settle();
  expect(p.root.find("chip").length).toBe(3);
  expect(p.root.find("kept-row").length).toBe(3);
  expect(p.root.find("build-again").length).toBe(1);
  p.root.find("build-again")[0].click(); // and a second build starts from the yes card, not from the old answer
  await settle();
  expect([p.screen.state?.stage, p.root.find("yes-says").length, p.root.find("chip").length]).toEqual(["yes", 1, 0]);
});

test("after a write_running refusal Build again is disabled and says it waits", async () => {
  const p = page(() => ({ ok: false, refused: false, finding: "build-board: another run is still running", code: "write_running" }));
  p.root.dataset.buildWaiting = "Wait for the other build.";
  await ready(p);
  await p.screen.yes();
  const [again] = p.root.find("build-again");
  expect([again.disabled, again.textContent]).toEqual([true, "Wait for the other build."]);
  expect(p.root.find("refusal")[0].textContent).toBe("build-board: another run is still running");
});

test("the stage strip comes before the data rows, which hold neither stages nor kept; and no gap above a yes card", async () => {
  const p = page(() => ok({ check: "spine", stages: STAGES, kept: KEPT }, { status: "ok" }));
  p.screen.open("build-board");
  await p.screen.submit({});
  expect(p.root.find("build-strip").length).toBe(0); // the yes card has no reserved strip above it
  await p.screen.yes();
  const names = p.root.children.map((c) => c.className);
  expect(names.indexOf("build-strip")).toBeGreaterThan(-1);
  expect(names.indexOf("build-strip")).toBeLessThan(names.indexOf("data"));
  expect(p.root.find("data")[0].children.map((c) => c.textContent)).toEqual(["check", "spine"]);
  expect(names.indexOf("build-board")).toBeLessThan(names.indexOf("build-again")); // the board leads
});

test("nothing is set by innerHTML", () => {
  expect(readFileSync(join(import.meta.dir, "..", "src", "build_view.ts"), "utf8")).not.toContain("innerHTML");
});

// P1732 A3: what the board record lacks and the needs left off the board are drawn in Python's words in both modes, never as a raw row.
const FACTS = [{ subject: "led", code: "no_current", sentence: "The LED's forward current is not in its record.", fix: "Ask Claude to add it." },
  { code: "no_pins", sentence: "The board's pin list is missing.", fix: "Ask Claude for the board record." }];
const UNSERVED = [{ need: "soil", why: "no pick", picks: [] }];
const LEFT_OFF = ["soil (no pick)"]; // the CLI's sentence, which Python sends beside `unserved`
for (const maker of [false, true]) {
  test(`missing facts and unserved needs stand in words (${maker ? "maker" : "developer"} mode)`, async () => {
    const p = page(() => ok({ check: "spine", status: "ok", stages: STAGES, missing_facts: FACTS, unserved: UNSERVED, left_off: LEFT_OFF }), maker);
    await ready(p);
    await p.screen.yes();
    expect(p.root.find("missing-facts")[0].children.map((li) => li.textContent)).toEqual([
      (maker ? "" : "led ") + "The LED's forward current is not in its record. Ask Claude to add it.", "The board's pin list is missing. Ask Claude for the board record."]); // the subject key is the developer mode's
    expect(p.root.find("unserved-rows")[0].children.map((li) => li.textContent)).toEqual(LEFT_OFF);
    const keys = p.root.all().filter((e) => e.name === "dt").map((e) => e.textContent);
    expect(keys.includes("missing_facts") || keys.includes("unserved") || keys.includes("left_off")).toBe(false);
    expect(keys).toEqual(maker ? [] : ["check", "status"]); // only the developer mode keeps the other raw rows
  });
}

// P1700 PR 2: the stages tick live. A fake `/progress` whose each call waits for the test to answer it.
class Progress {
  asked: Array<(said: unknown) => void> = [];
  rejects: Array<(e: Error) => void> = [];
  get calls() { return this.asked.length; }
  call = () => new Promise<unknown>((resolve, reject) => { this.asked.push(resolve); this.rejects.push(reject); });
  say(n: number, state: string, stages: unknown[]) { this.asked[n]({ state, stages }); }
}
const seven = (status: (name: string) => string) => ["requirements", "board", "parts", "schematic", "footprint", "build", "simulation"].map((name) => ({ name, status: status(name) }));
const chipsOf = (p: ReturnType<typeof page>) => p.root.find("stages").flatMap((ul) => ul.children).filter((c) => c.dataset.stageStatus !== undefined).map((c) => [c.children[0].textContent, c.dataset.stageStatus, c.className]);

test("on a press the 7 chips of spark/stages are drawn in the working strip and /progress is asked at once", async () => {
  const progress = new Progress();
  const p = page(() => "wait", false, progress.call);
  await ready(p);
  void p.screen.yes();
  await settle();
  expect(chipsOf(p).map((c) => [c[0], c[1]])).toEqual(seven(() => "not tried").map((r) => [r.name, "not tried"]));
  expect(progress.calls).toBe(1);
});

test("a tick polls and a running answer redraws the chips in place, with the words of Python", async () => {
  const progress = new Progress();
  const p = page(() => "wait", false, progress.call);
  await ready(p);
  void p.screen.yes();
  await settle();
  const strip = p.root.find("build-strip")[0];
  progress.say(0, "running", seven((n) => (["requirements", "board", "parts"].includes(n) ? "ok" : n === "schematic" ? "running" : "not tried")));
  await settle();
  p.timers.tick();
  expect(progress.calls).toBe(2);
  expect(p.root.find("build-strip")[0]).toBe(strip);
  expect(chipsOf(p).map((c) => c[1])).toEqual(["ok", "ok", "ok", "running", "not tried", "not tried", "not tried"]);
  const running = p.root.find("stages").flatMap((ul) => ul.children).find((c) => c.dataset.stageStatus === "running")!;
  expect([running.has("working"), running.children[2].textContent]).toEqual([true, "now"]);
  const notTried = p.root.find("nt");
  expect([notTried.length, notTried[0].children[2]]).toEqual([3, undefined]);
});

test("a late running answer after the end is dropped, and one final poll draws the ended rows, then no call is made", async () => {
  const progress = new Progress();
  const p = page(() => "wait", false, progress.call);
  await ready(p);
  const built = p.screen.yes();
  await settle();
  p.runner.waiting[0](answer("ok", [{ name: "requirements", status: "ok", detail: "d" }]));
  await built;
  expect(progress.calls).toBe(2); // the first poll and the final one
  progress.say(0, "running", seven(() => "running")); // late: the call is over
  await settle();
  expect(chipsOf(p).map((c) => c[1])).toEqual(["ok"]); // the answer's own rows stay
  progress.say(1, "ended", seven((n) => (n === "simulation" ? "skipped" : "ok")));
  await settle();
  expect(chipsOf(p).map((c) => c[1])).toEqual(["ok", "ok", "ok", "ok", "ok", "ok", "skipped"]);
  expect(p.timers.fn).toBeNull();
  p.timers.tick();
  expect(progress.calls).toBe(2);
});

test("a final poll that says running or fails keeps the answer's rows", async () => {
  const progress = new Progress();
  const p = page(() => "wait", false, progress.call);
  await ready(p);
  const built = p.screen.yes();
  await settle();
  p.runner.waiting[0](answer());
  await built;
  progress.say(1, "running", seven(() => "running"));
  await settle();
  expect(chipsOf(p).map((c) => c[1])).toEqual(["ok", "skipped", "could-not-run"]);
  const failing = new Progress();
  const q = page(() => "wait", false, failing.call);
  await ready(q);
  const again = q.screen.yes();
  await settle();
  q.runner.waiting[0](answer());
  await again;
  failing.rejects[1](new Error("HTTP 401"));
  await settle();
  expect(chipsOf(q).map((c) => c[1])).toEqual(["ok", "skipped", "could-not-run"]);
});

test("a build that ends could-not-run (no answer) still gets its strip, and the final poll draws its rows", async () => {
  const progress = new Progress();
  const p = page(() => "wait", false, progress.call);
  await ready(p);
  const built = p.screen.yes();
  await settle();
  p.runner.waiting[0]({ ok: false, refused: true, finding: null });
  await built;
  expect(p.root.find("build-strip").length).toBe(1);
  progress.say(1, "ended", seven((n) => (n === "schematic" ? "could-not-run" : ["requirements", "board", "parts"].includes(n) ? "ok" : "not tried")));
  await settle();
  expect(chipsOf(p).map((c) => c[1])).toEqual(["ok", "ok", "ok", "could-not-run", "not tried", "not tried", "not tried"]);
});

test("an answer to a poll of an earlier build never draws in the next one", async () => {
  const progress = new Progress();
  const p = page(() => "wait", false, progress.call);
  await ready(p);
  void p.screen.yes();
  await settle();
  p.runner.waiting[0](answer());
  await settle();
  p.screen.open("build-board");
  await p.screen.submit({});
  void p.screen.yes();
  await settle();
  progress.say(0, "running", seven(() => "running")); // the first build's first poll
  await settle();
  expect(new Set(chipsOf(p).map((c) => c[1]))).toEqual(new Set(["not tried"]));
});

test("stageClass gives running and not tried their own classes", () => {
  expect([stageClass("running"), stageClass("not tried")]).toEqual(["working", "nt"]);
});

test("the header chip ends as Built (done) for an ok answer and Build failed (failed) for any other, first in the strip", async () => {
  const p = page(() => answer("ok"));
  await ready(p);
  await p.screen.yes();
  const [built] = p.root.find("verdict");
  expect([built.textContent, built.has("done"), p.root.find("build-strip")[0].children[0].children[0]]).toEqual(["Built", true, built]);
  const q = page(() => answer("problems"));
  await ready(q);
  await q.screen.yes();
  const [failed] = q.root.find("verdict");
  expect([failed.textContent, failed.has("failed"), failed.has("done")]).toEqual(["Build failed", true, false]);
  const r = page(() => "wait");
  await ready(r);
  void r.screen.yes();
  await settle();
  expect(r.root.find("verdict").length).toBe(0);
});

test("a failed final poll with no rows drops the empty strip", async () => {
  const progress = new Progress();
  const p = page(() => "wait", false, progress.call);
  await ready(p);
  const built = p.screen.yes();
  await settle();
  p.runner.waiting[0]({ ok: false, refused: true, finding: null });
  await built;
  expect(p.root.find("build-strip").length).toBe(1);
  progress.rejects[1](new Error("HTTP 401"));
  await settle();
  expect(p.root.find("build-strip").length).toBe(0);
});

test("a could-not-run result that came as an error with its envelope shows the failed verdict", async () => {
  const p = page(() => ({ ok: false, refused: false, finding: "the build could not run", structured: { op: "build-board", status: "could-not-run", data: { stages: [] }, next: [] } }));
  await ready(p);
  await p.screen.yes();
  const [verdict] = p.root.find("verdict");
  expect([verdict.textContent, verdict.has("failed")]).toEqual(["Build failed", true]);
});

test("after Build again the yes card has no strip over it, though the last build's rows are held", async () => {
  const progress = new Progress();
  const p = page(() => answer(), false, progress.call);
  await ready(p);
  const built = p.screen.yes();
  await settle();
  progress.say(1, "ended", seven(() => "ok"));
  await built;
  await settle();
  expect(p.root.find("build-strip").length).toBe(1);
  p.screen.open("build-board", true);
  await p.screen.submit({});
  expect(p.screen.state?.stage).toBe("yes");
  expect(p.root.find("build-strip").length).toBe(0);
});

test("a tick that fires after the end, with no repaint in between, polls no more", async () => {
  const progress = new Progress();
  const p = page(() => "wait", false, progress.call);
  await ready(p);
  void p.screen.yes();
  await settle();
  const fire = p.timers.fn!;
  p.view.ended(null, "stopped", null); // the call ended and the screen did not repaint
  expect(progress.calls).toBe(2);
  fire();
  expect(progress.calls).toBe(2);
});

test("once the last poll has landed the strip is no longer held open for it", async () => {
  const progress = new Progress();
  const p = page(() => "wait", false, progress.call);
  await ready(p);
  const built = p.screen.yes();
  await settle();
  p.runner.waiting[0]({ ok: false, refused: true, finding: null });
  await built;
  progress.say(1, "ended", []);
  await settle();
  p.screen.open("build-board", true);
  expect(p.root.find("build-strip").length).toBe(0);
});

// P1700 PR 3: after a reload the page goes back to the running or the ended build, from the load-time /progress answer.
const said = (state: string, more: Record<string, unknown> = {}) => ({ state, stages: seven(() => (state === "ended" ? "ok" : "running")), seconds: 41, started_at: "2026-12-09T18:42:00+01:00", zone: "CET", ...more });
const held = (status = "ok") => ({ structuredContent: { op: "build-board", status, data: { stages: seven(() => "ok") }, next: [] }, isError: status === "could-not-run" });

test("resume gives nothing for no build, a bad answer, or a build that never began (no seconds)", () => {
  const view = new BuildView(new FakeTimers(), () => Promise.resolve(null));
  for (const bad of [null, "x", {}, { state: "none", stages: [] }, { state: "running", stages: [] }, said("running", { seconds: undefined }), { state: "running", stages: "x", seconds: 5 }]) expect(view.resume(bad)).toBeNull();
});

test("a running build comes back busy with the seconds on the server's clock, and an ended poll lands it", async () => {
  const progress = new Progress();
  const p = page(() => "wait", false, progress.call);
  p.screen.resume("build-board", p.view.resume(said("running")));
  await settle();
  expect(p.root.find("working")[0].children[0].textContent).toBe("41");
  p.timers.at = 3000;
  p.timers.tick();
  expect(p.root.find("working")[0].children[0].textContent).toBe("44");
  expect(chipsOf(p).map((c) => c[1])).toEqual(seven(() => "running").map(() => "running"));
  expect(p.root.find("came-back")[0].textContent).toBe("A build is running. This page came back to it: it started at 18:42 (CET), 44 s ago.");
  progress.asked[1]({ ...said("ended"), result: held(), ended_at: "2026-12-09T10:42:00+01:00" });
  await settle();
  progress.asked[2]({ ...said("ended"), ended_at: "2026-12-09T10:42:00+01:00" });
  await settle();
  expect([p.root.find("verdict")[0].textContent, p.root.find("working").length, p.root.find("build-again").length]).toEqual(["Built", 0, 1]);
  expect(chipsOf(p).map((c) => c[1])).toEqual(seven(() => "ok").map(() => "ok"));
  expect(p.runner.calls).toEqual([]);
  expect(p.root.find("came-back").length).toBe(0); // the running line goes with the build
});

test("an ended build comes back at once as Built or Build failed, with its rows and its end time, and never a working chip", async () => {
  for (const [status, verdict] of [["ok", "Built"], ["could-not-run", "Build failed"]]) {
    const progress = new Progress();
    const p = page(() => "wait", false, progress.call);
    p.screen.resume("build-board", p.view.resume({ ...said("ended"), result: held(status), ended_at: "2026-12-09T10:42:00+01:00" }));
    await settle();
    expect(p.root.find("verdict")[0].textContent).toBe(verdict);
    expect(p.root.find("last-ended")[0].textContent).toBe("The last build ended at 10:42 (CET). spark keeps it only until it restarts.");
    expect(p.root.find("came-back").length).toBe(0);
    expect(p.root.find("working").length).toBe(0);
    expect(chipsOf(p).length).toBe(7);
    expect(p.root.find("build-again").length).toBe(1);
  }
});

test("an ended build with no result shows the stopped word", async () => {
  const p = page(() => "wait", false, new Progress().call);
  p.screen.resume("build-board", p.view.resume(said("ended")));
  await settle();
  expect(p.root.all().some((e) => e.textContent === "Stopped.")).toBe(true);
});

test("a page's own press still drops an ended poll while busy", async () => {
  const progress = new Progress();
  const p = page(() => "wait", false, progress.call);
  await ready(p);
  void p.screen.yes();
  await settle();
  progress.asked[0]({ ...said("ended"), result: held() });
  await settle();
  expect(p.root.find("working").length).toBe(1);
  expect(p.root.find("came-back").length + p.root.find("last-ended").length).toBe(0); // a live build has neither line
});

test("a build resumed and then pressed again shows neither line", async () => {
  const p = page(() => answer("ok"), false, new Progress().call);
  p.screen.resume("build-board", p.view.resume({ ...said("ended"), result: held(), ended_at: "2026-12-09T10:42:00+01:00" }));
  await settle();
  p.screen.open("build-board", true);
  await p.screen.yes();
  await settle();
  expect(p.root.find("last-ended").length).toBe(0);
});

// P1743: a stage that stopped says its reason once, in Python's page words, and its fix; a part with no record has the line to paste.
const NO_RECORD = [
  { name: "requirements", status: "ok", detail: "the file holds a board" },
  { name: "parts", status: "could-not-run", detail: "spark has no record of the part x.", code: "part_unusable",
    fix: "Open Claude Code in this project, paste this line and press Enter. Claude names the token cost before it starts.", line: '/spark:research "x"' },
];
const STOPPED = [{ name: "simulation", status: "could-not-run", detail: "no tool", code: "tool_missing", fix: "In Claude Code, Claude reads you what stopped it and what to do." }];
const FAILED = (stages: unknown[], code: string, sentence: string): RunResult => ({ ok: false, refused: false, finding: sentence, code, structured: { op: "build-board", status: "could-not-run", data: { stages }, next: [], unchecked: [{ code, sentence, fix: "chat fix" }] } });
const stopped = async (stages: unknown[], result: RunResult, maker = true) => {
  const p = page(() => result, maker, () => Promise.resolve({ state: "ended", stages }));
  p.root.dataset.buildThen = "Then press Build again.";
  await ready(p);
  await p.screen.yes();
  await settle();
  return p;
};
const drawn = (p: ReturnType<typeof page>) => p.root.children.map((c) => c.className);

test("a part with no record: the reason once, then the fix with its line and Copy, then the then-line, then Build again (maker mode)", async () => {
  const p = await stopped(NO_RECORD, FAILED(NO_RECORD, "part_unusable", "no part called 'x'.\n  available: a, b"));
  expect(chipsOf(p)[1]).toEqual(["parts", "could-not-run", "chip failed"]);
  expect(p.root.find("detail").map((d) => d.textContent)).toContain("spark has no record of the part x.");
  const [card] = p.root.find("line-card");
  expect(card.children[0].textContent).toBe(NO_RECORD[1].fix);
  expect(card.all().filter((e) => e.name === "code").map((e) => e.textContent)).toEqual(['/spark:research "x"']);
  expect(card.all().some((e) => e.name === "button")).toBe(true);
  expect(p.root.find("build-then")[0].textContent).toBe("Then press Build again.");
  expect(drawn(p).indexOf("stage-fixes")).toBeLessThan(drawn(p).indexOf("build-again"));
  expect(p.root.find("refusal").length + p.root.find("findings").length).toBe(0);
  const outside = p.root.all().filter((e) => e.name !== "code").map((e) => e.textContent).join(" ");
  expect(outside.includes("/spark:") || outside.includes(".py")).toBe(false);
});

test("a stopped row with a fix and no line draws the fix as a paragraph, with no no-line word", async () => {
  const p = await stopped(STOPPED, FAILED(STOPPED, "tool_missing", "no tool"));
  expect(p.root.find("stage-fix")[0].textContent).toBe(STOPPED[0].fix);
  expect(p.root.find("line-card").length + p.root.find("no-line").length).toBe(0);
  expect(p.root.find("build-then").length).toBe(1);
});

test("the developer mode still draws the refusal paragraph", async () => {
  const p = await stopped(NO_RECORD, FAILED(NO_RECORD, "part_unusable", "no part called 'x'."), false);
  expect(p.root.find("refusal")[0].textContent).toBe("no part called 'x'.");
});

test("a write_running refusal still shows over an earlier build's fix rows", async () => {
  const p = await stopped(NO_RECORD, FAILED(NO_RECORD, "write_running", "build-board: another run is still running"));
  expect(p.root.find("refusal")[0].textContent).toBe("build-board: another run is still running");
});

test("the missing facts are followed by the then-line", async () => {
  const p = page(() => ok({ check: "spine", status: "ok", stages: STAGES, missing_facts: FACTS }), true);
  p.root.dataset.buildThen = "Then press Build again.";
  await ready(p);
  await p.screen.yes();
  const names = p.root.children.map((c) => c.className);
  expect(names.indexOf("missing-facts")).toBeGreaterThan(-1);
  expect(names[names.indexOf("missing-facts") + 1]).toBe("build-then");
});

test("a stopped stage and missing facts together say the then-line once, after both blocks", async () => {
  const p = await stopped(STOPPED, ok({ check: "spine", status: "problems", stages: STOPPED, missing_facts: FACTS }));
  const names = drawn(p);
  expect(names.filter((n) => n === "build-then").length).toBe(1);
  expect(names.indexOf("build-then")).toBeGreaterThan(names.indexOf("missing-facts"));
  expect(names.indexOf("build-then")).toBeGreaterThan(names.indexOf("stage-fixes"));
});

test("a missing fact whose sentence has no full stop gets one before its fix", async () => {
  const facts = [{ code: "missing_fact", sentence: "The LED has no active level, so the firmware would guess it", fix: "In Claude Code, Claude finds it with you." }];
  const p = page(() => ok({ check: "spine", status: "ok", stages: STAGES, missing_facts: facts }), true);
  await ready(p);
  await p.screen.yes();
  expect(p.root.find("missing-facts")[0].children.map((li) => li.textContent)).toEqual(["The LED has no active level, so the firmware would guess it. In Claude Code, Claude finds it with you."]);
});

test("the then-line comes before the Build again button, after the missing facts", async () => {
  const p = await stopped(STOPPED, ok({ check: "spine", status: "problems", stages: STOPPED, missing_facts: FACTS }));
  const names = drawn(p);
  expect(names.indexOf("missing-facts")).toBeLessThan(names.indexOf("build-then"));
  expect(names.lastIndexOf("build-then")).toBeLessThan(names.indexOf("build-again"));
});

// P1854: the Built chip and the stages are the screen's answer. The maker's page has no "spark answers" line and lists only the kept files that ask something.
for (const maker of [true, false]) {
  test(`after a build, the ${maker ? "maker" : "developer"} page's outcome line and kept files`, async () => {
    const kept = [...KEPT, { file: "/p/sim", did: "replaced", why: "x" }, { file: "/p/b.json", did: "unchanged", why: "x" }, { file: "/p/r.json", did: "merged", why: "x" }];
    const p = page(() => answer("ok", STAGES, kept), maker);
    await ready(p);
    p.root.find("build-run")[0].click();
    await settle();
    expect(p.root.find("outcome").length).toBe(maker ? 0 : 1);
    expect(p.root.find("kept-row").map((row) => row.dataset.did)).toEqual(maker ? ["not written", "changed", "merged"] : ["wrote", "not written", "changed", "replaced", "unchanged", "merged"]);
  });
}

test("a build that kept only routine files draws no list on the maker page (P1854)", async () => {
  const p = page(() => answer("ok", STAGES, [KEPT[0]]), true);
  await ready(p);
  p.root.find("build-run")[0].click();
  await settle();
  expect(p.root.find("kept").length).toBe(0);
});

test("P1980: while the build asks, its button says the yes card's word, not Build the board; the first press says Build", async () => {
  const p = page(() => "wait");
  p.screen.open("build-board");
  expect(p.root.find("build-run")[0].textContent).toBe("Build");
  await p.screen.submit({});
  expect(p.screen.state?.stage).toBe("yes");
  expect(p.root.find("build-run")[0].textContent).toBe("Yes, run it");
});
