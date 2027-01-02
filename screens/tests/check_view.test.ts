// story: story-firmware-uses-the-pin-map
import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { CheckView, firmwareBody } from "../src/check_view";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";
import { doc, El } from "./fake_dom";

const tools: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;
const fixture = (name: string) => JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "p1691", name), "utf8"));
const WORDS = { refused: "Not passed on.", checkStopped: "Stopped.", checkRun: "Check", checkAgain: "Check again", checkWaiting: "Waiting", checkImports: "Imports", checkTests: "Own tests", checkPinMap: "Pin map",
  checkImportsCount: "{imported} of {total}", checkTestsCount: "{passed} of {total} passed", checkPinFound: "used", checkPinMissing: "not in pins.py", checkStateNoneRecorded: "no tests", checkStateNotChecked: "Not checked", checkWritten: "Record kept", outcomeWritten: "Done. {status}", cancel: "Cancel", yesSays: "{effects}: {project}" };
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

// reaction-game and p934-epaper are the PO's real runs from before P1744: their answers have no `used_names` and no `heading`, so the pin block draws
// no heading and no chip. The view never guesses one from `used` or `names`.
test("reaction-game draws 3 of 3 and the word for no tests, and the pin block of an older answer holds nothing but its title, and no block is flagged", async () => {
  const p = page(() => ran(fixture("check-firmware.reaction-game.json")));
  await check(p);
  const [imports, tests, pins] = p.root.find("check-block");
  expect(imports.children[1].textContent).toBe("3 of 3");
  expect(tests.children[1].textContent).toBe("no tests");
  expect(pins.children.length).toBe(1);
  expect(flagged(p)).toEqual([]);
});

// The answer of a real run through the --web call path (calls.result_of with the WebRunPolicy): a scratch copy of tests/data/breadboard/button-light, built with
// --keep so it has its firmware/pins.py (7 names), with no tests/. The project path is scrubbed to <project>.
test("P1744: the pin block says the heading once, marks the 2 used names and folds the other 5, and the no-tests fact is said once", async () => {
  const p = page(() => ran(fixture("../p1744/check-firmware.button-light.json")));
  await check(p);
  expect(p.root.find("notes").length).toBe(0); // no "tests: no tests/ folder" line above the blocks
  const [, tests, pins] = p.root.find("check-block");
  expect(tests.children[1].textContent).toBe("no tests"); // the Own tests block says it
  expect(pins.children[1].textContent).toBe("Firmware uses 2 pin names");
  const used = pins.find("used")[0];
  expect(used.children.map((c) => c.children.map((x) => x.textContent))).toEqual([["BUTTON", "used"], ["STATUS_LED", "used"]]);
  expect(used.children.map((c) => c.className)).toEqual(["found", "found"]);
  const fold = pins.find("unused")[0];
  expect(fold.name).toBe("details");
  expect(fold.children[0].textContent).toBe("5 other pin names in pins.py");
  expect(fold.children[1].children.length).toBe(5);
  expect(pins.children.map((c) => c.name)).toEqual(["h3", "p", "ul", "details"]); // no count line like "2 used"
  expect(flagged(p)).toEqual([]);
});

test("P1744: a used name that the map lacks is a chip marked not in pins.py, the block is flagged, and no second list names it", async () => {
  const base = fixture("../p1744/check-firmware.button-light.json");
  const answer = { ...base, status: "problems", data: { ...base.data,
    pin_map: { ...base.data.pin_map, heading: "Firmware uses 3 pin names",
      used_names: [...base.data.pin_map.used_names, { name: "NOPE", in_map: false }], missing: [{ name: "NOPE", file: "firmware/light.py", line: 30 }] },
    statuses: { ...base.data.statuses, pin_map: "problems" } } };
  const p = page(() => ran(answer));
  await check(p);
  const pins = p.root.find("check-block")[2];
  const chip = pins.find("used")[0].children[2];
  expect([chip.className, chip.children.map((x) => x.textContent)]).toEqual(["missing", ["NOPE", "not in pins.py"]]);
  expect(pins.find("missing").filter((e) => e.name === "ul").length).toBe(0);
  expect(flagged(p)).toEqual(["pin_map"]);
});

test("P1744: a map with every name used has no fold", async () => {
  const base = fixture("../p1744/check-firmware.button-light.json");
  const { unused_names, unused, ...pin_map } = base.data.pin_map;
  const p = page(() => ran({ ...base, data: { ...base.data, pin_map } }));
  await check(p);
  expect(p.root.find("unused").length).toBe(0);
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
  const working = p.root.withData("checkWorking").filter((e) => e.name === "button"); // the disabled button, no yes card (P1852; the old count of 1 was the reserved row)
  expect([working.length, p.root.find("yes-says").length]).toEqual([1, 0]);
  p.runner.waiting[0](ran(fixture("check-firmware.reaction-game.json")));
  await settle();
  expect(p.root.find("check-block").length).toBe(3);
  expect(p.root.find("outcome")[0].textContent).toBe("Done. ok"); // the answer state with its done word
  expect(p.root.withData("checkAgain").filter((e) => e !== p.root).length).toBe(1);
  expect(p.root.find("yes-says").length).toBe(0);
});

test("P1758: a running check says that it runs, in the box that was empty, and the button stays disabled", async () => {
  const p = page(() => "wait");
  p.root.dataset.checkWorking = "Checking the firmware…";
  p.screen.open("check-firmware");
  await p.screen.submit({});
  void p.screen.yes();
  await settle();
  const box = p.root.find("check-blocks")[0];
  expect(box.find("check-working").map((e) => e.textContent)).toEqual(["Checking the firmware…"]);
  expect(p.root.withData("checkWorking").filter((e) => e.name === "button")[0].disabled).toBe(true);
});

test("P1852: a press that opens the check while it runs shows the working button, not a live yes card", async () => {
  const p = page(() => "wait");
  p.screen.open("check-firmware");
  await p.screen.submit({});
  const out = p.screen.yes();
  await settle();
  p.screen.open("show-flow");
  p.screen.open("check-firmware", true);
  await settle();
  const buttons = (key: string) => p.root.withData(key).filter((e) => e.name === "button");
  expect([p.root.find("yes-says").length, buttons("checkRun").length]).toEqual([0, 0]);
  expect([buttons("checkWorking").length, buttons("checkWorking")[0].disabled]).toEqual([1, true]);
  p.runner.waiting[0](ran(fixture("check-firmware.reaction-game.json")));
  await out;
  await settle();
  expect(buttons("checkAgain").length).toBe(1);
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
  const view = p.screen.viewFor("check-firmware");
  view.paint(doc, p.root as unknown as HTMLElement, p.screen.state!, p.screen, tools); // a repaint of the same answer
  expect(p.root.find("check-blocks")[0].focused).toBe(0); // the new element is not focused again: the focus moves once for an answer
});

test("a could-not-run answer still draws the blocks that hold data, and its fix shows through the findings", async () => {
  const answer = { ...fixture("check-firmware.reaction-game.json"), status: "could-not-run", unchecked: [{ code: "own_tests_not_run", sentence: "the tests gave no count", fix: "run them again" }],
    data: { ...fixture("check-firmware.reaction-game.json").data, tests: { state: "not-checked", why: "no count" }, statuses: { imports: "ok", tests: "could-not-run", pin_map: "ok" } } };
  const p = page(() => ran(answer));
  await check(p);
  expect(p.root.find("check-block").map((b) => b.dataset.checkBlock)).toEqual(["imports", "tests", "pin_map"]);
  expect(p.root.find("check-block")[1].children[1].textContent).toBe("Not checked");
  expect(flagged(p)).toEqual(["tests"]);
  expect(p.root.find("findings")[0].textContent).toContain("Run them again");
});

test("failed tests and missing pin names are lists, and any status that is not ok flags its block", async () => {
  const base = fixture("check-firmware.reaction-game.json");
  const answer = { ...base, status: "problems", data: { ...base.data,
    tests: { state: "recorded", passed: 1, total: 2, failed: ["tests.test_a.A.test_bad"], skipped: 0 },
    pin_map: { ...base.data.pin_map, missing: [{ name: "JOY_SW", file: "firmware/main.py", line: 3 }] },
    statuses: { imports: "a-status-nobody-knows", tests: "problems", pin_map: "problems" } } };
  const p = page(() => ran(answer));
  await check(p);
  expect(p.root.find("failed")[0].children.map((c) => c.textContent)).toEqual(["tests.test_a.A.test_bad"]);
  expect(p.root.find("missing").filter((e) => e.name === "ul").length).toBe(0); // P1744: the name is a marked chip of the used list, no second list
  expect(p.root.find("check-block")[1].children[1].textContent).toBe("1 of 2 passed");
  expect(flagged(p)).toEqual(["imports", "tests", "pin_map"]);
});

test("each module is one line, and the yes card has no reserved gap of blocks above its sentence", async () => {
  const p = page(() => ran(fixture("check-firmware.reaction-game.json")));
  p.screen.open("check-firmware");
  expect(p.root.find("check-blocks").length).toBe(0); // nothing reserved before an answer or a run
  await p.screen.submit({});
  expect(p.root.find("check-blocks").length).toBe(0);
  await p.screen.yes();
  expect(p.root.find("modules")[0].children.map((c) => c.textContent)).toEqual(["effects: imported", "game: imported", "pins: imported"]);
  expect(p.root.withData("checkWorking").length).toBe(0);
});

test("Cancel is an outline button of its own class", async () => {
  const p = page(() => ran(fixture("check-firmware.reaction-game.json")));
  p.screen.open("check-firmware");
  await p.screen.submit({});
  expect(p.root.find("check-cancel").length).toBe(1);
});

// A real run (a scratch copy of button-light with an empty tests/ file): the host answers a could-not-run envelope as an error, so the runner
// gives a refusal with its words and code, and the envelope itself as `structured`.
test("a real could-not-run check keeps its status line and the blocks whose data is readable", async () => {
  const real = fixture("check-firmware.no-count.json");
  const p = page(() => ({ ok: false, refused: false, finding: "tests/ holds no test. Run them", code: "own_tests_not_run", structured: real }) as RunResult);
  await check(p);
  expect(p.root.find("outcome")[0].textContent).toContain("could-not-run");
  expect(p.root.find("check-block").map((b) => b.dataset.checkBlock)).toEqual(["imports", "tests", "pin_map"]);
  expect(p.root.find("check-block")[0].children[1].textContent).toBe("2 of 2");
  expect(p.root.find("check-block")[2].children[1].textContent).toBe("Firmware uses 2 pin names");
  expect(flagged(p)).toEqual(["tests"]);
  expect(p.root.find("findings")[0].textContent).toContain("tests/ holds no test"); // the core's sentence, once
  expect(p.root.find("refusal").length).toBe(0);
  expect(p.root.withData("checkAgain").filter((e) => e !== p.root).length).toBe(1);
});

test("P1790: Check again reaches the yes card, not the last answer again", async () => {
  const p = page(() => ran(fixture("check-firmware.reaction-game.json")));
  await check(p);
  p.root.withData("checkAgain").filter((e) => e !== p.root)[0].click();
  await settle();
  expect(p.root.withData("checkRun").filter((e) => e !== p.root).length).toBe(1);
  expect(p.root.find("yes-says").length).toBe(1);
});

test("P1828: the home's Check the firmware after a check shows the yes card", async () => {
  const p = page(() => ran(fixture("check-firmware.reaction-game.json")));
  await check(p);
  p.screen.open("show-flow");
  p.screen.open("check-firmware", true);
  await settle();
  expect([p.root.find("yes-says").length, p.root.withData("checkAgain").filter((e) => e !== p.root).length]).toEqual([1, 0]);
});

test("P1828: a run still out lands on the screen that a press opened, and its answer shows", async () => {
  const p = page(() => "wait");
  p.screen.open("check-firmware");
  await p.screen.submit({});
  const out = p.screen.yes();
  p.screen.open("show-flow");
  p.screen.open("check-firmware", true);
  await settle();
  p.runner.waiting[0](ran(fixture("check-firmware.reaction-game.json")));
  await out;
  await settle();
  expect([p.root.find("outcome").length, p.root.withData("checkAgain").filter((e) => e !== p.root).length]).toEqual([1, 1]);
});

test("P1854: after an ok check the step Python names is the green button, and its press opens that tool on the person's ask", async () => {
  const base = fixture("check-firmware.reaction-game.json");
  const step = { op: "flash-image", why: "Make the flash image first", label: "Make the image", effects: ["reads", "writes"], needs_yes: false, pressable: true, values: {} };
  const runner = new Gate(() => ran({ ...base, next: [step] }));
  const root = new El("section");
  root.attached = true;
  root.dataset = { ...WORDS };
  const views: Record<string, ToolView> = { "check-firmware": new CheckView("check-firmware", "check", firmwareBody, true) };
  const screen: ToolScreen = new ToolScreen({ runner, tools, render: (state) => screen.viewFor(state.tool.name).paint(doc, root as unknown as HTMLElement, state, screen, tools), views, draw: () => {}, refused: WORDS.refused });
  await check({ runner, root, screen });
  const next = root.withData("checkNext").filter((e) => e !== root)[0];
  expect([next.textContent, next.className, root.withData("checkAgain").filter((e) => e !== root)[0].className]).toEqual(["Make the image", "check-run", "check-next"]);
  expect(root.find("steps").length).toBe(0); // the view draws the step, so the generic list does not draw it a second time
  expect(root.find("check-next-why").map((e) => e.textContent)).toEqual(["Make the flash image first"]); // its reason is said, above the button
  next.click();
  expect([screen.state!.tool.name, screen.state!.go]).toEqual(["flash-image", true]);
});
