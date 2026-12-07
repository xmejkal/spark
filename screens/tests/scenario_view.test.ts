import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { ScenarioView } from "../src/scenario_view";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";
import { doc, El } from "./fake_dom";

const base: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;
const fixture = () => JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "p1691", "run-scenario.reaction-game.dry-run.json"), "utf8"));
const SCENARIO = "sim/scenarios/five-rounds.scenario.yaml";
// The server lists the project's scenarios as an enum (the real list has none for button-light, which has no scenario).
const withScenarios = (names: string[]): ListedTool[] => base.map((tool) => tool.name !== "run-scenario" ? tool
  : { ...tool, inputSchema: { ...tool.inputSchema, properties: { ...tool.inputSchema!.properties, scenario: { ...(tool.inputSchema!.properties as Record<string, object>).scenario, ...(names.length ? { enum: names } : {}) } } } } as ListedTool);
const WORDS = { refused: "Not passed on.", scenarioRun: "Check for free", scenarioNone: "none", scenarioNoneFound: "No scenario yet", noLine: "No line", copy: "Copy" };

class Recorder implements OperationRunner {
  calls: Array<{ op: string; values: Record<string, unknown> }> = [];
  constructor(private answer: unknown) {}
  available = () => true;
  onChanged = () => {};
  async run(op: string, values: Record<string, unknown>): Promise<RunResult> {
    this.calls.push({ op, values });
    return { ok: true, structured: this.answer as Record<string, unknown>, text: "" };
  }
}
function page(names: string[], answer: unknown = fixture()) {
  const tools = withScenarios(names);
  const runner = new Recorder(answer);
  const root = new El("section");
  root.attached = true;
  root.dataset = { ...WORDS };
  const views: Record<string, ToolView> = { "run-scenario": new ScenarioView() };
  const screen: ToolScreen = new ToolScreen({ runner, tools, render: (state) => screen.viewFor(state.tool.name).paint(doc, root as unknown as HTMLElement, state, screen, tools), views, draw: () => {}, refused: "x" });
  return { runner, root, screen };
}
const press = async (p: ReturnType<typeof page>) => { p.screen.open("run-scenario"); (p.root.all().find((e) => e.name === "select" && (e as any).id === "scenario") as any).value = SCENARIO; p.root.find("scenario-run")[0].click(); for (let i = 0; i < 20; i++) await Promise.resolve(); };

test("the reaction-game answer draws the four rows and one line card", async () => {
  const p = page([SCENARIO]);
  await press(p);
  expect(p.root.find("scenario-rows")[0].children.map((c) => c.textContent)).toEqual(["scenario", SCENARIO, "ran", "false", "log", "none", "wokwi_minutes", "none"]);
  expect(p.root.find("line-card").length).toBe(1);
});

test("Copy writes the line, not the why", async () => {
  const written: string[] = [];
  (globalThis as any).navigator = { clipboard: { writeText: (t: string) => written.push(t) } };
  const p = page([SCENARIO]);
  await press(p);
  p.root.find("line-card")[0].children.find((c) => c.name === "button")!.click();
  expect(written).toEqual([fixture().next[0].line]);
});

test("a null line shows the no-line word", async () => {
  const answer = fixture();
  answer.next[0].line = null;
  const p = page([SCENARIO], answer);
  await press(p);
  expect(p.root.find("line-card")[0].find("no-line")[0].textContent).toBe("No line");
});

test("with a paid line present, Copy is the card's only button", async () => {
  const p = page([SCENARIO]);
  await press(p);
  const buttons = p.root.find("line-card")[0].all().filter((e) => e.name === "button");
  expect([buttons.length, buttons[0].textContent]).toEqual([1, "Copy"]);
});

test("each call the runner gets has dry_run true", async () => {
  const p = page([SCENARIO]);
  await press(p);
  expect(p.runner.calls).toEqual([{ op: "run-scenario", values: { dry_run: true, scenario: SCENARIO } }]);
});

test("with no scenarios the shell's word shows and the button is disabled", () => {
  const p = page([]);
  p.screen.open("run-scenario");
  expect(p.root.withData("scenarioNoneFound").filter((e) => e !== p.root).length).toBe(1);
  expect(p.root.find("scenario-run")[0].disabled).toBe(true);
});
