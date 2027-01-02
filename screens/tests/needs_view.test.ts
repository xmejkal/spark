// story: story-pick-a-part-per-need
import { afterEach, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { viewOf } from "../src/envelope_view";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { freePill, keyOf, NeedsView } from "../src/needs_view";
import { ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";
import { MAKER_MODE } from "../src/maker_mode";
import { doc, El } from "./fake_dom";

// The real answers of `--needs`, `--match` (five pages), `--tally` and `--make-picture` on the p934-epaper walk, paths masked.
const real = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "p1689", "p934-epaper.json"), "utf8"));
const tools: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;
const done = (structured: Record<string, unknown>): RunResult => ({ ok: true, structured, text: "" });

// A runner that answers each call from a function of the Operation, its values and how many times it was called.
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

// What the real p934-epaper answers say, by call.
const realScript = (op: string, values: Record<string, unknown>, n: number): RunResult => {
  if (op === "needs") return done(real.needs);
  if (op === "match") return done(real["match" + values.start]);
  if (op === "tally") return done(real.tally);
  return done(real["picture-" + (values.part_id === "firebeetle2-esp32c6" ? "firebeetle" : "epaper")]);
};

// The journey's screen and the view, made as app.ts makes them: one factory of ToolScreens.
function page(script: (op: string, values: Record<string, unknown>, n: number) => RunResult = realScript) {
  const runner = new ScriptRunner(script);
  const views: Record<string, ToolView> = {};
  const draws: number[] = [];
  const screenFor = (render: () => void) => new ToolScreen({ runner, tools, render, views, draw: () => {}, refused: "" });
  const view = new NeedsView((render) => screenFor(render));
  views.needs = { paint: () => {}, load: (...args) => view.load(...args) };
  const screen = screenFor(() => draws.push(1));
  return { runner, view, screen, draws };
}
const settle = async (n = 40) => {
  for (let i = 0; i < n; i++) await Promise.resolve();
};

const needsOf = (rows: unknown[], more: Record<string, unknown> = {}) => ({ op: "needs", status: "ok", data: { needs: rows }, ...more });
const matchOf = (needs: unknown[], more: Record<string, unknown> = {}) => ({ op: "match", status: "ok", data: { needs }, ...more });

test("the five needs of p934-epaper come from `needs`, and each need's candidates are joined by its id from five match pages", async () => {
  const p = page();
  p.screen.open("needs");
  await settle();
  expect(p.view.needs.map((n) => n.id)).toEqual(["board", "screen", "stick", "buttons", "export"]);
  expect([...p.view.candidates.keys()]).toEqual(["board", "screen", "stick", "buttons", "export"]);
  expect(p.view.candidates.get("stick")?.map((c) => c.id)[0]).toBe("joystick-module-mh");
  expect(p.view.tally?.picksLine).toBe("2 picks. 0 were known to spark before this project. You own 2.");
  expect(p.view.tally?.workLine).toBe("136 requests, 106 documents, 1469 min");
  expect(p.view.tally?.gloss.length).toBe(3);
  expect(p.view.tally?.needsPicked).toBe(2);
});

test("a project with no needs holds Python's note and no rows, and asks for no match", async () => {
  const p = page((op) => done(needsOf([], { notes: [{ subject: null, sentence: "no needs yet — /spark:idea writes them" }] })));
  p.screen.open("needs");
  await settle();
  expect(p.view.needs).toEqual([]);
  expect(p.view.notes).toEqual(["no needs yet — /spark:idea writes them"]);
  expect(p.runner.calls.map((c) => c.op)).toEqual(["needs"]);
});

test("the paging asks start 0, 1, 2, 3 and 4 by Python's `shown`, and stops at `total`", async () => {
  const p = page();
  p.screen.open("needs");
  await settle();
  expect(p.runner.of("match").map((c) => c.values)).toEqual([{ start: 0 }, { start: 1 }, { start: 2 }, { start: 3 }, { start: 4 }]);
});

test("a match answer with `truncated` null is one page: one call only", async () => {
  const rows = [{ id: "a", does: "x", what: "y" }];
  const p = page((op) => done(op === "needs" ? needsOf(rows) : op === "match" ? matchOf([{ need: "a", candidates: [] }], { truncated: null }) : { op: "tally", status: "ok", data: {} }));
  p.screen.open("needs");
  await settle();
  expect(p.runner.of("match").length).toBe(1);
});

test("a page that shows nothing stops the paging", async () => {
  const rows = [{ id: "a", does: "x", what: "y" }];
  const p = page((op, _v, n) =>
    op === "needs" ? done(needsOf(rows)) : op === "match" ? (n > 3 ? { ok: false, refused: false, finding: "looped" } : done(matchOf([], { truncated: { shown: 0, total: 5 } }))) : done({ op: "tally", status: "ok", data: {} }),
  );
  p.screen.open("needs");
  await settle();
  expect(p.runner.of("match").length).toBe(1);
});

test("a need that match left out holds match's problem, and the candidates are still joined by the need's id, never by place", async () => {
  const rows = [{ id: "a" }, { id: "b" }, { id: "c" }];
  const p = page((op) =>
    done(
      op === "needs"
        ? needsOf(rows)
        : op === "match"
          ? matchOf([{ need: "a", candidates: [{ id: "x1", entry: null }] }, { need: "c", candidates: [{ id: "x3", entry: null }] }], { status: "problems", problems: [{ subject: "b", sentence: "b has no `does`", fix: "set it" }], truncated: null })
          : { op: "tally", status: "ok", data: {} },
    ),
  );
  p.screen.open("needs");
  await settle();
  expect(p.view.candidates.get("c")?.[0].id).toBe("x3");
  expect(p.view.candidates.has("b")).toBe(false);
  expect(p.view.matchFindings.get("b")).toBe("b has no `does`. Set it.");
});

test("a need whose candidates are empty is held with an empty list, with no words of the view's own", async () => {
  const p = page((op) => done(op === "needs" ? needsOf([{ id: "a" }]) : op === "match" ? matchOf([{ need: "a", candidates: [] }], { truncated: null }) : { op: "tally", status: "ok", data: {} }));
  p.screen.open("needs");
  await settle();
  expect(p.view.candidates.get("a")).toEqual([]);
  expect(p.view.findings).toEqual([]);
});

test("when page 2 fails, page 1's candidates stay and the failure's words are in the findings", async () => {
  const p = page((op, values, n) => (op === "match" && values.start === 1 ? { ok: false, refused: false, finding: "match could not run" } : realScript(op, values, n)));
  p.screen.open("needs");
  await settle();
  expect([...p.view.candidates.keys()]).toEqual(["board"]);
  expect(p.view.findings).toEqual(["match could not run"]);
  expect(p.runner.of("match").length).toBe(2);
});

test("the view redraws after each page and once more for the tally", async () => {
  const p = page();
  let redraws = 0;
  const answer = viewOf(real.needs, []);
  await p.view.load(answer, p.runner, () => true, () => redraws++);
  expect(redraws).toBeGreaterThanOrEqual(1 + 5 + 1);
});

test("a load that is no longer current makes no further call", async () => {
  const p = page();
  let current = true;
  const first = p.runner.run;
  const answer = viewOf(real.needs, []);
  const loading = p.view.load(answer, p.runner, () => current, () => {});
  current = false; // another tool opened while the first match page was out
  await loading;
  expect(p.runner.of("match").length).toBe(1);
  expect(p.runner.of("tally").length).toBe(0);
  void first;
});

// P1689 step 4c: choose, pictures, the free pill.
test("a card chosen twice asks for its picture once", async () => {
  const p = page();
  p.screen.open("needs");
  await settle();
  await p.view.choose("joystick-module-mh");
  await p.view.choose("joystick-module-mh");
  expect(p.runner.of("make-picture").filter((c) => c.values.part_id === "joystick-module-mh").length).toBe(1);
  expect(p.view.chosen).toBe("joystick-module-mh");
});

test("a refused picture keeps Python's words, and a drawn one keeps its svg and view box", async () => {
  const refusal = { op: "make-picture", status: "problems", problems: [{ subject: "joystick-module-mh", sentence: "no maker gave a picture: the record has no frame" }] };
  const p = page((op, values, n) => (op === "make-picture" && values.part_id === "joystick-module-mh" ? done(refusal) : realScript(op, values, n)));
  p.screen.open("needs");
  await settle();
  await p.view.choose("joystick-module-mh");
  expect(p.view.pictures.get("joystick-module-mh")).toEqual({ kind: "words", words: "no maker gave a picture: the record has no frame" });
  const drawn = p.view.pictures.get("firebeetle2-esp32c6");
  expect(drawn?.kind).toBe("drawn");
  expect(drawn && drawn.kind === "drawn" ? drawn.viewBox : null).toEqual([0, 0, 25.4, 60]);
});

test("a candidate with a null id asks make-picture with its entry", async () => {
  const c = { id: null, entry: "drawer-key" };
  expect(keyOf(c)).toBe("drawer-key");
  const p = page((op, values, n) => (op === "tally" || op === "match" ? done(op === "match" ? matchOf([{ need: "a", candidates: [c] }], { truncated: null }) : { op: "tally", status: "ok", data: {} }) : op === "needs" ? done(needsOf([{ id: "a" }])) : realScript(op, values, n)));
  p.screen.open("needs");
  await settle();
  await p.view.choose(keyOf(p.view.candidates.get("a")![0]));
  expect(p.runner.of("make-picture").map((x) => x.values)).toEqual([{ part_id: "drawer-key" }]);
});

test("the free pill is left out for \"many\" and \"unknown\" and shown for two numbers", () => {
  expect(freePill({ id: "t", entry: null, owned: "many", free: "many" })).toBeNull();
  expect(freePill({ id: "m", entry: null, owned: "unknown", free: "unknown" })).toBeNull();
  expect(freePill({ id: "j", entry: null, owned: 2, free: 1 })).toEqual({ free: 1, owned: 2 });
  expect(freePill({ id: "z", entry: null, owned: 1, free: 0 })).toEqual({ free: 0, owned: 1 });
  expect(freePill({ id: "g", entry: null, owned: 0, free: 0 })).toBeNull(); // P1869: a part to get is not "0 of 0 free"
});

// P1689 step 4d: the pick, through pickFlow. Every call sends the one value of the plan.
const PICKS = { project_and_picks: ["stick=joystick-module-mh"] };
const preview = { op: "pick", status: "ok", data: { picks: { stick: "joystick-module-mh" }, reserved: [{ id: "joystick-module-mh", used_in: ["p581-sound-joystick"] }] }, notes: [{ subject: "stick", sentence: "a note" }] };
async function ready(script: (op: string, values: Record<string, unknown>, n: number) => RunResult) {
  const p = page(script);
  p.screen.open("needs");
  await settle();
  p.view.select("stick");
  await p.view.choose("joystick-module-mh");
  return p;
}

test("pickThis runs pick-preview with the one value", async () => {
  const p = await ready((op, v, n) => (op === "pick-preview" ? done(preview) : realScript(op, v, n)));
  await p.view.pickThis();
  expect(p.runner.of("pick-preview").map((c) => c.values)).toEqual([PICKS]);
  expect(p.view.pickFlow?.state?.stage).toBe("preview");
});

test("Keep runs pick with the same values and then opens needs again; the selection stays and the tally is the second tally call's", async () => {
  const tallies = [real.tally, { ...real.tally, data: { ...real.tally.data, picks_line: "3 picks: after", needs_picked: 3 } }];
  const p = await ready((op, v, n) => (op === "pick-preview" || op === "pick" ? done(preview) : op === "tally" ? done(tallies[n - 1]) : realScript(op, v, n)));
  expect(p.view.tally?.picksLine).toBe(real.tally.data.picks_line);
  await p.view.pickThis();
  await p.view.keep(p.screen);
  await settle();
  expect(p.runner.of("pick").map((c) => c.values)).toEqual([{ ...PICKS, seen: "", yes_to: "pick" }]);
  expect(p.runner.of("needs").length).toBe(2);
  expect(p.view.selected).toBe("stick");
  expect(p.view.chosen).toBe("joystick-module-mh");
  expect(p.view.tally?.picksLine).toBe("3 picks: after");
  expect(p.view.pickFlow).toBeNull();
});

test("a second pickThis while the preview runs makes no call", async () => {
  let release: (r: RunResult) => void = () => {};
  const p = await ready((op, v, n) => (op === "pick-preview" ? (new Promise<RunResult>((r) => (release = r)) as unknown as RunResult) : realScript(op, v, n)));
  const first = p.view.pickThis();
  await settle();
  expect(p.view.busy).toBe(true);
  await p.view.pickThis();
  expect(p.runner.of("pick-preview").length).toBe(1);
  release(done(preview));
  await first;
  expect(p.view.busy).toBe(false);
});

test("a refused preview shows no Keep", async () => {
  const p = await ready((op, v, n) => (op === "pick-preview" ? done({ op: "pick", status: "problems", problems: [{ subject: "stick", sentence: "stick is not a need" }] }) : realScript(op, v, n)));
  await p.view.pickThis();
  expect(p.view.pickFlow?.state?.stage).toBe("answer");
  expect(p.view.pickFlow?.state?.answer?.findings).toBe("stick is not a need");
});

test("a refused Keep keeps the selection and holds Python's findings, and opens nothing", async () => {
  const p = await ready((op, v, n) => (op === "pick-preview" ? done(preview) : op === "pick" ? done({ op: "pick", status: "problems", problems: [{ sentence: "joystick-module-mh is held by another project" }] }) : realScript(op, v, n)));
  await p.view.pickThis();
  await p.view.keep(p.screen);
  await settle();
  expect(p.runner.of("needs").length).toBe(1);
  expect(p.view.selected).toBe("stick");
  expect(p.view.pickFlow?.state?.answer?.findings).toBe("joystick-module-mh is held by another project");
});

test("Not now drops a late preview answer", async () => {
  let release: (r: RunResult) => void = () => {};
  const p = await ready((op, v, n) => (op === "pick-preview" ? (new Promise<RunResult>((r) => (release = r)) as unknown as RunResult) : realScript(op, v, n)));
  const picking = p.view.pickThis();
  await settle();
  p.view.notNow();
  release(done(preview));
  await picking;
  expect(p.view.pickFlow?.state?.stage).toBe("form");
  expect(p.view.pickFlow?.state?.answer).toBeNull();
});

// P1689 fix pass
import { pickLabel, showsRows, slotText } from "../src/needs_view";
import type { ScreenState } from "../src/tool_screen";

// a test that fakes the clipboard puts the real navigator back (GLTFLoader reads navigator.userAgent in a later file)
const realNavigator = (globalThis as any).navigator;
afterEach(() => void ((globalThis as any).navigator = realNavigator));

test("B1: the load's flag is off at its last redraw, and a load that is dropped as stale still ends its own flag", async () => {
  const p = page();
  const busyAt: boolean[] = [];
  const bare = { ...real.needs, data: { needs: real.needs.data.needs.map(({ pick, ...need }: Record<string, unknown>) => need) } }; // no picked part: no picture redraw after the load
  await p.view.load(viewOf(bare, []), p.runner, () => true, () => busyAt.push(p.view.busy));
  expect(busyAt[busyAt.length - 1]).toBe(false);
  expect(busyAt).toContain(true);
  const q = page();
  let current = true;
  const loading = q.view.load(viewOf(real.needs, []), q.runner, () => current, () => {});
  current = false;
  await loading;
  expect(q.view.busy).toBe(false);
});

test("B1: a stale load that ends late does not clear the flag of a newer load", async () => {
  let releaseMatch: (r: RunResult) => void = () => {};
  const tallies: Array<(r: RunResult) => void> = [];
  let matches = 0;
  const p = page((op, v, n) =>
    op === "match" && ++matches === 1 ? (new Promise<RunResult>((r) => (releaseMatch = r)) as unknown as RunResult)
    : op === "tally" ? (new Promise<RunResult>((r) => tallies.push(r)) as unknown as RunResult)
    : realScript(op, v, n));
  const answer = viewOf(real.needs, []);
  const old = p.view.load(answer, p.runner, () => true, () => {}); // out on its first match page
  const newer = p.view.load(answer, p.runner, () => true, () => {});
  await settle();
  releaseMatch(done(real.match0));
  await settle();
  expect(tallies.length).toBe(2);
  tallies[1](done(real.tally)); // the old load's tally is answered first, and the old load ends
  await settle();
  expect(p.view.busy).toBe(true); // the newer load is still out
  tallies[0](done(real.tally)); // the newer's, asked first
  await settle();
  expect(p.view.busy).toBe(false);
  await Promise.all([old, newer]);
});

test("B3: the stored rows are drawn only when the screen holds no refusal and its answer is ok", () => {
  const at = (answer: { status: string } | null, refusal: string | null) => ({ answer, refusal }) as unknown as ScreenState;
  expect(showsRows(at(null, null))).toBe(true);
  expect(showsRows(at({ status: "ok" }, null))).toBe(true);
  expect(showsRows(at({ status: "problems" }, null))).toBe(false);
  expect(showsRows(at({ status: "ok" }, "Not passed on."))).toBe(false);
});

test("B2, F4: a refused picture shows the shell's no-picture label and never Python's finding", () => {
  const label = (key: string) => ({ needsNoPicture: "No picture", needsUnsafe: "Not drawn" })[key] ?? "";
  expect(slotText({ kind: "words", words: "no maker gave a picture: a, b, c, d" }, label)).toBe("No picture");
  expect(slotText({ kind: "loading" }, label)).toBe("");
  expect(slotText({ kind: "drawn", svg: "<svg/>", viewBox: null }, label)).toBe("Not drawn");
});

test("F5: a need's pick shows the label Python gives its candidate, else the key", () => {
  const need = { id: "board", pick: [{ board: "firebeetle2-esp32c6" }] };
  expect(pickLabel(need, [{ id: "firebeetle2-esp32c6", entry: null, label: "DFRobot FireBeetle 2 ESP32-C6" }])).toBe("DFRobot FireBeetle 2 ESP32-C6");
  expect(pickLabel(need, [])).toBe("firebeetle2-esp32c6");
  expect(pickLabel({ id: "stick" }, undefined)).toBeNull();
});

test("F8: a first `needs` call that is refused shows Python's findings and makes no match call", async () => {
  const p = page((op) => done({ op: "needs", status: "problems", problems: [{ sentence: "the project has no needs file", fix: "write it" }] }));
  p.screen.open("needs");
  await settle();
  expect(p.screen.state?.answer?.findings).toBe("the project has no needs file. Write it.");
  expect(p.runner.calls.map((c) => c.op)).toEqual(["needs"]);
});

test("F9: a stale choose makes no call, and a picture that comes back stale writes no cache entry", async () => {
  let current = true;
  let release: (r: RunResult) => void = () => {};
  const p = page((op, v, n) => (op === "make-picture" && v.part_id === "slow" ? (new Promise<RunResult>((r) => (release = r)) as unknown as RunResult) : realScript(op, v, n)));
  await p.view.load(viewOf(real.needs, []), p.runner, () => current, () => {});
  const asked = p.view.picture("slow");
  await settle();
  expect(p.view.pictures.get("slow")?.kind).toBe("loading");
  current = false;
  release(done(real["picture-epaper"]));
  await asked;
  expect(p.view.pictures.has("slow")).toBe(false);
  const calls = p.runner.of("make-picture").length;
  await p.view.choose("another");
  expect(p.runner.of("make-picture").length).toBe(calls);
  expect(p.view.chosen).toBeNull();
});

test("P1696: a Keep refused as changed since the preview shows the refusal's words with the new pick preview, and keeps the selection", async () => {
  const words = "Not kept. The needs or your drawer changed since this preview, so nothing was written.";
  const withFp = { ...preview, data: { ...(preview as { data?: object }).data, fingerprint: "b".repeat(64) } };
  const stale = { op: "pick", status: "problems", data: null, problems: [{ code: "changed_since_preview", sentence: words, fix: "The new preview is below. Press Keep to write it." }], unchecked: [] };
  const p = await ready((op, v, n) => (op === "pick-preview" ? done(withFp) : op === "pick" ? done(stale) : realScript(op, v, n)));
  await p.view.pickThis();
  await p.view.keep(p.screen);
  await settle();
  expect(p.runner.of("pick").map((c) => c.values)).toEqual([{ ...PICKS, seen: "b".repeat(64), yes_to: "pick" }]);
  expect(p.runner.of("pick-preview").length).toBe(2);
  expect(p.view.pickFlow?.state?.stage).toBe("preview");
  expect(p.view.pickFlow?.state?.answer?.refused).toEqual([words, "The new preview is below. Press Keep to write it."]);
  expect(p.view.selected).toBe("stick");
  expect(p.runner.of("needs").length).toBe(1);
});

test("P1809: the refused pick's strip is first in the pick card, red, with Python's two lines, and the page draws no other refusal", async () => {
  const words = "Not kept. The needs or your drawer changed since this preview, so nothing was written.";
  const fix = "The new preview is below. Press Keep to write it.";
  const withFp = { ...preview, data: { ...(preview as { data?: object }).data, fingerprint: "b".repeat(64) } };
  const stale = { op: "pick", status: "problems", data: null, problems: [{ code: "changed_since_preview", sentence: words, fix }], unchecked: [] };
  const p = painted((op, v, n) => (op === "pick-preview" ? done(withFp) : op === "pick" ? done(stale) : realScript(op, v, n)));
  p.screen.open("needs");
  await settle();
  p.view.select("stick");
  await p.view.choose("joystick-module-mh");
  await p.view.pickThis();
  await p.view.keep(p.screen);
  await settle();
  const card = p.root.find("yes-card")[0];
  expect([card.children[0].has("refusal-strip"), card.children[0].has("problems"), card.children[0].children.map((c) => c.textContent)]).toEqual([true, true, [words]]);
  expect([card.children[1].className, card.children[1].textContent]).toEqual(["refusal-fix", fix]);
  expect(p.root.find("refusal-strip").length).toBe(1);
});

// P1731: the tally from a could-not-run answer, and the paint of its box and its closed fold.
const couldNot = { ...real.tally, status: "could-not-run", data: { ...real.tally.data, cost: null, work_line: "its cost was not counted", gloss: real.tally.data.gloss.slice(0, 1).concat(real.tally.data.gloss.slice(2)) } };
const notOk = (structured?: Record<string, unknown>): RunResult => ({ ok: false, refused: false, finding: "no transcript", ...(structured ? { structured } : {}) });

test("P1731: a could-not-run tally that holds its data gives a tally with the work half 'its cost was not counted'", async () => {
  const p = page((op, v, n) => (op === "tally" ? notOk(couldNot) : realScript(op, v, n)));
  p.screen.open("needs");
  await settle();
  expect(p.view.tally?.picksLine).toBe("2 picks. 0 were known to spark before this project. You own 2.");
  expect(p.view.tally?.workLine).toBe("its cost was not counted");
  expect(p.view.tally?.gloss.length).toBe(2);
});

test("P1731: a refused tally, and a tally of a folder that is not listed (no data), give no tally", async () => {
  for (const ran of [{ ok: false, refused: true, finding: null } as RunResult, notOk({ op: "tally", status: "could-not-run", data: null, unchecked: [{ sentence: "not listed" }] })]) {
    const p = page((op, v, n) => (op === "tally" ? ran : realScript(op, v, n)));
    p.screen.open("needs");
    await settle();
    expect(p.view.tally).toBeNull();
  }
});

const WORDS = { refused: "refused", busy: "Running…", needsBusy: "Loading the candidates and the cost line…", needsWorkFold: "What this project cost to make", needsAside: "Aside", needsNoCandidates: "none", home: "Home", needsToGet: "To get", needsHeldHere: "{n} held by this project", needsFree: "{free} of {owned} free",
  needsKeep: "Keep this pick", needsOwnedNow: "I have this part now", needsOwnedCount: "How many", needsOwnedYes: "I have it", needsOwnedNo: "I will order it", needsShopping: "Shopping list (print)" };
function painted(script: (op: string, values: Record<string, unknown>, n: number) => RunResult = realScript) {
  const noPicture = (op: string, v: Record<string, unknown>, n: number): RunResult => (op === "make-picture" ? done({ op, status: "problems", data: {} }) : script(op, v, n)); // the fake DOM has no DOMParser
  const runner = new ScriptRunner(noPicture);
  const root = new El("section");
  root.attached = true;
  root.dataset = { ...WORDS };
  const views: Record<string, ToolView> = {};
  const screenFor = (render: () => void) => new ToolScreen({ runner, tools, views, mode: MAKER_MODE, draw: () => {}, refused: "", render });
  const view = new NeedsView((render) => screenFor(render));
  views.needs = view;
  const screen: ToolScreen = screenFor(() => screen.state && view.paint(doc, root as unknown as Document["body"], screen.state, screen, tools));
  return { runner, view, screen, root, repaint: () => view.paint(doc, root as unknown as HTMLElement, screen.state!, screen, tools) };
}
const PASTE = "Write the needs of this project from my goal.";
const PASTE_NOTE = { subject: null, sentence: "no needs yet", sentence_on_page: "No needs yet. Paste the line below." };

test("P1257: a paste_line draws a code line and a Copy button after the notes, and Copy puts the line on the clipboard", async () => {
  const p = painted((op) => done({ op, status: "ok", data: { needs: [], paste_line: PASTE }, notes: [PASTE_NOTE] }));
  p.screen.open("needs");
  await settle();
  expect(p.root.all().filter((e) => e.name === "code").map((e) => e.textContent)).toEqual([PASTE]);
  const copied: string[] = [];
  (globalThis as any).navigator = { clipboard: { writeText: (line: string) => void copied.push(line) } };
  const copy = p.root.all().filter((e) => e.name === "button" && e.textContent === "Copy");
  expect(copy.length).toBe(1);
  copy[0].click();
  expect(copied).toEqual([PASTE]);
});

test("P1257: a null paste_line draws no code line and no Copy button", async () => {
  const none = painted((op) => done({ op, status: "ok", data: { needs: [], paste_line: null }, notes: [PASTE_NOTE] }));
  none.screen.open("needs");
  await settle();
  expect(none.root.all().filter((e) => e.name === "code")).toEqual([]);
  expect(none.root.all().filter((e) => e.name === "button" && e.textContent === "Copy")).toEqual([]);
});

const textsOf = (root: El) => root.all().map((e) => e.textContent);

test("P1731: the tally box holds the picks sentence, the meter and a closed fold with the work half and the gloss", async () => {
  const p = painted();
  p.screen.open("needs");
  await settle();
  const boxes = p.root.find("tally-box");
  expect(boxes.length).toBe(1);
  expect(boxes[0].find("tally")[0].textContent).toBe("2 picks. 0 were known to spark before this project. You own 2.");
  expect(boxes[0].find("meter")[0].attrs.get("aria-label")).toBe(real.tally.data.needs_line);
  const folds = p.root.all().filter((e) => e.name === "details");
  expect(folds.length).toBe(1);
  expect((folds[0] as unknown as { open?: boolean }).open).toBeUndefined(); // closed
  expect(folds[0].children[0].name).toBe("summary");
  expect(folds[0].children[0].textContent).toBe("What this project cost to make");
  expect(folds[0].children.slice(1).map((c) => c.textContent)).toEqual(["136 requests, 106 documents, 1469 min", ...real.tally.data.gloss]);
});

test("P1731: no tally gives no box at all, and while the load runs the box holds the busy line", async () => {
  const none = painted((op, v, n) => (op === "tally" ? { ok: false, refused: true, finding: null } : realScript(op, v, n)));
  none.screen.open("needs");
  await settle();
  expect(none.root.find("tally-box").length).toBe(0);
  let release: (r: RunResult) => void = () => {};
  const slow = painted((op, v, n) => (op === "tally" ? (new Promise<RunResult>((r) => (release = r)) as unknown as RunResult) : realScript(op, v, n)));
  slow.screen.open("needs");
  await settle();
  const box = slow.root.find("tally-box");
  expect(box.length).toBe(1);
  expect(box[0].all().map((e) => e.textContent)).toContain(WORDS.needsBusy);
  release(done(real.tally));
  await settle();
  expect(slow.root.find("tally-box")[0].find("tally")[0].textContent).toBe("2 picks. 0 were known to spark before this project. You own 2.");
});

// P1731: the kept line of a written pick, in the words of Python's `says` (on the page, its `says_on_page`).
const written = { op: "pick", status: "ok", data: { picks: [{ need: "stick", pick: [{ part: "joystick-module-mh" }], says: "Kept: Joystick" }], written: true } };
const KEPT = { need: "stick", says: "Kept: Joystick" };
const keptScript = (pick: unknown) => (op: string, v: Record<string, unknown>, n: number) => (op === "pick-preview" ? done(preview) : op === "pick" ? done(pick as Record<string, unknown>) : realScript(op, v, n));

test("P1731: a written pick keeps Python's kept words for its need across the reload, and pickThis or select clear them", async () => {
  const p = await ready(keptScript(written));
  expect(p.view.kept).toBeNull();
  await p.view.pickThis();
  await p.view.keep(p.screen);
  await settle();
  expect(p.view.kept).toEqual(KEPT);
  await p.view.pickThis();
  expect(p.view.kept).toBeNull();
  await p.view.keep(p.screen);
  await settle();
  expect(p.view.kept).toEqual(KEPT);
  p.view.select("board");
  expect(p.view.kept).toBeNull();
});

test("P1731: a refused Keep, and a written pick with no kept words, set no kept line", async () => {
  const refused = await ready(keptScript({ op: "pick", status: "problems", problems: [{ sentence: "held by another project" }] }));
  await refused.view.pickThis();
  await refused.view.keep(refused.screen);
  await settle();
  expect(refused.view.kept).toBeNull();
  const bare = await ready(keptScript({ ...written, data: { ...written.data, picks: [{ need: "stick", pick: [] }] } }));
  await bare.view.pickThis();
  await bare.view.keep(bare.screen);
  await settle();
  expect(bare.view.kept).toBeNull();
});

test("P1731: after a written pick the picked need's row holds the kept line (a status), and no other row does", async () => {
  const cleared = { ...real.needs, data: { needs: real.needs.data.needs.map((n: { id: string }) => (n.id === "stick" ? { ...n, aside: null } : n)) } }; // what a written pick leaves in needs.json (P1731)
  const after = keptScript(written);
  const p = painted((op, v, n) => (op === "needs" && n > 1 ? done(cleared) : after(op, v, n)));
  p.screen.open("needs");
  await settle();
  p.view.select("stick");
  await p.view.choose("joystick-module-mh");
  await p.view.pickThis();
  await p.view.keep(p.screen);
  await settle();
  const lines = p.root.find("needs-kept");
  expect(lines.map((l) => l.textContent)).toEqual(["Kept: Joystick"]);
  expect(lines[0].attrs.get("role")).toBe("status");
  const item = p.root.all().find((e) => e.name === "li" && e.all().includes(lines[0]))!;
  expect(item.all().some((e) => e.dataset.focus === "need:stick")).toBe(true);
  expect(item.all().map((e) => e.textContent)).not.toContain("Aside"); // the stick's row no longer holds the pill, the others do
  expect(p.root.all().filter((e) => e.textContent === "Aside").length).toBe(2);
});

// P1869: a picked part that you do not own says "To get" and no "0 of 0 free"; a hold of this project says "{n} held by this project".
test("P1869: a candidate with to_get draws the To get pill and no free pill, and held_here draws its own pill", async () => {
  const marked = (op: string, v: Record<string, unknown>, n: number): RunResult => {
    if (op !== "match" || v.start !== 2) return realScript(op, v, n);
    const said = JSON.parse(JSON.stringify(real.match2));
    const stick = said.data.needs[0].candidates[0];
    Object.assign(stick, { owned: 0, free: 0, to_get: true, held_here: 2 });
    return done(said);
  };
  const p = painted(marked);
  p.screen.open("needs");
  await settle();
  p.view.select("stick");
  p.repaint();
  const pills = p.root.find("pills")[0].find("pill").map((e) => e.textContent);
  expect(pills).toContain("To get");
  expect(pills).toContain("2 held by this project");
  expect(pills.filter((t) => t.endsWith(" free"))).toEqual([]);
});

// P1900: the quick answer at the pick. A preview of a part you own none of asks Python's `owned_question` in the drawer's question box.
const QUESTION = { need: "stick", part: "joystick-module-mh", sentence: "Do you own Joystick (joystick-module-mh)? Say how many you own, or say you will order it. The board goes on either way.", command: "parts.py --pick P stick=joystick-module-mh --owned N" };
const asking = { ...preview, data: { ...preview.data, picks: [{ need: "stick", pick: [{ part: "joystick-module-mh" }], owned_question: QUESTION }] } };
const owning = { ...preview, data: { ...preview.data, picks: [{ need: "stick", pick: [{ part: "joystick-module-mh" }] }] } };
const askingScript = (op: string, v: Record<string, unknown>, n: number): RunResult =>
  op === "pick-preview" ? done(v.owned === undefined ? asking : owning) : op === "pick" ? done(written) : realScript(op, v, n);
const buttonOf = (root: El, focus: string) => root.all().find((e) => e.name === "button" && e.dataset.focus === focus);
async function asked(script = askingScript) {
  const p = painted(script);
  p.screen.open("needs");
  await settle();
  p.view.select("stick");
  await p.view.choose("joystick-module-mh");
  await p.view.pickThis();
  await settle();
  return p;
}

test("P1900: a preview whose pick row asks owned_question draws one question box with Python's sentence, How many at 1, I have it and I will order it, and no Keep", async () => {
  const p = await asked();
  const boxes = p.root.find("question");
  expect(boxes.length).toBe(1);
  expect(boxes[0].children[0].textContent).toBe(QUESTION.sentence);
  const count = boxes[0].all().find((e) => e.name === "input") as El & { value: string; type: string };
  expect([count.value, count.type, count.focused > 0]).toEqual(["1", "number", true]);
  expect(textsOf(boxes[0])).toContain("How many");
  expect(boxes[0].all().filter((e) => e.name === "button").map((e) => e.textContent)).toEqual(["I have it", "I will order it"]);
  expect(buttonOf(p.root, "keep")).toBeUndefined();
});

test("P1900: a preview with no owned_question draws no box and keeps its Keep", async () => {
  const p = await asked((op, v, n) => (op === "pick-preview" ? done(owning) : realScript(op, v, n)));
  expect(p.root.find("question").length).toBe(0);
  expect(buttonOf(p.root, "keep")?.textContent).toBe("Keep this pick");
});

test("P1900: I have it with 3 previews pick again with owned 3 and the same project_and_picks; Keep then sends them", async () => {
  const p = await asked();
  const count = p.root.find("question")[0].all().find((e) => e.name === "input") as El & { value: string };
  count.value = "3";
  count.listeners.input?.forEach((f) => f());
  buttonOf(p.root, "owned-yes")!.click();
  await settle();
  expect(p.runner.of("pick-preview").map((c) => c.values)).toEqual([PICKS, { ...PICKS, owned: 3 }]);
  expect(p.root.find("question").length).toBe(0);
  buttonOf(p.root, "keep")!.click();
  await settle();
  expect(p.runner.of("pick").map((c) => c.values)).toEqual([{ ...PICKS, owned: 3, seen: "", yes_to: "pick" }]);
});

test("P1900: I have it with 0, an empty field or text sends the count as a number and shows Python's refusal, whose words the page does not write", async () => {
  const refusal = { op: "pick", status: "problems", problems: [{ subject: "joystick-module-mh", sentence: "--owned takes how many you own, 1 or more: got 0", fix: "run the same pick without --owned" }] };
  for (const typed of ["0", "", "abc"]) {
    const p = await asked((op, v, n) => (op === "pick-preview" && v.owned === 0 ? done(refusal) : askingScript(op, v, n)));
    const count = p.root.find("question")[0].all().find((e) => e.name === "input") as El & { value: string };
    count.value = typed;
    count.listeners.input?.forEach((f) => f());
    buttonOf(p.root, "owned-yes")!.click();
    await settle();
    expect(p.runner.of("pick-preview").map((c) => c.values.owned)).toEqual([undefined, 0]);
    expect(p.view.pickFlow?.state?.answer?.findings).toBe("--owned takes how many you own, 1 or more: got 0. Run the same pick without --owned.");
  }
});

test("P1900: I will order it is the Keep of the preview as it is", async () => {
  const p = await asked();
  buttonOf(p.root, "owned-no")!.click();
  await settle();
  expect(p.runner.of("pick").map((c) => c.values)).toEqual([{ ...PICKS, seen: "", yes_to: "pick" }]);
});

test("P1900: a card this need keeps to get has I have this part now, which chooses it and opens the pick preview; any other card has none", async () => {
  const marked = (op: string, v: Record<string, unknown>, n: number): RunResult => {
    if (op !== "match" || v.start !== 2) return askingScript(op, v, n);
    const said = JSON.parse(JSON.stringify(real.match2));
    Object.assign(said.data.needs[0].candidates[0], { owned: 0, free: 0, to_get: true, picked_for: ["stick"] });
    Object.assign(said.data.needs[0].candidates[1], { owned: 0, free: 0, to_get: true, picked_for: ["board"] }); // to get, but for another need
    return done(said);
  };
  const p = painted(marked);
  p.screen.open("needs");
  await settle();
  p.view.select("stick");
  p.repaint();
  const nows = p.root.all().filter((e) => e.name === "button" && e.textContent === "I have this part now");
  expect(nows.length).toBe(1);
  nows[0].click();
  await settle();
  expect(p.view.chosen).toBe("joystick-module-mh");
  expect(p.runner.of("pick-preview").map((c) => c.values)).toEqual([PICKS]);
  expect(p.root.find("question").length).toBe(1);
});

test("P1900: the tally box draws a to_get_line that is not empty, and no empty one", async () => {
  const LINE = "To get: Joystick. On the needs screen, open the need and press “I have this part now” when you have it.";
  const withLine = painted((op, v, n) => (op === "tally" ? done({ ...real.tally, data: { ...real.tally.data, to_get_line: LINE } }) : realScript(op, v, n)));
  withLine.screen.open("needs");
  await settle();
  expect(withLine.root.find("tally-box")[0].find("tally-to-get").map((e) => e.textContent)).toEqual([LINE]);
  const empty = painted((op, v, n) => (op === "tally" ? done({ ...real.tally, data: { ...real.tally.data, to_get_line: "" } }) : realScript(op, v, n)));
  empty.screen.open("needs");
  await settle();
  expect(empty.root.find("tally-to-get").length).toBe(0);
});

test("P1854: with no need the note is a paragraph, and no list is drawn", async () => {
  const p = painted((op) => done({ op, status: "ok", data: { needs: [] }, notes: [{ subject: null, sentence: "No needs yet." }] }));
  p.screen.open("needs");
  await settle();
  expect(p.root.find("note").map((e) => [e.name, e.textContent])).toEqual([["p", "No needs yet."]]);
  expect(p.root.all().filter((e) => e.name === "li")).toEqual([]);
});

test("P1854: a card draws no match reason on the person's screen", async () => {
  const marked = (op: string, v: Record<string, unknown>, n: number): RunResult => {
    if (op !== "match" || v.start !== 2) return realScript(op, v, n);
    const said = JSON.parse(JSON.stringify(real.match2));
    Object.assign(said.data.needs[0].candidates[0], { why: ["button: in functions"], limits: ["Test it on the board."] });
    return done(said);
  };
  const p = painted(marked);
  p.screen.open("needs");
  await settle();
  p.view.select("stick");
  p.repaint();
  const card = p.root.find("card")[0];
  expect(card.find("why")).toEqual([]);
  expect(card.find("limit").map((e) => e.textContent)).toEqual(["Test it on the board."]);
});

test("P1901: Shopping list (print) shows beside a to_get_line that is not empty, never without one, and opens shopping-list", async () => {
  const LINE = "To get: Joystick. On the needs screen, open the need and press “I have this part now” when you have it.";
  const shopping = (p: ReturnType<typeof painted>) => p.root.all().filter((e) => e.name === "button" && e.textContent === "Shopping list (print)");
  const withLine = painted((op, v, n) => (op === "tally" ? done({ ...real.tally, data: { ...real.tally.data, to_get_line: LINE } }) : realScript(op, v, n)));
  withLine.screen.open("needs");
  await settle();
  expect(shopping(withLine).length).toBe(1);
  shopping(withLine)[0].click();
  await settle();
  expect(withLine.runner.of("shopping-list").length).toBe(1);
  const empty = painted((op, v, n) => (op === "tally" ? done({ ...real.tally, data: { ...real.tally.data, to_get_line: "" } }) : realScript(op, v, n)));
  empty.screen.open("needs");
  await settle();
  expect(shopping(empty).length).toBe(0);
});
