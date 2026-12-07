import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { CheckView } from "../src/check_view";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";
import { doc, El } from "./fake_dom";

const tools: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;
const fixture = (name: string) => JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "p1691", name), "utf8"));
const WORDS = { refused: "Not passed on.", checkStopped: "Stopped.", checkRun: "Check", checkAgain: "Check again", checkWaiting: "Waiting", checkImports: "Imports", checkTests: "Own tests", checkPinMap: "Pin map",
  checkImportsCount: "{imported} of {total}", checkTestsCount: "{passed} of {total} passed", checkUsed: "{used} used", checkStateNoneRecorded: "no tests", checkWritten: "Record kept", cancel: "Cancel", yesSays: "{effects}: {project}" };
const ran = (structured: unknown): RunResult => ({ ok: true, structured: structured as Record<string, unknown>, text: "" });

class Gate implements OperationRunner {
  calls: string[] = [];
  waiting: Array<(r: RunResult) => void> = [];
  constructor(private answer: () => RunResult | "wait") {}
  available = () => true;
  onChanged = () => {};
  async run(op: string): Promise<RunResult> {
    this.calls.push(op);
    const said = this.answer();
    return said === "wait" ? new Promise<RunResult>((r) => this.waiting.push(r)) : said;
  }
}
function page(answer: () => RunResult | "wait") {
  const runner = new Gate(answer);
  const root = new El("section");
  root.attached = true;
  root.dataset = { ...WORDS };
  const views: Record<string, ToolView> = { "check-firmware": new CheckView() };
  const screen: ToolScreen = new ToolScreen({ runner, tools, render: (state) => screen.viewFor(state.tool.name).paint(doc, root as unknown as HTMLElement, state, screen, tools), views, draw: () => {}, refused: WORDS.refused });
  return { runner, root, screen };
}
const settle = async () => { for (let i = 0; i < 20; i++) await Promise.resolve(); };
const check = async (p: ReturnType<typeof page>) => { p.screen.open("check-firmware"); await p.screen.submit({}); await p.screen.yes(); };
const flagged = (p: ReturnType<typeof page>) => p.root.find("flagged").map((b) => b.dataset.checkBlock);

test("reaction-game draws 3 of 3, the word for no tests, 2 used and three chips, and no block is flagged", async () => {
  const p = page(() => ran(fixture("check-firmware.reaction-game.json")));
  await check(p);
  const [imports, tests, pins] = p.root.find("check-block");
  expect(imports.children[1].textContent).toBe("3 of 3");
  expect(tests.children[1].textContent).toBe("no tests");
  expect(pins.children[1].textContent).toBe("2 used");
  expect(pins.find("chips")[0].children.length).toBe(3);
  expect(flagged(p)).toEqual([]);
});

test("p934-epaper paints nothing_to_import before the blocks and flags only Imports", async () => {
  const p = page(() => ran(fixture("check-firmware.p934-epaper.json")));
  await check(p);
  expect(flagged(p)).toEqual(["imports"]);
  const order = p.root.all();
  expect(order.indexOf(p.root.find("findings")[0])).toBeLessThan(order.indexOf(p.root.find("check-blocks")[0]));
  expect(p.root.find("findings")[0].textContent).toContain("nothing to import");
});

test("a block is flagged from data.statuses, never from the whole answer's status", async () => {
  const answer = fixture("check-firmware.reaction-game.json");
  const p = page(() => ran({ ...answer, status: "problems" }));
  await check(p);
  expect(flagged(p)).toEqual([]);
});

test("a switch away and back during a run shows the working state, then the answer", async () => {
  const p = page(() => "wait");
  p.screen.open("check-firmware");
  await p.screen.submit({});
  void p.screen.yes();
  await settle();
  p.screen.open("show-flow");
  p.screen.open("check-firmware");
  expect(p.root.withData("checkWorking").length).toBe(1);
  p.runner.waiting[0](ran(fixture("check-firmware.reaction-game.json")));
  await settle();
  expect(p.root.find("check-block").length).toBe(3);
});

test("write_running disables Check again", async () => {
  const p = page(() => ({ ok: false, refused: false, finding: "check-firmware: another run is still running", code: "write_running" }));
  await check(p);
  const waiting = p.root.withData("checkWaiting").filter((e) => e !== p.root);
  expect([waiting.length, waiting[0].disabled]).toEqual([1, true]);
});

test("a refused call shows the shell's label and no raw finding in a block", async () => {
  const p = page(() => ({ ok: false, refused: true, finding: null }));
  await check(p);
  expect(p.root.find("refusal")[0].textContent).toBe("Stopped.");
  expect(p.root.find("check-block").length).toBe(0);
});

test("the focus goes to the blocks once for each answer", async () => {
  const p = page(() => ran(fixture("check-firmware.reaction-game.json")));
  await check(p);
  const blocks = p.root.find("check-blocks")[0];
  expect(blocks.focused).toBe(1);
  p.screen.open("show-flow");
});
