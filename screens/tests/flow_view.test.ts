import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { BuildView } from "../src/build_view";
import { FlowView } from "../src/flow_view";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { isDeveloper, MAKER_MODE, ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";
import { doc, El } from "./fake_dom";

const tools: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;
const WORDS = { refused: "Not passed on.", homeStations: "Where the project stands", homeNext: "NEXT", homeDev: "For developers", home: "Home", noLine: "No line here.", yesSays: "{effects}: {project}", cancel: "Cancel", yes: "Yes", buildRun: "Build" };

const STATIONS = [
  { phase: "idea", place: "done", note: null, name: "Idea", shown_mark: "✓", word: "ok", note_says: null, said: ": done, ok" },
  { phase: "requirements", place: "done", note: "no-picks", name: "Parts list", shown_mark: "✓", word: "ok", note_says: "no needs or picks behind it", said: ": done, ok" },
  { phase: "build", place: "now", note: null, name: "Board files", shown_mark: "○", word: "not started", note_says: null, said: ": now, not started" },
  { phase: "deploy", place: "later", note: null, name: "On the board", shown_mark: "○", word: "not started", note_says: null, said: ": later, not started" },
];
const UNBUILT = [{ key: "perfboard", name: "Perfboard", said: "not built" }, { key: "pcb", name: "PCB", said: "not built" }];
// the page's own words, as the --web server sends them: `says_on_page` and `heading_on_page` are already in the place of `says` and `heading` (P1733)
const BUILD_SAYS = "Build the board. It takes seconds and costs nothing. Use the button.";
const flow = (next: unknown[], now: Record<string, unknown> = { phase: "build", says: BUILD_SAYS, heading: "NOW (build)", design_checks: null }): RunResult => ({
  ok: true, text: "",
  structured: { op: "show-flow", status: "ok", data: { title: "Button light", guide: { now, stations: STATIONS, no_open_phase: null, unbuilt: UNBUILT } }, next },
});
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
  const views: Record<string, ToolView> = { "build-board": new BuildView() };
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
    ["○", "On the board", ": later, not started"], ["", "Perfboard", " not built"], ["", "PCB", " not built"]]);
  expect(p.root.all().filter((e) => e.name === "ol")[0].className).toBe("stations"); // the published page's markup, with no list numbers of its own
  expect(rows[2].attrs.get("aria-current")).toBe("step");
  expect(rows[2].dataset).toEqual({ phase: "build", place: "now" });
  expect(rows[0].attrs.has("aria-current")).toBe(false);
  expect(rows[4].has("unbuilt")).toBe(true);
  expect(p.root.all().some((e) => e.name === "dl" || e.name === "select" || e.name === "form")).toBe(false);
  expect(texts(p.root).some((t) => t.includes("{"))).toBe(false);
  expect(p.root.find("home-dev")[0].attrs.get("href")).toBe("?dev");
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
  expect(maker.root.all().some((e) => e.name === "dl")).toBe(false);
  const dev = home({ "make-picture": answer }, false);
  dev.screen.open("make-picture", true);
  await settle();
  expect(dev.root.find("line-card").length).toBe(0);
  expect(dev.root.all().filter((e) => e.name === "button" && e.textContent === "Pick a part").length).toBe(1);
  expect(dev.root.all().some((e) => e.name === "dl")).toBe(true);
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
