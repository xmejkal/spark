import { expect, test } from "bun:test";
import { FlowView } from "../src/flow_view";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { LIST_TOOL, OPEN_TOOL, ProjectsView, readOnChange } from "../src/projects_view";
import { ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";
import { MAKER_MODE } from "../src/maker_mode";
import { doc, El } from "./fake_dom";

const read = (name: string): ListedTool => ({ name, inputSchema: { type: "object", properties: {} }, annotations: { readOnlyHint: true } } as ListedTool);
const settle = async () => { for (let i = 0; i < 20; i++) await Promise.resolve(); };
const listed = (projects: unknown[]): RunResult => ({ ok: true, text: "", structured: { op: LIST_TOOL, status: "ok", data: { projects, missing: [] }, next: [] } });

function page(home: string, answers: Record<string, RunResult>, view: (load: () => void) => ToolView) {
  const calls: Array<[string, unknown]> = [];
  let loads = 0;
  const runner = { available: () => true, onChanged: () => {}, run: async (op: string, values: unknown) => (calls.push([op, values]), answers[op]) } as unknown as OperationRunner;
  const root = new El("section");
  root.dataset = { projectsTitle: "Your projects", projectsNone: "None yet.", homeProjects: "All projects" };
  const tools = [read(home), read(OPEN_TOOL)];
  const screen: ToolScreen = new ToolScreen({ runner, tools, views: { [home]: view(() => void loads++) }, mode: MAKER_MODE, draw: () => {}, refused: "Not passed on.",
    render: (state) => screen.viewFor(state.tool.name).paint(doc, root as unknown as HTMLElement, state, screen, tools) });
  screen.open(home);
  return { calls, root, screen, loads: () => loads };
}
const words = (root: El): string[] => root.all().map((e) => e.textContent).filter(Boolean);

test("each project is a button with its name and folder, and a press opens it and loads the page again", async () => {
  const p = page(LIST_TOOL, { [LIST_TOOL]: listed([{ name: "lamp", folder: "~/lamp" }, { name: "car", folder: "~/car" }]), [OPEN_TOOL]: listed([]) }, (load) => new ProjectsView(load));
  await settle();
  expect(words(p.root)).toEqual(["Your projects", "lamp", "~/lamp", "car", "~/car"]);
  p.root.all().filter((e) => e.name === "button")[1].click();
  await settle();
  expect([p.calls.at(-1), p.loads()]).toEqual([[OPEN_TOOL, { name: "car" }], 1]);
});

test("a project that does not open says why and stays on the list", async () => {
  const p = page(LIST_TOOL, { [LIST_TOOL]: listed([{ name: "lamp", folder: "~/lamp" }]), [OPEN_TOOL]: { ok: false, refused: false, finding: "its folder is gone" } as RunResult }, (load) => new ProjectsView(load));
  await settle();
  p.root.all().filter((e) => e.name === "button")[0].click();
  await settle();
  expect([p.root.find("refusal")[0].textContent, p.loads()]).toEqual(["its folder is gone", 0]);
});

test("a list with no project says how to start one", async () => {
  const p = page(LIST_TOOL, { [LIST_TOOL]: listed([]) }, (load) => new ProjectsView(load));
  await settle();
  expect(words(p.root)).toEqual(["Your projects", "None yet."]);
});

test("the home of the window has a button back to the list", async () => {
  const p = page("show-flow", { "show-flow": { ok: true, text: "", structured: { op: "show-flow", status: "ok", data: { title: "Lamp", guide: { stations: [] } }, next: [] } }, [OPEN_TOOL]: listed([]) }, (load) => new FlowView(load));
  await settle();
  p.root.find("home-projects")[0].click();
  await settle();
  expect([p.calls.at(-1), p.loads()]).toEqual([[OPEN_TOOL, {}], 1]);
});

// One turn of the loop for each step: what the line has told, and what the screen shows then.
async function turns(steps: Array<{ told: number; tool: string; stage: string }>): Promise<number[]> {
  const read: number[] = [];
  let at = -1;
  const changes = { told: 0, pause: async () => { at++; changes.told = steps[at].told; screen.state = { tool: { name: steps[at].tool }, stage: steps[at].stage }; } };
  const screen = { state: null as unknown, again: () => void read.push(at) };
  await readOnChange(screen as never, "show-flow", changes as never, () => {}, () => at < steps.length - 1);
  return read;
}

test("a change reads the shown home again: once for a change, after a read that is out, and never another screen", async () => {
  const home = { tool: "show-flow", stage: "answer" };
  expect(await turns([{ told: 0, ...home }, { told: 1, ...home }, { told: 1, ...home }])).toEqual([1]);
  expect(await turns([{ told: 1, tool: "show-flow", stage: "busy" }, { told: 1, ...home }])).toEqual([1]);
  expect(await turns([{ told: 1, tool: "needs", stage: "form" }, { told: 1, ...home }])).toEqual([]);
});
