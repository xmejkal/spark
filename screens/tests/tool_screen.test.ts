import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { FakeOperationRunner, type RunResult } from "../src/operation_runner";
import { GENERIC, menuOf, outcomeLine, paintScreen, pressOf, ToolScreen, type ListedTool, type ScreenState, type ToolView } from "../src/tool_screen";
import { HOME_TOOL, MAKER_MODE, setView } from "../src/maker_mode";
import { isRefusedMove } from "../src/move_envelope";
import { yesCardOf, yesWords } from "../src/yes_card";
import { doc, El } from "./fake_dom";

// The real tool list of `python -m spark_mcp --web` (tests/test_screens_contract.py keeps it current).
const tools: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;
const ok = (op: string, more: Record<string, unknown> = {}): RunResult => ({ ok: true, structured: { op, status: "ok", data: {}, next: [], ...more }, text: "" });

function screenOf(answers: Record<string, RunResult>) {
  const runner = new FakeOperationRunner(answers);
  const states: ScreenState[] = [];
  const drawn: unknown[] = [];
  const drawnWith: Record<string, unknown>[] = [];
  const screen = new ToolScreen({ runner, tools, render: (state) => states.push(state), draw: (result, values) => { drawn.push(result); drawnWith.push(values); }, refused: "Not passed on.", home: HOME_TOOL, isRefused: isRefusedMove });
  return { runner, states, drawn, drawnWith, screen, last: () => states[states.length - 1] };
}

test("the press of each tool comes from the tool list alone: a read runs, a previewed write previews, any other write asks yes", () => {
  expect(pressOf("show-flow", tools)).toBe("read");
  expect(pressOf("run-scenario", tools)).toBe("read"); // its const dry run is a read
  expect(pressOf("deploy", tools)).toBe("yes"); // P1738: deploy's widest dry run, with no_simulation, runs the compile check, so its hints ask first
  for (const name of ["needs-set", "pick", "requirements", "edit-layout", "add-surface"]) expect(pressOf(name, tools)).toBe("preview");
  for (const name of ["build-board", "check-firmware", "init-project", "look"]) expect(pressOf(name, tools)).toBe("yes");
  expect(menuOf(tools)).not.toContain("needs-set-preview");
  expect(menuOf(tools)).toContain("needs-set");
  expect(menuOf(tools)).toContain("deploy"); // P1692: served as its dry run alone
});

test("the journey opens on show-flow and, with nothing to fill in, runs it at once", async () => {
  const s = screenOf({ "show-flow": ok("show-flow", { next: [{ op: "build-board", argv: [], why: "Build the board", pressable: true, values: {} }] }) });
  s.screen.open(HOME_TOOL);
  await Promise.resolve();
  await Promise.resolve();
  expect(s.runner.calls).toEqual([{ op: "show-flow", values: {} }]);
  expect(s.last().stage).toBe("answer");
  expect(s.last().answer?.steps[0].button).toBe(true);
});

test("a previewed write runs its preview, and Keep runs the write with the same values", async () => {
  const s = screenOf({ "needs-set-preview": ok("needs-set"), "needs-set": ok("needs-set") });
  s.screen.open("needs-set");
  expect(s.last().stage).toBe("form");
  const items = [{ id: "light", does: "indicate", what: "light" }];
  await s.screen.submit({ project_and_items: JSON.stringify(items) });
  expect(s.runner.calls).toEqual([{ op: "needs-set-preview", values: { project_and_items: [items] } }]);
  expect(s.last().stage).toBe("preview");
  await s.screen.keep();
  expect(s.runner.calls[1]).toEqual({ op: "needs-set", values: { project_and_items: [items], seen: "", yes_to: "needs-set" } }); // P1696: a preview with no fingerprint sends an empty seen, which Python refuses
  expect(s.last().stage).toBe("answer");
});

test("a preview that does not stand offers no Keep", async () => {
  const s = screenOf({ "needs-set-preview": ok("needs-set", { status: "problems" }) });
  s.screen.open("needs-set");
  await s.screen.submit({ project_and_items: "[]" });
  expect(s.last().stage).toBe("answer");
  await s.screen.keep();
  expect(s.runner.calls.length).toBe(1);
});

test("a write with no preview shows its yes card first, runs only on Yes, and Cancel runs nothing", async () => {
  const s = screenOf({ "check-firmware": ok("check-firmware") });
  s.screen.open("check-firmware");
  await Promise.resolve();
  expect(s.last().stage).toBe("yes");
  expect(s.last().card).toEqual(yesCardOf(tools.find((tool) => tool.name === "check-firmware")!, {}));
  expect(s.runner.calls).toEqual([]);
  s.screen.cancel();
  expect(s.runner.calls).toEqual([]);
  s.screen.open("check-firmware");
  await Promise.resolve();
  await s.screen.yes();
  expect(s.runner.calls).toEqual([{ op: "check-firmware", values: { yes_to: "check-firmware" } }]);
});

test("P1761: the board gets the values the screen ran with, so its re-read asks the same surface", async () => {
  const s = screenOf({ "show-layout": ok("show-layout", { data: { svg: "<svg/>" } }) });
  s.screen.open("show-layout");
  await s.screen.submit({ surface: "perfboard" });
  expect(s.drawnWith[0]?.surface).toBe("perfboard");
});

test("P1980: a reload at ?surface= opens show-layout on that surface through the screen, which runs it and draws it with its notes and steps", async () => {
  const note = { subject: "breadboard.md", code: "sheet_stale", sentence: "The wiring sheet is out of date. Build the board again." };
  const s = screenOf({ "show-layout": ok("show-layout", { data: { svg: "<svg/>" }, notes: [note], next: [{ op: "build-board", argv: [], why: "Build the board", pressable: true, values: {} }] }) });
  s.screen.open("show-layout", true, { surface: "perfboard" });
  await Promise.resolve();
  await Promise.resolve();
  expect(s.runner.calls).toEqual([{ op: "show-layout", values: { surface: "perfboard" } }]);
  expect(s.drawnWith[0]?.surface).toBe("perfboard");
  expect(s.last().answer?.notes.length).toBe(1);
  expect(s.last().answer?.steps[0].button).toBe(true);
});

test("P1980: took puts a write's notes and steps in place of the shown ones, minus the step of the screen's own tool", async () => {
  const note = { subject: "breadboard.md", sentence: "The wiring sheet is out of date. Press Build the board." };
  const step = (op: string) => ({ op, argv: [], why: op, pressable: true, values: {} });
  const s = screenOf({ "show-layout": ok("show-layout", { data: { svg: "<svg/>" } }) });
  s.screen.open("show-layout", true, {});
  await Promise.resolve();
  await Promise.resolve();
  expect(s.last().answer?.notes).toEqual([]);
  s.screen.took({ op: "edit-layout", status: "ok", notes: [note], next: [step("show-layout"), step("build-board")] }); // a Keep
  expect(s.last().answer?.notes).toEqual(["breadboard.md: " + note.sentence]);
  expect(s.last().answer?.steps.map((one) => [one.op, one.button])).toEqual([["build-board", true]]);
  s.screen.took({ op: "undo-layout-edit", status: "ok", next: [step("show-layout")] }); // an Undo or a Redo that leaves the sheet current
  expect([s.last().answer?.notes, s.last().answer?.steps]).toEqual([[], []]);
});

test("P1980: a refused show-layout that still offers the build shows it as a button, beside the refusal's words once", async () => {
  const root = new El("section");
  root.attached = true;
  const refused: RunResult = { ok: false, refused: false, finding: "The build is from other requirements. Press Build the board.",
    structured: { op: "show-layout", status: "could-not-run", data: null, next: [{ op: "build-board", argv: [], why: "Build the board", label: "Build the board", pressable: true, values: {} }] } };
  const s = screenOf({ "show-layout": refused });
  s.screen.open("show-layout", true, {});
  for (let i = 0; i < 10; i++) await Promise.resolve();
  paintScreen(doc, root as unknown as HTMLElement, s.last(), s.screen, tools);
  expect(root.all().filter((e) => e.textContent.includes("Press Build the board.")).length).toBeGreaterThan(0);
  root.all().find((e) => e.name === "button" && e.textContent === "Build the board")!.click();
  expect(s.screen.state!.tool.name).toBe("build-board");
});

test("a tool that an App draws hands its answer to the board too; a refusal shows the finding or the shell's words", async () => {
  const s = screenOf({ "show-layout": ok("show-layout", { data: { svg: "<svg/>" } }), "show-flow": { ok: false, refused: false, finding: "No project." } });
  s.screen.open("show-layout");
  await s.screen.submit({});
  expect(s.drawn.length).toBe(1);
  expect(s.last().answer?.data).toEqual([]); // the board shows its scene, not the journey
  s.screen.open("show-flow");
  await Promise.resolve();
  await Promise.resolve();
  expect(s.last().refusal).toBe("No project.");
  s.screen.open("needs");
  await Promise.resolve();
  await Promise.resolve();
  expect(s.last().refusal).toBe("Not passed on.");
});

test("a bad JSON text refuses in the form and runs nothing", async () => {
  const s = screenOf({});
  s.screen.open("needs-set");
  await s.screen.submit({ project_and_items: "[{" });
  expect([s.last().stage, s.runner.calls.length]).toEqual(["form", 0]);
  expect(s.last().refusal).toContain("project_and_items");
});

test("P1758: the outcome line says could not run in words, and keeps the code word of a status the shell has no word for", () => {
  const words = { outcomeRan: "spark answers: {status}", statusCouldNotRun: "could not run" };
  const of = (status: string) => outcomeLine(words, { answer: { status }, outcome: "ran" } as unknown as ScreenState);
  expect([of("could-not-run"), of("ok"), of("problems")]).toEqual(["spark answers: could not run", "spark answers: ok", "spark answers: problems"]);
});

test("P1966: a drawn answer that ran ok has no outcome line; a problem, a write and an undrawn run keep theirs", () => {
  const words = { outcomeRan: "spark answers: {status}", outcomeWritten: "Done. spark answers: {status}" };
  const drawn = { _meta: { ui: { resourceUri: "ui://viewer" } } };
  const of = (tool: object, status: string, outcome = "ran") => outcomeLine(words, { tool, answer: { status }, outcome } as unknown as ScreenState);
  expect([of(drawn, "ok"), of(drawn, "problems"), of(drawn, "ok", "written"), of({}, "ok")]).toEqual(
    [null, "spark answers: problems", "Done. spark answers: ok", "spark answers: ok"]);
});

test("after Keep the answer's own status heads the screen, in the shell's words of a write (P1688 fix pass, item 10)", async () => {
  const s = screenOf({ "needs-set-preview": ok("needs-set"), "needs-set": ok("needs-set") });
  s.screen.open("needs-set");
  await s.screen.submit({ project_and_items: "[]" });
  expect(s.last().outcome).toBe("previewed");
  await s.screen.keep();
  expect(s.last().outcome).toBe("written");
  const words = { outcomeWritten: "Done. spark answers: {status}" };
  expect(outcomeLine(words, s.last())).toBe("Done. spark answers: ok");
});

test("the yes card says the Operation's own effects and the project's name, not the description again (item 11)", async () => {
  const s = screenOf({});
  s.screen.open("build-board");
  await s.screen.submit({});
  const card = s.last().card!;
  expect([card.effects, card.project]).toEqual([["reads", "runs", "writes"], "button-light"]);
  expect(yesWords({ yesSays: "On {project}: it {effects}.", effectWrites: "writes files" }, card)).toBe("On button-light: it reads, runs, writes files.");
});

test("a new tool's screen clears the last tool's board (item 12)", () => {
  let cleared = 0;
  const screen = new ToolScreen({ runner: new FakeOperationRunner(), tools, render: () => {}, draw: () => {}, clear: () => cleared++, refused: "" });
  screen.open("build-board");
  screen.open("check-firmware");
  expect(cleared).toBe(2);
});

test("a data value with the mask's project placeholder shows the project's name (item 13)", async () => {
  const s = screenOf({ "needs": ok("needs", { data: { project: "<project>" } }) });
  s.screen.open("needs");
  await Promise.resolve();
  await Promise.resolve();
  expect(s.last().answer?.data[0].text).toBe("button-light");
});

test("on the journey alone the board's parts are inert and hidden from assistive tech, and back on the board view (item 14)", () => {
  const part = (id: string, tagName = "DIV") => {
    const attributes = new Map<string, string>();
    return { id, tagName, inert: false, attributes, setAttribute: (n: string, v: string) => void attributes.set(n, v), removeAttribute: (n: string) => void attributes.delete(n) };
  };
  const [journey, note, layer, moves, history, script] = [part("journey"), part("note"), part("note-layer"), part("moves"), part("history"), part("", "SCRIPT")];
  const body = { dataset: {} as Record<string, string | undefined>, children: [journey, note, layer, moves, history, script] };
  setView(body, "journey");
  expect([body.dataset.view, moves.inert, moves.attributes.get("aria-hidden"), history.inert]).toEqual(["journey", true, "true", true]);
  expect([journey.inert, journey.attributes.size, script.attributes.size]).toEqual([false, 0, 0]);
  expect([note.inert, layer.inert, note.attributes.size]).toEqual([false, false, 0]); // P2135: a note goes on any screen; the layer keeps its own aria-hidden
  setView(body, "board");
  expect([moves.inert, moves.attributes.has("aria-hidden")]).toEqual([false, false]);
});

// P1689 step 4a: a tool's own view, chosen by name, with a load that starts only after an ok answer.
function viewed(answers: Record<string, RunResult>) {
  const loads: Array<{ answer: string; isCurrent: () => boolean; redraw: () => void }> = [];
  const view: ToolView = { paint: () => {}, load: async (answer, _runner, isCurrent, redraw) => void loads.push({ answer: answer.op, isCurrent, redraw }) };
  const runner = new FakeOperationRunner(answers);
  const states: ScreenState[] = [];
  const screen = new ToolScreen({ runner, tools, render: (state) => states.push(state), draw: () => {}, refused: "", views: { needs: view } });
  return { screen, loads, states, view };
}
const settle = async () => {
  for (let i = 0; i < 4; i++) await Promise.resolve();
};

test("P1689: a tool with no view of its own has the generic one, and a listed one has its own", () => {
  const v = viewed({});
  expect(v.screen.viewFor("show-flow")).toBe(GENERIC);
  expect(v.screen.viewFor("needs")).toBe(v.view);
});

test("P1689: an ok answer of a tool with a view loads once; a problems answer, a refusal and a tool with no view load nothing", async () => {
  const v = viewed({ needs: ok("needs"), "show-flow": ok("show-flow") });
  v.screen.open("needs");
  await settle();
  expect(v.loads.map((l) => l.answer)).toEqual(["needs"]);
  v.screen.open("show-flow");
  await settle();
  expect(v.loads.length).toBe(1);
  const bad = viewed({ needs: ok("needs", { status: "problems" }) });
  bad.screen.open("needs");
  await settle();
  expect(bad.loads.length).toBe(0);
  const refused = viewed({ needs: { ok: false, refused: false, finding: "No." } });
  refused.screen.open("needs");
  await settle();
  expect(refused.loads.length).toBe(0);
});

test("P1689: after another tool opens, the load's isCurrent is false and its redraw paints nothing", async () => {
  const v = viewed({ needs: ok("needs"), "show-flow": ok("show-flow") });
  v.screen.open("needs");
  await settle();
  const [load] = v.loads;
  expect(load.isCurrent()).toBe(true);
  const before = v.states.length;
  load.redraw();
  expect(v.states.length).toBe(before + 1);
  v.screen.open("show-flow");
  await settle();
  expect(load.isCurrent()).toBe(false);
  const after = v.states.length;
  load.redraw();
  expect(v.states.length).toBe(after);
});

test("a runner that throws ends busy like a refusal, on the generic view too (P1690)", async () => {
  const runner = { available: () => true, onChanged: () => {}, run: async () => { throw new Error("boom"); } };
  const states: ScreenState[] = [];
  const screen = new ToolScreen({ runner, tools, render: (state) => states.push(state), draw: () => {}, refused: "Not passed on.", home: HOME_TOOL, isRefused: isRefusedMove });
  screen.open(HOME_TOOL);
  await Promise.resolve();
  await Promise.resolve();
  expect(states.map((state) => state.stage)).toContain("busy");
  expect([states[states.length - 1].stage, states[states.length - 1].refusal]).toEqual(["answer", "Not passed on."]);
});

test("a view hears its tool's call begin and end, also when the screen has moved on (P1690)", async () => {
  const told: string[] = [];
  const releases: Array<(r: RunResult) => void> = [];
  const runner = { available: () => true, onChanged: () => {}, run: () => new Promise<RunResult>((r) => releases.push(r)) };
  const view: ToolView = { paint: () => {}, began: () => told.push("began"), ended: (answer) => told.push("ended " + answer?.status) };
  const screen = new ToolScreen({ runner, tools, render: () => {}, views: { "show-flow": view }, draw: () => {}, refused: "x" });
  screen.open(HOME_TOOL);
  await Promise.resolve();
  screen.open("needs"); // moves on: the answer is stale for the screen
  releases[0](ok("show-flow"));
  for (let i = 0; i < 10; i++) await Promise.resolve();
  expect(told).toEqual(["began", "ended ok"]);
  expect(screen.state?.tool.name).toBe("needs");
});

test("P1700 PR 3: resume opens the home with no landing", async () => {
  const s = screenOf({ "show-flow": ok("show-flow") });
  s.screen.resume("build-board", null);
  await Promise.resolve();
  expect(s.runner.calls).toEqual([{ op: "show-flow", values: {} }]);
});

test("P1700 PR 3: resume with a landing opens the tool and runs it on that call, the runner asked for nothing", async () => {
  const told: string[] = [];
  const view: ToolView = { paint: () => {}, began: () => told.push("began"), ended: (answer) => told.push("ended " + answer?.status) };
  const runner = new FakeOperationRunner();
  const states: ScreenState[] = [];
  const screen = new ToolScreen({ runner, tools, render: (state) => states.push(state), views: { "build-board": view }, draw: () => {}, refused: "x" });
  screen.resume("build-board", Promise.resolve(ok("build-board")));
  expect(told).toEqual(["began"]);
  expect(states[states.length - 1].stage).toBe("busy");
  for (let i = 0; i < 10; i++) await Promise.resolve();
  expect(told).toEqual(["began", "ended ok"]);
  expect(states[states.length - 1].outcome).toBe("written");
  expect(runner.calls).toEqual([]);
});

test("P1700 PR 3: a held could-not-run result reaches the view as the partial answer", async () => {
  let partial: string | null = null;
  const view: ToolView = { paint: () => {}, ended: (_a, _r, _c, p) => { partial = p?.status ?? null; } };
  const screen = new ToolScreen({ runner: new FakeOperationRunner(), tools, render: () => {}, views: { "build-board": view }, draw: () => {}, refused: "x" });
  screen.resume("build-board", Promise.resolve({ ok: false, refused: false, finding: "No.", structured: { op: "build-board", status: "could-not-run", data: {}, next: [] } }));
  for (let i = 0; i < 10; i++) await Promise.resolve();
  expect(partial).toBe("could-not-run");
});

test("P1691: the flash-image yes card holds the server's fills, in order, and a tool with none holds []", () => {
  const flash = tools.find((tool) => tool.name === "flash-image")!;
  expect(yesCardOf(flash, {}).fills).toEqual([{ dest: "files", path: "firmware" }, { dest: "output", path: "sim/flash-with-firmware.bin" }]);
  expect(yesCardOf(tools.find((tool) => tool.name === "build-board")!, {}).fills).toEqual([]);
  expect(yesCardOf({ name: "x", _meta: { "spark/fills": ["not", "an object"] } }, {}).fills).toEqual([]);
});

test("a step's values open the screen: they go with the press under what the form sends, and a yes card names them (P1738)", async () => {
  const s = screenOf({ deploy: ok("deploy") });
  s.screen.open("deploy", true, { no_simulation: true, dry_run: true });
  expect(s.last().stage).toBe("yes"); // deploy's widest dry run runs the compile check: the tool list asks first
  expect(s.last().card?.values).toContain("no_simulation");
  await s.screen.yes();
  await s.screen.submit({ port: "/dev/cu.x" }); // a form press after it: the given values stay, the form's lay over them
  expect(s.screen.state?.stage).toBe("yes");
  await s.screen.yes();
  expect(s.runner.calls).toEqual([{ op: "deploy", values: { no_simulation: true, dry_run: true, yes_to: "deploy" } }, { op: "deploy", values: { no_simulation: true, dry_run: true, port: "/dev/cu.x", yes_to: "deploy" } }]);
  s.screen.open("deploy", true); // a screen opened with no values forgets the last step's
  await s.screen.yes();
  expect(s.runner.calls[2].values).toEqual({ dry_run: true, yes_to: "deploy" });
});

// P1696: Keep sends the preview's fingerprint as `seen`, and a write refused as changed since the preview shows the new preview under the refusal's words.
const FP1 = "1".repeat(64);
const FP2 = "2".repeat(64);
const STALE = (code: string) => ({ ok: true, structured: { op: "needs-set", status: "problems", data: null, problems: [{ code, sentence: "Not kept. The needs changed since this preview, so nothing was written.", fix: "The new preview is below. Press Keep to write it." }], unchecked: [] }, text: "" }) as RunResult;

function scripted(answer: (op: string, values: Record<string, unknown>, n: number) => RunResult) {
  const calls: Array<{ op: string; values: Record<string, unknown> }> = [];
  const runner = { available: () => true, onChanged: () => {}, calls, async run(op: string, values: Record<string, unknown>) { calls.push({ op, values }); return answer(op, values, calls.filter((c) => c.op === op).length); } };
  const states: ScreenState[] = [];
  const screen = new ToolScreen({ runner, tools, render: (state) => states.push(state), draw: () => {}, refused: "Not passed on.", home: HOME_TOOL, isRefused: isRefusedMove });
  return { runner, screen, last: () => states[states.length - 1] };
}
const ITEMS = [{ id: "light", does: "indicate", what: "light" }];

test("P1696: Keep sends the preview's fingerprint as seen, and the preview's own values never hold it", async () => {
  const s = scripted((op) => (op === "needs-set-preview" ? ok("needs-set", { data: { fingerprint: FP1 } }) : ok("needs-set")));
  s.screen.open("needs-set");
  await s.screen.submit({ project_and_items: JSON.stringify(ITEMS) });
  await s.screen.keep();
  expect(s.runner.calls).toEqual([{ op: "needs-set-preview", values: { project_and_items: [ITEMS] } }, { op: "needs-set", values: { project_and_items: [ITEMS], seen: FP1, yes_to: "needs-set" } }]);
});

test("P1696: a Keep refused as changed since the preview runs the preview again, shows the refusal's words above the new preview, and the next Keep sends the new fingerprint", async () => {
  const s = scripted((op, _v, n) => (op === "needs-set-preview" ? ok("needs-set", { data: { fingerprint: n === 1 ? FP1 : FP2 }, problems: [], unchecked: [], notes: [{ subject: null, sentence: "New plan." }] }) : n === 1 ? STALE("changed_since_preview") : ok("needs-set")));
  s.screen.open("needs-set");
  await s.screen.submit({ project_and_items: JSON.stringify(ITEMS) });
  await s.screen.keep();
  expect(s.runner.calls.map((c) => c.op)).toEqual(["needs-set-preview", "needs-set", "needs-set-preview"]);
  expect(s.runner.calls[2].values).toEqual({ project_and_items: [ITEMS] }); // the stale seen never goes into the preview
  expect(s.last().stage).toBe("preview");
  expect(s.last().outcome).toBe("previewed");
  expect(s.last().answer?.refused).toEqual(["Not kept. The needs changed since this preview, so nothing was written.", "The new preview is below. Press Keep to write it."]); // P1809: two lines, not one joined string
  expect(s.last().answer?.findings).toBeNull();
  await s.screen.keep();
  expect(s.runner.calls[3]).toEqual({ op: "needs-set", values: { project_and_items: [ITEMS], seen: FP2, yes_to: "needs-set" } });
});

test("P1809: a stale refusal whose new preview has problems keeps both: the strip's lines and the problems, with no Keep", async () => {
  const s = scripted((op, _v, n) => (op === "needs-set-preview" ? (n === 1 ? ok("needs-set", { data: { fingerprint: FP1 } }) : ok("needs-set", { status: "problems", problems: [{ sentence: "Held by x." }] })) : STALE("changed_since_preview")));
  s.screen.open("needs-set");
  await s.screen.submit({ project_and_items: "[]" });
  await s.screen.keep();
  expect([s.last().stage, s.last().answer?.refused?.length, s.last().answer?.findings]).toEqual(["answer", 1, "Held by x."]); // R1: no Keep, so only the sentence, never "Press Keep"
});

test("P1809: a drawn ?dev preview that the place check refuses has its words once, on the board, and not again in the journey's findings", async () => {
  const refused = { ok: true, structured: { op: "edit-layout", status: "problems", data: null, problems: [{ code: "occupied", sentence: "That hole is taken." }], unchecked: [] }, text: "" } as RunResult;
  const s = screenOf({ "edit-layout-preview": refused });
  s.screen.open("edit-layout");
  await s.screen.submit({ part: "K", pin: "A", hole: "a1" });
  expect(s.drawn.length).toBe(1);
  expect(s.last().answer?.findings).toBeNull();
});

test("P1809: an App-drawn preview (edit-layout) has no form Keep, the App's is the one, and a preview that is not drawn still has Keep", async () => {
  const s = screenOf({ "edit-layout-preview": ok("edit-layout", { data: { fingerprint: FP1 } }) });
  s.screen.open("edit-layout");
  await s.screen.submit({ part: "K", pin: "A", hole: "a1" });
  expect(s.drawn.length).toBe(1);
  expect(s.last().stage).toBe("answer");
  await s.screen.keep();
  expect(s.runner.calls.map((c) => c.op)).toEqual(["edit-layout-preview"]);
});

test("P1696: a refusal of another code, or a Keep with no fingerprint (an empty seen), shows the refusal and runs no preview", async () => {
  const other = scripted((op) => (op === "needs-set-preview" ? ok("needs-set", { data: { fingerprint: FP1 } }) : STALE("scene_changed")));
  other.screen.open("needs-set");
  await other.screen.submit({ project_and_items: "[]" });
  await other.screen.keep();
  expect(other.runner.calls.map((c) => c.op)).toEqual(["needs-set-preview", "needs-set"]);
  expect(other.last().stage).toBe("answer");
  const bare = scripted((op) => (op === "needs-set-preview" ? ok("needs-set") : ok("needs-set")));
  bare.screen.open("needs-set");
  await bare.screen.submit({ project_and_items: "[]" });
  await bare.screen.keep();
  expect(bare.runner.calls[1].values).toEqual({ project_and_items: [[]], seen: "", yes_to: "needs-set" }); // nothing proves the preview: an empty seen, which Python refuses
});

test("P1807 re-look: a field whose label is empty shows its help with no leading dash; a label keeps the dash", async () => {
  const { formOf } = await import("../src/tool_screen");
  const { doc, El } = await import("./fake_dom");
  const field = (label: string) => ({ name: "data", label, kind: "json" as const, options: [], required: true, wrap: false, item: null });
  const hintOf = (label: string) => (formOf(doc, { json: "JSON" }, [field(label)], "Go", () => {}) as unknown as InstanceType<typeof El>).find("hint")[0].textContent;
  expect(hintOf("")).toBe("JSON");
  expect(hintOf("Needs")).toBe(" — JSON");
});

test("P1854: a step's button in the generic view opens its tool on the person's ask", async () => {
  const root = new El("section");
  root.attached = true;
  const s = screenOf({ "show-flow": ok("show-flow", { next: [{ op: "build-board", argv: [], why: "Build the board", pressable: true, values: {} }] }) });
  s.screen.open(HOME_TOOL);
  for (let i = 0; i < 10; i++) await Promise.resolve();
  paintScreen(doc, root as unknown as HTMLElement, s.last(), s.screen, tools);
  root.all().find((e) => e.name === "button" && e.textContent === "Build the board")!.click();
  expect([s.screen.state!.tool.name, s.screen.state!.go]).toEqual(["build-board", true]);
});

test("P2146: the busy line of show-layout names the work with a bar; a tool with no such meta keeps its bare line", async () => {
  const said = tools.find((tool) => tool.name === "show-layout")!._meta!["spark/working_on_page"];
  expect(said).toBe("spark is planning the board: placing each part on its holes and joining the pins.");
  const busyOf = (name: string, paint = paintScreen as ToolView["paint"]) => {
    const root = new El("section");
    root.attached = true;
    const runner = new FakeOperationRunner();
    runner.run = () => new Promise(() => {}); // held: the page stays busy
    const states: ScreenState[] = [];
    const screen = new ToolScreen({ runner, tools, render: (state) => states.push(state), draw: () => {}, refused: "x" });
    screen.open(name, true, {});
    paint(doc, root as unknown as HTMLElement, states[states.length - 1], screen, tools);
    return root.all();
  };
  const layout = busyOf("show-layout");
  const maker = busyOf("show-layout", MAKER_MODE.fallback.paint); // the maker's page reaches the same line
  expect(maker.filter((e) => e.className === "status").map((e) => e.textContent)).toEqual([said]);
  expect(maker.filter((e) => e.className === "bar").length).toBe(1);
  expect(layout.filter((e) => e.className === "status").map((e) => e.textContent)).toEqual([said]);
  expect(layout.filter((e) => e.className === "bar").length).toBe(1);
  const flow = busyOf("show-flow");
  expect(flow.filter((e) => e.className === "status").map((e) => e.textContent)).toEqual(["Running…"]);
  expect(flow.filter((e) => e.className === "bar").length).toBe(0);
});
