import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { viewOf } from "../src/envelope_view";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { freePill, keyOf, NeedsView } from "../src/needs_view";
import { ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";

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
  expect(p.view.tally?.line).toBe(real.tally.data.line);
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
  expect(p.view.matchFindings.get("b")).toBe("b has no `does`. Set it");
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
  const tallies = [real.tally, { ...real.tally, data: { ...real.tally.data, line: "3 picks: after", needs_picked: 3 } }];
  const p = await ready((op, v, n) => (op === "pick-preview" || op === "pick" ? done(preview) : op === "tally" ? done(tallies[n - 1]) : realScript(op, v, n)));
  expect(p.view.tally?.line).toBe(real.tally.data.line);
  await p.view.pickThis();
  await p.view.keep(p.screen);
  await settle();
  expect(p.runner.of("pick").map((c) => c.values)).toEqual([{ ...PICKS, seen: "" }]);
  expect(p.runner.of("needs").length).toBe(2);
  expect(p.view.selected).toBe("stick");
  expect(p.view.chosen).toBe("joystick-module-mh");
  expect(p.view.tally?.line).toBe("3 picks: after");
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
  expect(p.screen.state?.answer?.findings).toBe("the project has no needs file. Write it");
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
  expect(p.runner.of("pick").map((c) => c.values)).toEqual([{ ...PICKS, seen: "b".repeat(64) }]);
  expect(p.runner.of("pick-preview").length).toBe(2);
  expect(p.view.pickFlow?.state?.stage).toBe("preview");
  expect(p.view.pickFlow?.state?.answer?.findings).toBe(words + " The new preview is below. Press Keep to write it.");
  expect(p.view.selected).toBe("stick");
  expect(p.runner.of("needs").length).toBe(1);
});
