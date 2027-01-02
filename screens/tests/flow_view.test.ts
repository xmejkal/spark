// story: story-one-next-step
// story: story-see-what-comes-next
import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { BuildView } from "../src/build_view";
import { CheckView } from "../src/check_view";
import { designBody } from "../src/design_check_view";
import { FlowView } from "../src/flow_view";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { isDeveloper, ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";
import { MAKER_MODE } from "../src/maker_mode";
import { doc, El } from "./fake_dom";

const tools: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;
const WORDS = { refused: "Not passed on.", homeStations: "Where the project stands", homeNext: "NEXT", homeDev: "For developers", homeDrawer: "Your drawer", home: "Home", noLine: "No line here.", yesSays: "{effects}: {project}", cancel: "Cancel", yes: "Yes", buildRun: "Build" };

const STATIONS = [
  { phase: "idea", place: "done", note: null, name: "Idea", shown_mark: "✓", word: "ok", note_says: null, said: ": done, ok" },
  { phase: "requirements", place: "done", note: "no-picks", name: "Parts list", shown_mark: "✓", word: "ok", note_says: "no needs or picks behind it", said: ": done, ok" },
  { phase: "build", place: "now", note: null, name: "Board files", shown_mark: "○", word: "not started", note_says: null, said: ": now, not started" },
  { phase: "deploy", place: "later", note: null, name: "On the board", shown_mark: "○", word: "not started", note_says: null, said: ": later, not started" },
];
const UNBUILT = [{ key: "pcb", name: "PCB", said: "not built" }];
// P1770: the Perfboard station with no perfboard in the layout record (a note, no step), and the steps the server pressed for the Wiring and the Perfboard stations
const NO_PERFBOARD = { key: "perfboard", name: "Perfboard", place: "later", said: ": none yet", note_says: "No perfboard yet: ask Claude to add one to the layout record.", step: null }; // P1791: with no fresh build its note is the Wiring station's
const ADD_STEP = { op: "add-surface", label: "Add a perfboard", argv: [], why: "keep this surface", effects: ["reads", "writes"], needs_yes: false, pressable: true, values: {} };
const ADD_PERFBOARD = { ...NO_PERFBOARD, note_says: "No perfboard yet.", step: ADD_STEP };
const LAYOUT_STEP = { op: "show-layout", label: "Show the layout", argv: [], why: "draw the board", effects: ["reads"], needs_yes: false, pressable: true, values: {} };
const WIRING = { phase: "breadboard", place: "later", note: null, name: "Wiring", shown_mark: "○", word: "not started", note_says: null, said: ": later, not started" };
const HELD = { key: "perfboard", name: "Perfboard", place: "later", said: ": in the layout record", note_says: null, step: { ...LAYOUT_STEP, values: { surface: "perfboard" } } };
// the page's own words, as the --web server sends them: `says_on_page` and `heading_on_page` are already in the place of `says` and `heading` (P1733)
const BUILD_SAYS = "Build the board. It takes seconds and costs nothing. Use the button.";
const flow = (next: unknown[], now: Record<string, unknown> = { phase: "build", says: BUILD_SAYS, heading: "NOW (build)", design_checks: null },
  stations: unknown[] = STATIONS, perfboard: unknown = NO_PERFBOARD): RunResult => ({
  ok: true, text: "",
  structured: { op: "show-flow", status: "ok", data: { title: "Button light", guide: { now, stations, perfboard, no_open_phase: null, unbuilt: UNBUILT } }, next },
});
const withGoal = (result: RunResult, goal: unknown): RunResult => ({ ...result, structured: { ...(result.structured as Record<string, any>), data: { ...(result.structured as Record<string, any>).data, goal } } });
const BUILD_STEP = { op: "build-board", argv: [], why: "Build the board", effects: ["writes"], needs_yes: false, pressable: true, values: {} }; // the server decides what is pressable (P1738)

class Fake implements OperationRunner {
  calls: string[] = [];
  constructor(private answers: Record<string, RunResult>) {}
  available = () => true;
  onChanged = () => {};
  async run(op: string): Promise<RunResult> {
    this.calls.push(op);
    return this.answers[op] ?? { ok: true, structured: { op, status: "ok", data: {}, next: [] }, text: "" };
  }
}

function home(answers: Record<string, RunResult>, maker = true) {
  const runner = new Fake(answers);
  const root = new El("section");
  root.attached = true;
  root.dataset = { ...WORDS };
  const views: Record<string, ToolView> = { "build-board": new BuildView(), "check-design": new CheckView("check-design", "design", designBody, true) };
  if (maker) views["show-flow"] = new FlowView();
  const screen: ToolScreen = new ToolScreen({
    runner, tools, views, draw: () => {}, refused: WORDS.refused,
    mode: maker ? MAKER_MODE : undefined,
    render: (state) => screen.viewFor(state.tool.name).paint(doc, root as unknown as HTMLElement, state, screen, tools),
  });
  return { runner, root, screen };
}
const settle = async () => { for (let i = 0; i < 20; i++) await Promise.resolve(); };
const homes = (root: El) => root.withData("home").filter((e) => e !== root); // the root holds the word, the button holds `data-home`
const texts = (root: El) => root.all().map((e) => e.textContent);

test("the home draws the title, a row for each station with its mark, name, word and note, and no raw data", async () => {
  const p = home({ "show-flow": flow([BUILD_STEP]) });
  p.screen.open("show-flow");
  await settle();
  expect(p.root.find("home-title")[0].textContent).toBe("Button light");
  const rows = p.root.all().filter((e) => e.name === "li");
  expect(rows.map((row) => row.children.map((c) => c.textContent))).toEqual([
    ["✓", "Idea", ": done, ok"], ["✓", "Parts list", ": done, ok", "no needs or picks behind it"], ["○", "Board files", ": now, not started"],
    ["○", "On the board", ": later, not started"], ["", "Perfboard", ": none yet", NO_PERFBOARD.note_says], ["", "PCB", " not built"]]);
  expect(p.root.all().filter((e) => e.name === "ol")[0].className).toBe("stations"); // the published page's markup, with no list numbers of its own
  expect(rows[2].attrs.get("aria-current")).toBe("step");
  expect(rows[2].dataset).toEqual({ phase: "build", place: "now" });
  expect(rows[0].attrs.has("aria-current")).toBe(false);
  expect([rows[4].has("unbuilt"), rows[4].dataset, rows[5].has("unbuilt")]).toEqual([false, { board: "perfboard", place: "later" }, true]); // P1770: dashed by its place, not dotted
  expect(p.root.all().some((e) => e.name === "dl" || e.name === "select" || e.name === "form")).toBe(false);
  expect(texts(p.root).some((t) => t.includes("{"))).toBe(false);
  expect(p.root.find("home-dev")[0].attrs.get("href")).toBe("?dev");
});

test("the home's Your drawer button opens the drawer at once (P1769)", async () => {
  const p = home({ "show-flow": flow([BUILD_STEP]) });
  p.screen.open("show-flow");
  await settle();
  const drawer = p.root.find("home-drawer")[0];
  expect([drawer.name, drawer.textContent]).toEqual(["button", "Your drawer"]);
  drawer.click();
  await settle();
  expect([p.screen.state?.tool.name, p.runner.calls.at(-1)]).toEqual(["drawer", "drawer"]);
});

test("the home draws the now's own sentence and heading, with no actor and no chat in them", async () => {
  const p = home({ "show-flow": flow([BUILD_STEP]) });
  p.screen.open("show-flow");
  await settle();
  expect([p.root.find("next")[0].children[0].textContent, p.root.find("next")[0].textContent]).toEqual(["NEXT", " " + BUILD_SAYS]);
  expect(p.root.find("now")[0].children[0].children[0].textContent).toBe("NOW (build)");
  expect(p.root.find("home-step")[0].textContent).toBe("Build the board");
  expect(texts(p.root).join(" ")).not.toMatch(/by claude|in the chat/);
});

test("P1118: a now.open_questions is one p.open-questions in the NOW box, after the design checks, and none draws no element", async () => {
  const now = { phase: "build", says: BUILD_SAYS, heading: "NOW (build)", design_checks: "The design checks found problems.", open_questions: "A question that spark asked may still wait on your reply." };
  const p = home({ "show-flow": flow([BUILD_STEP], now) });
  p.screen.open("show-flow");
  await settle();
  const box = p.root.find("now")[0];
  expect(box.children.map((child: any) => child.className)).toEqual(["", "next", "design-checks", "open-questions"]);
  expect(p.root.find("open-questions")[0].textContent).toBe("A question that spark asked may still wait on your reply.");
  const none = home({ "show-flow": flow([BUILD_STEP]) });
  none.screen.open("show-flow");
  await settle();
  expect(none.root.find("open-questions")).toEqual([]);
});

test("the home's button says the step's short label, and the step's own why when it has none", async () => {
  const long = "breadboard.md lists changes under Changes since. Claude runs the free checks.";
  const labelled = home({ "show-flow": flow([{ ...BUILD_STEP, why: long, label: "Run the free checks" }]) });
  labelled.screen.open("show-flow");
  await settle();
  expect(labelled.root.find("home-step")[0].textContent).toBe("Run the free checks");
  const plain = home({ "show-flow": flow([{ ...BUILD_STEP, why: long }]) });
  plain.screen.open("show-flow");
  await settle();
  expect(plain.root.find("home-step")[0].textContent).toBe(long);
});

test("P1790: the home's first step, Check the design, is a button that reaches the yes card of the design checks", async () => {
  const design = { op: "check-design", argv: [], why: "The design checks first", label: "Check the design", effects: ["reads", "writes"], needs_yes: false, pressable: true, values: {} };
  const p = home({ "show-flow": flow([design, { ...BUILD_STEP, op: "check-firmware", label: "Check the firmware" }]) });
  p.screen.open("show-flow");
  await settle();
  expect(p.root.find("home-step").map((b) => b.textContent)).toEqual(["Check the design"]);
  p.root.find("home-step")[0].click();
  await settle();
  expect([p.screen.state?.tool.name, p.screen.state?.stage]).toEqual(["check-design", "yes"]);
});

test("one press of the home's button reaches the yes card of the build, and the build has not run", async () => {
  const p = home({ "show-flow": flow([BUILD_STEP]) });
  p.screen.open("show-flow");
  await settle();
  p.root.find("home-step")[0].click();
  await settle();
  expect(p.screen.state?.tool.name).toBe("build-board");
  expect(p.screen.state?.stage).toBe("yes");
  expect(p.runner.calls).toEqual(["show-flow"]);
});

test("a step for the person's own terminal is a line card with its line, and no button", async () => {
  const look = { op: "look", argv: [], why: "Look at the board", line: "python3 look.py", needs_person: true };
  const p = home({ "show-flow": flow([look], { phase: "deploy", says: "Plug the board in." }) });
  p.screen.open("show-flow");
  await settle();
  expect(p.root.find("home-step")).toEqual([]);
  expect(p.root.find("line-card")[0].all().find((e) => e.name === "code")?.textContent).toBe("python3 look.py");
});

test("a step whose op has no view of its own is a line card with the shell's no-line words, never a form", async () => {
  const pick = { op: "pick", argv: [], why: "Pick the soil sensor", effects: ["writes"] };
  const p = home({ "show-flow": flow([pick]) });
  p.screen.open("show-flow");
  await settle();
  expect(p.root.find("home-step")).toEqual([]);
  expect(p.root.find("line-card")[0].find("no-line")[0].textContent).toBe("No line here.");
  expect([p.root.find("next")[0].children[0].textContent, p.root.find("next")[0].textContent]).toEqual(["NEXT", " " + BUILD_SAYS]); // no button is drawn, so the sentence names Claude
});

test("the maker mode draws a Home button and no tool menu, no op name and no form; the developer mode keeps all three", async () => {
  const maker = home({});
  maker.screen.open("make-picture");
  await settle();
  const all = maker.root.all();
  expect(all.some((e) => e.name === "select" || e.name === "h2" || e.name === "form" || e.name === "dl")).toBe(false);
  expect(homes(maker.root).length).toBe(1);
  homes(maker.root)[0].click(); // Home opens the home view
  await settle();
  expect(maker.screen.state?.tool.name).toBe("show-flow");
  const dev = home({}, false);
  dev.screen.open("make-picture");
  await settle();
  const names = dev.root.all().map((e) => e.name);
  expect(names).toContain("select");
  expect(names).toContain("h2");
  expect(names).toContain("form");
});

test("?dev is the developer mode, whatever else the address says", () => {
  expect([isDeveloper(""), isDeveloper("?surface=breadboard"), isDeveloper("?dev"), isDeveloper("?dev&surface=breadboard"), isDeveloper("?surface=perfboard&dev=1")]).toEqual([false, false, true, true, true]);
});

test("a press that names a tool runs it at once when no field is required, and a tool with a required field keeps its form", async () => {
  const p = home({});
  p.screen.open("build-board", true);
  expect(p.screen.state?.stage).toBe("yes"); // its one field, firmware, is optional
  p.screen.open("build-board");
  expect(p.screen.state?.stage).toBe("form"); // a plain open stops at a form that has a field
  p.screen.open("run-scenario", true);
  expect(p.screen.state?.stage).toBe("form"); // scenario is required
});

test("the board alone: the maker's view of show-layout holds no form and no data", async () => {
  const runner = new Fake({ "show-layout": { ok: true, structured: { op: "show-layout", status: "ok", data: { holes: [1] }, next: [] }, text: "" } });
  const root = new El("section");
  root.dataset = { ...WORDS };
  const screen: ToolScreen = new ToolScreen({
    runner, tools, draw: () => {}, refused: "x", mode: MAKER_MODE,
    render: (state) => screen.viewFor(state.tool.name).paint(doc, root as unknown as HTMLElement, state, screen, tools),
  });
  screen.open("show-layout", true);
  await settle();
  expect(runner.calls).toEqual(["show-layout"]);
  expect(root.all().some((e) => e.name === "form" || e.name === "dl" || e.name === "h2" || e.name === "select")).toBe(false);
  expect(homes(root).length).toBe(1);
});

test("in an answer's steps, an op with no view of its own is a line card in the maker mode and a button in the developer mode, and no raw data row is drawn in the maker mode", async () => {
  const answer: RunResult = { ok: true, text: "", structured: { op: "make-picture", status: "ok", data: { part_id: "led" }, next: [{ op: "pick", argv: [], why: "Pick a part", effects: ["writes"], pressable: true, values: {} }] } };
  const maker = home({ "make-picture": answer });
  maker.screen.open("make-picture", true);
  await settle();
  expect(maker.root.find("line-card").length).toBe(1);
  expect(maker.root.find("rows").length).toBe(0);
  const dev = home({ "make-picture": answer }, false);
  dev.screen.open("make-picture", true);
  await settle();
  expect(dev.root.find("line-card").length).toBe(0);
  expect(dev.root.all().filter((e) => e.name === "button" && e.textContent === "Pick a part").length).toBe(1);
  expect(dev.root.find("rows").length).toBe(1);
});

test("a step that needs the person is a button when the server says it is pressable, and its values open the tool (P1738)", async () => {
  const step = { ...BUILD_STEP, needs_person: true, values: { keep: "kept" } };
  const p = home({ "show-flow": flow([step]) });
  p.screen.open("show-flow");
  await settle();
  expect(p.root.find("line-card")).toEqual([]);
  p.root.find("home-step")[0].click();
  await settle();
  expect([p.screen.state?.tool.name, p.screen.state?.stage]).toEqual(["build-board", "yes"]);
  expect(p.screen.state?.card?.values).toContain("kept");
  expect(p.runner.calls).toEqual(["show-flow"]); // the build has not run: the yes card is first
});

// P1770: a station that holds a step the server pressed is a button
const wired = (perfboard: unknown, step: unknown = LAYOUT_STEP) => flow([BUILD_STEP], undefined, [...STATIONS, { ...WIRING, step }], perfboard);
const stationButtons = (root: El) => root.find("station-step");

test("a click on the Wiring station's button opens show-layout with its values, and on the Perfboard's with its surface (P1770)", async () => {
  const p = home({ "show-flow": wired(HELD) });
  p.screen.open("show-flow");
  await settle();
  const buttons = stationButtons(p.root);
  expect(buttons.map((b) => [b.name, b.children.map((c) => c.textContent)])).toEqual([
    ["button", ["○", "Wiring", ": later, not started", "Show the layout"]], ["button", ["", "Perfboard", ": in the layout record", "Show the layout"]]]);
  const opened: unknown[] = [];
  const open = p.screen.open.bind(p.screen);
  p.screen.open = (op: string, run?: boolean, values?: unknown) => { opened.push([op, run, values]); return open(op, run, values as never); };
  buttons[0].click();
  buttons[1].click();
  expect(opened).toEqual([["show-layout", true, {}], ["show-layout", true, { surface: "perfboard" }]]);
});

test("P1257: the goal is one p.home-goal right after the title, and a null goal draws none", async () => {
  const goal = "A lamp that turns on when I press the button.";
  const p = home({ "show-flow": withGoal(flow([BUILD_STEP]), goal) });
  p.screen.open("show-flow");
  await settle();
  const [title, line] = p.root.children;
  expect([title.name, title.className, line.name, line.className, line.textContent]).toEqual(["h2", "home-title", "p", "home-goal", goal]);
  const none = home({ "show-flow": withGoal(flow([BUILD_STEP]), null) });
  none.screen.open("show-flow");
  await settle();
  expect(none.root.find("home-goal")).toEqual([]);
});

test("a click on the Parts station opens the needs screen at once (P1823)", async () => {
  const PARTS = { phase: "parts", place: "done", note: null, name: "Parts", shown_mark: "✓", word: "ok", note_says: null, said: ": done, ok",
    step: { op: "needs", label: "Show the needs", argv: [], why: "w", effects: ["reads"], needs_yes: false, pressable: true, values: {} } };
  expect(tools.map((t) => t.name)).toContain("needs"); // the listed tools hold the needs tool, with no required field
  const p = home({ "show-flow": flow([BUILD_STEP], undefined, [...STATIONS, PARTS], NO_PERFBOARD) });
  p.screen.open("show-flow");
  await settle();
  const opened: unknown[] = [];
  const open = p.screen.open.bind(p.screen);
  p.screen.open = (op: string, run?: boolean, values?: unknown) => { opened.push([op, run, values]); return open(op, run, values as never); };
  const buttons = stationButtons(p.root);
  expect(buttons.map((b) => b.children.map((c) => c.textContent))).toEqual([["✓", "Parts", ": done, ok", "Show the needs"]]);
  buttons[0].click();
  expect(opened).toEqual([["needs", true, {}]]);
});

test("a pressable station's button ends in the step's label as a .station-go line, and a station with none has no such line (P1831)", async () => {
  const FIRMWARE = { phase: "firmware", place: "later", note: null, name: "Firmware", shown_mark: "?", word: "not checked", note_says: null, said: ": later, not checked",
    step: { op: "check-firmware", label: "Check the firmware", argv: [], why: "w", effects: ["reads", "runs", "writes"], needs_yes: false, pressable: true, values: {} } };
  const p = home({ "show-flow": flow([BUILD_STEP], undefined, [...STATIONS, FIRMWARE, { ...WIRING, step: null }], NO_PERFBOARD) });
  p.screen.open("show-flow");
  await settle();
  const lines = p.root.find("station-go");
  expect(lines.map((e) => e.textContent)).toEqual(["Check the firmware"]);
  expect(lines[0].name).toBe("span");
  expect(stationButtons(p.root).map((b) => b.find("station-go").length)).toEqual([1]);
});

test("a station whose step is not pressable, or whose op is not listed, or that holds none, is no button (P1770)", async () => {
  for (const [step, perfboard] of [[{ ...LAYOUT_STEP, pressable: false }, { ...HELD, step: { ...LAYOUT_STEP, pressable: false } }],
                                    [{ ...LAYOUT_STEP, op: "not-a-tool" }, { ...HELD, step: { ...LAYOUT_STEP, op: "not-a-tool" } }], [null, NO_PERFBOARD]]) {
    const p = home({ "show-flow": wired(perfboard, step) });
    p.screen.open("show-flow");
    await settle();
    expect(stationButtons(p.root)).toEqual([]);
  }
});

test("with no perfboard after a fresh build the station's add step is a button that opens add-surface with go (P1791)", async () => {
  const p = home({ "show-flow": wired(ADD_PERFBOARD) });
  p.screen.open("show-flow");
  await settle();
  const opened: unknown[] = [];
  const open = p.screen.open.bind(p.screen);
  p.screen.open = (op: string, run?: boolean, values?: unknown) => { opened.push([op, run, values]); return open(op, run, values as never); };
  const buttons = stationButtons(p.root);
  expect(buttons.map((b) => b.children.map((c) => c.textContent))).toEqual([["○", "Wiring", ": later, not started", "Show the layout"], ["", "Perfboard", ": none yet", "No perfboard yet.", "Add a perfboard"]]);
  buttons[1].click();
  expect(opened).toEqual([["add-surface", true, {}]]);
});

test("with no perfboard the station shows its note and no button, dashed by data-place and not the unbuilt class (P1770)", async () => {
  const p = home({ "show-flow": wired(NO_PERFBOARD, null) });
  p.screen.open("show-flow");
  await settle();
  const li = p.root.all().filter((e) => e.name === "li" && e.dataset.board === "perfboard")[0];
  expect([li.dataset.place, li.has("unbuilt"), li.find("note")[0].textContent, stationButtons(p.root)]).toEqual(["later", false, NO_PERFBOARD.note_says, []]);
});

// P1794: a could-not-run show-flow came to the page as an error, and its envelope is the partial: the home still draws from it
const cnr = (structured?: Record<string, unknown>): RunResult => ({ ok: false, refused: false, finding: "the build phase could not run", code: "could-not-run", structured });

test("a could-not-run answer that holds a home still draws the home, and no refusal line (P1794)", async () => {
  const ok = flow([BUILD_STEP]);
  const p = home({ "show-flow": cnr({ ...(ok as { structured: Record<string, unknown> }).structured, status: "could-not-run" }) });
  p.screen.open("show-flow");
  await settle();
  expect(p.root.find("refusal")).toEqual([]);
  expect(p.root.find("home-title")[0].textContent).toBe("Button light");
  expect(p.root.all().filter((e) => e.name === "li").length).toBe(6);
  expect(p.root.find("now")[0].children[0].children[0].textContent).toBe("NOW (build)");
  expect(p.root.find("home-drawer").length).toBe(1);
});

test("a ? station reads its name, said and note, and the hidden ? mark is not read (P1794)", async () => {
  const unran = { phase: "build", place: "done", note: "no-simulation", name: "Board files", shown_mark: "?", word: "could-not-run", note_says: "no simulation", said: ": done" };
  const ok = flow([BUILD_STEP], undefined, [unran]);
  const p = home({ "show-flow": cnr({ ...(ok as { structured: Record<string, unknown> }).structured, status: "could-not-run" }) });
  p.screen.open("show-flow");
  await settle();
  const row = p.root.all().filter((e) => e.name === "li" && e.dataset.phase === "build")[0];
  expect(row.children.filter((c) => !c.attrs.has("aria-hidden")).map((c) => c.textContent)).toEqual(["Board files", ": done", "no simulation"]);
  expect(row.children[0].attrs.get("aria-hidden")).toBe("true");
});

test("a refusal with no structured answer keeps its line and draws no station (P1794)", async () => {
  const p = home({ "show-flow": cnr() });
  p.screen.open("show-flow");
  await settle();
  expect(p.root.find("refusal")[0].textContent).toBe("the build phase could not run");
  expect(p.root.all().some((e) => e.name === "li")).toBe(false);
});

test("an envelope with no guide keeps the refusal line (P1794)", async () => {
  const p = home({ "show-flow": cnr({ op: "show-flow", status: "could-not-run", data: { title: "x" }, next: [] }) });
  p.screen.open("show-flow");
  await settle();
  expect(p.root.find("refusal")[0].textContent).toBe("the build phase could not run");
  expect(p.root.all().some((e) => e.name === "li")).toBe(false);
});
