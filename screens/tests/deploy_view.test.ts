// story: story-flash-after-my-yes
import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { DeployView } from "../src/deploy_view";
import { findingCode, findingWords } from "../src/envelope";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";
import { MAKER_MODE } from "../src/maker_mode";
import { doc, El } from "./fake_dom";

const tools: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;
// The real answers of `deploy` through the --web policy, on a scratch project (a dry run touches no board): P1692.
const fixture = (name: string) => JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "p1692", name), "utf8"));
const WORDS = { refused: "Not passed on.", deployRun: "Dry run, for free", deployDryRun: "Checks the plan only. Nothing is flashed.", deployCommands: "A real run would run",
  deployLook: "Look at the board", deployStopped: "The server stopped.", outcomeRan: "spark answers: {status}" };

class Recorder implements OperationRunner {
  calls: Array<{ op: string; values: Record<string, unknown> }> = [];
  constructor(private answer: unknown) {}
  available = () => true;
  onChanged = () => {};
  async run(op: string, values: Record<string, unknown>): Promise<RunResult> {
    this.calls.push({ op, values });
    const structured = this.answer as Record<string, unknown>;
    // as the host answers: a could-not-run envelope comes as an error that still carries it (operation_runner.ts)
    if (structured.status === "could-not-run") return { ok: false, refused: false, finding: findingWords(structured), code: findingCode(structured), structured };
    return { ok: true, structured, text: "" };
  }
}
function page(answer: unknown, listed: ListedTool[] = tools, maker = false) {
  const runner = new Recorder(answer);
  const root = new El("section");
  root.attached = true;
  root.dataset = { ...WORDS };
  const views: Record<string, ToolView> = { deploy: new DeployView() };
  const screen: ToolScreen = new ToolScreen({ runner, tools: listed, render: (state) => screen.viewFor(state.tool.name).paint(doc, root as unknown as HTMLElement, state, screen, listed), views, draw: () => {}, refused: "x", mode: maker ? MAKER_MODE : undefined });
  return { runner, root, screen };
}
const press = async (p: ReturnType<typeof page>) => {
  p.screen.open("deploy");
  p.root.all().find((e) => e.name === "form")!.listeners.submit[0]();
  await p.screen.yes(); // P1738: its widest dry run runs the compile check, so the tool list asks first
  await new Promise((resolve) => setTimeout(resolve, 0));
};
const names = (el: El) => el.children.map((c) => c.className);

test("every call sends dry_run true, with the schema's const and with a schema that lists dry_run as a plain flag", async () => {
  const plain = tools.map((tool) => tool.name !== "deploy" ? tool : { ...tool, inputSchema: { ...tool.inputSchema!, properties: { ...tool.inputSchema!.properties, dry_run: { type: "boolean", description: "run nothing" } } } });
  for (const listed of [tools, plain]) {
    const p = page(fixture("deploy.dry-run.ok.json"), listed);
    await press(p);
    expect(p.runner.calls.map((c) => c.values.dry_run)).toEqual([true]);
    expect(p.root.all().filter((e) => (e as any).name === "input" && (e as any).id === "field-dry_run").length).toBe(0); // no field for it
  }
});

test("the dry run line and its one button stand before any answer", () => {
  const p = page(fixture("deploy.dry-run.ok.json"));
  p.screen.open("deploy");
  expect(p.root.find("deploy-dry-run")[0].textContent).toBe("Checks the plan only. Nothing is flashed.");
  expect(p.root.all().filter((e) => e.name === "button").map((e) => e.textContent)).toEqual(["Dry run, for free"]);
});

test("no_sim_toml shows its finding before a red plan chip", async () => {
  const p = page(fixture("deploy.dry-run.no_sim_toml.json"));
  await press(p);
  const order = names(p.root);
  expect(order.indexOf("findings")).toBeGreaterThan(-1);
  expect(order.indexOf("findings")).toBeLessThan(order.indexOf("deploy-strip"));
  const chips = p.root.find("chip");
  expect(chips.map((c) => c.dataset.stageStatus)).toEqual(["could-not-run"]);
  expect(chips[0].has("failed")).toBe(true);
  expect(chips[0].find("code")[0].textContent).toBe("no_sim_toml");
  expect(p.root.find("deploy-look").length).toBe(0); // a failed plan has no look to offer: its finding holds the fix
});

test("no_image, a real dry run of a walk's project, shows its finding before the red plan chip and no commands", async () => {
  const p = page(fixture("deploy.dry-run.no_image.json"));
  await press(p);
  const order = names(p.root);
  expect(order.indexOf("findings")).toBeLessThan(order.indexOf("deploy-strip"));
  expect(p.root.find("chip").map((c) => [c.dataset.stageStatus, c.find("code")[0].textContent])).toEqual([["could-not-run", "no_image"]]);
  expect(p.root.find("deploy-commands").length).toBe(0);
  expect(p.root.find("deploy-look").length).toBe(0);
});

test("an ok dry run shows the plan chip, the commands and the Look button, which opens the look and runs nothing", async () => {
  const p = page(fixture("deploy.dry-run.ok.json"));
  await press(p);
  expect(p.root.find("chip").map((c) => c.dataset.stageStatus)).toEqual(["ok"]);
  const commands = p.root.find("deploy-commands")[0];
  expect(commands.all().filter((e) => e.name === "code").map((e) => e.textContent)[0]).toContain("erase-flash");
  expect(p.root.find("deploy-look-why")[0].textContent).toBe("the dry run checks only the plan, not the board: look at the board for its token next, then run the real deploy in your own terminal");
  const look = p.root.find("deploy-look")[0];
  expect(look.textContent).toBe("Look at the board");
  look.click();
  expect(p.screen.state!.tool.name).toBe("look");
  expect(p.screen.state!.go).toBe(true); // P1854: the press names the tool
  expect(p.runner.calls.map((c) => c.op)).toEqual(["deploy"]);
});

test("the focus goes once for each answer: to the first finding, else to the strip", async () => {
  const ok = page(fixture("deploy.dry-run.ok.json"));
  await press(ok);
  const strip = ok.root.find("deploy-strip")[0];
  expect(strip.focused).toBe(1);
  ok.screen.state && ok.screen["d"].render(ok.screen.state); // the same answer painted again
  expect(ok.root.find("deploy-strip")[0].focused).toBe(0); // the repaint made a fresh strip, and nothing moved the focus to it
  const stopped = page(fixture("deploy.dry-run.no_sim_toml.json"));
  await press(stopped);
  expect(stopped.root.find("findings")[0].focused).toBe(1);
  expect(stopped.root.find("deploy-strip")[0].focused).toBe(0);
});

test("the maker's form draws the port alone, and a step's button opens the look with the step's values", async () => {
  const dev = page(fixture("deploy.dry-run.ok.json"));
  dev.screen.open("deploy");
  expect(dev.root.all().filter((e) => String((e as any).id).startsWith("field-")).map((e) => (e as any).id)).toEqual(["field-port", "field-token", "field-ignore_older_runs", "field-no_simulation"]);
  const maker = page(fixture("deploy.dry-run.ok.json"), tools, true);
  maker.screen.open("deploy", false, { no_simulation: true });
  expect(maker.root.all().filter((e) => String((e as any).id).startsWith("field-")).map((e) => (e as any).id)).toEqual(["field-port"]);
  maker.root.all().find((e) => e.name === "form")!.listeners.submit[0]();
  await maker.screen.yes();
  await new Promise((resolve) => setTimeout(resolve, 0));
  expect(maker.runner.calls).toEqual([{ op: "deploy", values: { no_simulation: true, dry_run: true, yes_to: "deploy" } }]);
});

test("a deploy press reaches the yes card first, and its Yes runs the call with dry_run true (P1738)", async () => {
  const p = page(fixture("deploy.dry-run.ok.json"));
  p.screen.open("deploy");
  p.root.all().find((e) => e.name === "form")!.listeners.submit[0]();
  expect(p.runner.calls).toEqual([]);
  expect(p.root.find("yes-card").length).toBe(1);
  const yes = p.root.find("yes-card")[0].all().find((e) => e.name === "button" && e.textContent === "Yes")!;
  yes.click();
  await new Promise((resolve) => setTimeout(resolve, 0));
  expect(p.runner.calls).toEqual([{ op: "deploy", values: { dry_run: true, yes_to: "deploy" } }]);
});
