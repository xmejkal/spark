// story: story-check-the-design
import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { CheckView } from "../src/check_view";
import { designBody } from "../src/design_check_view";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";
import { MAKER_MODE } from "../src/maker_mode";
import { doc, El } from "./fake_dom";

// The fixtures are check-design's answer as the `--web` page gets it, written by tests/test_design_page_words.py from the words of Python.
const tools: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;
const fixture = (name: string) => JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "p1790", name), "utf8"));
const WORDS = { refused: "Not passed on.", designStopped: "Stopped.", designRun: "Check the design", designAgain: "Run the checks again", designWaiting: "Waiting", designWritten: "Record kept",
  designProblem: "Problem:", designFix: "Fix:", designUnchecked: "Could not look:", designUnmeasured: "Left open:", designMarkOk: "OK", designMarkSkipped: "Did not run",
  designMarkBlind: "Could not look", designMarkProblem: "Problem", outcomeWritten: "Done. {status}", cancel: "Cancel", yesSays: "{effects}: {project}" };
const ran = (structured: unknown): RunResult => ({ ok: true, structured: structured as Record<string, unknown>, text: "" });

class Gate implements OperationRunner {
  calls: string[] = [];
  constructor(private answer: () => RunResult) {}
  available = () => true;
  onChanged = () => {};
  async run(op: string): Promise<RunResult> {
    this.calls.push(op);
    return this.answer();
  }
}
function page(answer: () => RunResult, maker = false) {
  const runner = new Gate(answer);
  const root = new El("section");
  root.attached = true;
  root.dataset = { ...WORDS };
  const views: Record<string, ToolView> = { "check-design": new CheckView("check-design", "design", designBody, true) };
  const screen: ToolScreen = new ToolScreen({ runner, tools, render: (state) => screen.viewFor(state.tool.name).paint(doc, root as unknown as HTMLElement, state, screen, tools), views, draw: () => {}, refused: WORDS.refused, mode: maker ? MAKER_MODE : undefined });
  return { runner, root, screen };
}
const settle = async () => { for (let i = 0; i < 20; i++) await Promise.resolve(); };
const check = async (p: ReturnType<typeof page>) => { p.screen.open("check-design"); await p.screen.submit({}); await p.screen.yes(); };
const rowOf = (p: ReturnType<typeof page>, name: string) => p.root.withData("checkRow").filter((e) => e.dataset.checkRow === name)[0];
const said = (e: El): string => e.all().map((x) => x.textContent).join(""); // the fake element holds no text of its children
const withData = (p: ReturnType<typeof page>, key: string) => p.root.withData(key).filter((e) => e !== p.root);
const buttons = (p: ReturnType<typeof page>) => p.root.all().filter((e) => e.name === "button").map((e) => e.textContent);

test("the yes card's button says the screen's word, and no JSON shows", async () => {
  const p = page(() => ran(fixture("check-design.ok-with-skip.json")));
  p.screen.open("check-design");
  await p.screen.submit({});
  expect(withData(p, "designRun").length).toBe(1);
  expect(withData(p, "designRun")[0].textContent).toBe("Check the design");
  expect(p.root.find("check-blocks").length).toBe(0);
});

test("an answer with a skip draws the verdict, the counts and one row for each check, with Python's words", async () => {
  const p = page(() => ran(fixture("check-design.ok-with-skip.json")));
  await check(p);
  expect(p.root.find("verdict-line")[0].textContent).toBe("The 4 checks that ran found no problem.");
  expect(p.root.find("counts-line")[0].textContent).toBe("1 check did not run, and 1 thing is left open. They are listed below.");
  expect(p.root.withData("checkRow").map((e) => e.dataset.checkRow)).toEqual(["vendor-truth", "buildability", "the-order", "physics", "rules-vs-netlist"]);
  expect(rowOf(p, "vendor-truth").has("ok")).toBe(true);
  expect(rowOf(p, "vendor-truth").find("says").length).toBe(0); // an ok row has no second line
  expect(rowOf(p, "the-order").has("skipped")).toBe(true);
  expect(rowOf(p, "the-order").find("says")[0].textContent).toBe("Did not run: no fab package yet. It matters when you order a PCB.");
  expect(said(rowOf(p, "physics").find("unmeasured-line")[0])).toBe("Left open: GND: no maximum current stated, so nothing here can be verified");
  });

test("a problem shows its fix line from the page form only, and a problem with none shows none", async () => {
  const p = page(() => ran(fixture("check-design.problems.json")));
  await check(p);
  expect(p.root.find("verdict-line")[0].textContent).toContain("2 checks found problems.");
  const build = rowOf(p, "buildability");
  expect(build.has("problem")).toBe(true);
  expect(build.find("problem-line").length).toBe(2);
  expect(build.find("fix-line").map(said)).toEqual(["Fix: drill at least 1.0 mm"]);
  const rules = rowOf(p, "rules-vs-netlist");
  expect(said(rules.find("fix-line")[0])).toContain("it has no defined level");
  expect(said(rules.find("fix-line")[0])).not.toContain("init_project");
});

test("a check that did not look is a grey question mark and says why, and it counts its lines out", async () => {
  const p = page(() => ran(fixture("check-design.did-not-look.json")));
  await check(p);
  const physics = rowOf(p, "physics");
  expect(physics.has("blind")).toBe(true);
  expect(said(physics.find("unchecked-line")[0])).toContain("Could not look: 1 resistor(s): could not be assessed");
  expect(physics.find("unmeasured-line").length).toBe(0);
  expect(p.root.find("verdict-line")[0].textContent).toBe("1 check could not look. 3 found no problem, and 1 did not run.");
});

test("all fine: the firmware button comes first, then Run the checks again; it opens the firmware check", async () => {
  const p = page(() => ran(fixture("check-design.ok-with-skip.json")));
  await check(p);
  expect(buttons(p).filter((t) => t === "Check the firmware" || t === "Run the checks again")).toEqual(["Check the firmware", "Run the checks again"]);
  expect(withData(p, "designNext").length).toBe(1);
  expect(withData(p, "designNext")[0].has("check-run")).toBe(true); // the board: the firmware button is the green one
  expect(withData(p, "designAgain")[0].has("check-run")).toBe(false);
});

test("after a problem: Run the checks again, then the firmware button with Python's word 'anyway'", async () => {
  const p = page(() => ran(fixture("check-design.problems.json")));
  await check(p);
  expect(buttons(p).filter((t) => t === "Check the firmware anyway" || t === "Run the checks again")).toEqual(["Run the checks again", "Check the firmware anyway"]);
  expect(withData(p, "designAgain")[0].has("check-run")).toBe(true); // the board: after a problem, "again" is the green one
  expect(withData(p, "designNext")[0].has("check-run")).toBe(false);
});

test("Run the checks again opens check-design again, with its yes card", async () => {
  const p = page(() => ran(fixture("check-design.ok-with-skip.json")));
  await check(p);
  expect(withData(p, "designRun").length).toBe(0);
  withData(p, "designAgain")[0].click();
  await settle();
  expect(p.screen.state?.tool.name).toBe("check-design");
  expect(withData(p, "designRun").length).toBe(1);
});

test("Run the checks again then Cancel brings the last answer back (P1790)", async () => {
  const p = page(() => ran(fixture("check-design.problems.json")));
  await check(p);
  withData(p, "designAgain")[0].click();
  await settle();
  expect(withData(p, "designRun").length).toBe(1);
  withData(p, "designCancel")[0].click();
  await settle();
  expect(p.root.find("verdict-line").length).toBe(1);
  expect(p.root.find("verdict-box")[0].children.length).toBeGreaterThan(0); // P1807: both lines stand in the one dark box
  expect(withData(p, "designAgain").length).toBe(1);
});

test("the core's Finding sentences are not drawn on this screen, and a problem shows no rule id (P1790)", async () => {
  const p = page(() => ran(fixture("check-design.problems.json")));
  await check(p);
  expect(p.root.find("findings").length).toBe(0);
  const line = said(rowOf(p, "rules-vs-netlist").find("problem-line")[0]);
  expect(line).toContain("TactileButton.A: joined to Mcu.D3");
  expect(line).not.toContain("[floating-input]");
});

test("P1758: a running design check says that it runs, in its own words", async () => {
  const p = page(() => new Promise<RunResult>(() => {}) as unknown as RunResult); // never lands: the check keeps running
  p.root.dataset.designWorking = "Checking the design…";
  p.screen.open("check-design");
  await p.screen.submit({});
  void p.screen.yes();
  await settle();
  expect(p.root.find("check-blocks")[0].find("check-working").map((e) => e.textContent)).toEqual(["Checking the design…"]);
});

// P1854: the verdict is the screen's answer, so the maker's page has no "spark answers" line over it; the developer's keeps it.
for (const maker of [true, false]) {
  test(`a verdict ${maker ? "takes the place of the outcome line (maker mode)" : "stands under the outcome line (developer mode)"}`, async () => {
    const p = page(() => ran(fixture("check-design.did-not-look.json")), maker);
    await check(p);
    expect(p.root.find("outcome").length).toBe(maker ? 0 : 1);
    expect(p.root.find("verdict-box")[0].attrs.get("role")).toBe("status");
  });
}

test("an unchecked line is drawn in its page form where Python gave one (P1854)", async () => {
  const said = fixture("check-design.did-not-look.json");
  const row = (said.data.results as Array<Record<string, unknown>>).find((one) => one.check === "physics")!;
  row.unchecked_on_page = ["in page words"];
  const p = page(() => ran(said), true);
  await check(p);
  expect(rowOf(p, "physics").find("unchecked-line").map((e) => e.all().map((x) => x.textContent).join(""))).toEqual(["Could not look: in page words"]);
});
