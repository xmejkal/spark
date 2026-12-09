import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { findingCode, findingWords } from "../src/envelope";
import { LookView } from "../src/look_view";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";
import { doc, El } from "./fake_dom";

const tools: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;
// The answers of `look` through the --web policy, run by spark's own code with a fake mpremote and esptool, never a board (P1692): `no_port` is the real
// answer of a look with no board on USB; the others carry `sketch` in their names until the bench gives real ones. A busy port has no fixture: nothing
// in spark raises one yet.
const fixture = (name: string) => JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "p1692", name), "utf8"));
const WORDS = { refused: "Not passed on.", lookRun: "Look at the board", lookAgain: "Look again", lookWorking: "Reading the board.", lookWaiting: "Another run is working.",
  lookStopped: "The server stopped.", lookEraseWarning: "This erases ALL of the board's flash. It runs in your terminal, not here.", copy: "Copy",
  yes: "Yes, run it", outcomeRan: "spark answers: {status}", yesSays: "Yes runs it on {project}. It {effects}.", noLine: "No line" };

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
function page(answer: unknown) {
  const runner = new Recorder(answer);
  const root = new El("section");
  root.attached = true;
  root.dataset = { ...WORDS };
  const views: Record<string, ToolView> = { look: new LookView() };
  const screen: ToolScreen = new ToolScreen({ runner, tools, render: (state) => screen.viewFor(state.tool.name).paint(doc, root as unknown as HTMLElement, state, screen, tools), views, draw: () => {}, refused: "x" });
  return { runner, root, screen };
}
const form = (p: ReturnType<typeof page>) => p.root.all().find((e) => e.name === "form")!;
const port = (p: ReturnType<typeof page>) => p.root.all().find((e) => (e as any).id === "field-port") as any;
const settle = () => new Promise((resolve) => setTimeout(resolve, 0));
// The press goes through the yes card: the form's button, then Yes.
const look = async (p: ReturnType<typeof page>) => {
  form(p).listeners.submit[0]();
  p.root.all().find((e) => e.name === "button" && e.textContent === "Yes, run it")!.click();
  await settle();
};
const open = (p: ReturnType<typeof page>) => p.screen.open("look");

test("the restart is said before the press, by the tool's own description, and the press goes through the yes card first", () => {
  const p = page(fixture("look.ok.sketch.json"));
  open(p);
  expect(p.root.find("description")[0].textContent).toContain("The board restarts while it is read");
  expect(p.root.all().filter((e) => e.name === "button").map((e) => e.textContent)).toEqual(["Look at the board"]);
  form(p).listeners.submit[0]();
  expect(p.runner.calls).toEqual([]); // nothing ran: the yes card waits
  expect(p.root.find("yes-card").length).toBe(1);
  expect(p.root.all().filter((e) => e.name === "form").length).toBe(0);
});

test("no_port shows its sentence and fix, in the page's findings", async () => {
  const p = page(fixture("look.no_port.json"));
  open(p);
  await look(p);
  const said = p.root.find("findings")[0].textContent;
  expect(said).toContain("no board found. Plug it straight into the computer with a data cable");
  expect(said).toContain("USB-A to USB-C cable");
});

test("two boards keep the port field and the button reads Look again", async () => {
  const p = page(fixture("look.two_boards.sketch.json"));
  open(p);
  await look(p);
  expect(p.root.find("findings")[0].textContent).toContain("2 boards on USB");
  expect(port(p)).toBeTruthy();
  expect(p.root.all().filter((e) => e.name === "button").map((e) => e.textContent)).toEqual(["Look again"]);
});

test("Look again sends the port the person typed", async () => {
  const p = page(fixture("look.two_boards.sketch.json"));
  open(p);
  port(p).value = "/dev/cu.usbmodem101";
  await look(p);
  expect(p.runner.calls.map((c) => c.values.port)).toEqual(["/dev/cu.usbmodem101"]);
  expect(port(p).value).toBe("/dev/cu.usbmodem101"); // kept over the repaint
  await look(p);
  expect(p.runner.calls.map((c) => c.values.port)).toEqual(["/dev/cu.usbmodem101", "/dev/cu.usbmodem101"]);
});

test("a look with an open question shows the line the person runs as it stands, with Copy, and not the agent's line with a placeholder", async () => {
  const written: string[] = [];
  (globalThis as any).navigator = { clipboard: { writeText: (t: string) => written.push(t) } };
  const answer = fixture("look.needs_reply.sketch.json");
  const p = page(answer);
  open(p);
  await look(p);
  const cards = p.root.find("line-card");
  expect(cards.length).toBe(1);
  const line = answer.next[0].line;
  expect(line).not.toContain("<");
  expect(cards[0].all().find((e) => e.name === "code")!.textContent).toBe(line);
  cards[0].all().find((e) => e.name === "button")!.click();
  expect(written).toEqual([line]);
});

test("an ok look's only deploy control is Copy, with the erase warning's own words before it", async () => {
  const p = page(fixture("look.ok.sketch.json"));
  open(p);
  await look(p);
  const cards = p.root.find("line-card");
  expect(cards.length).toBe(1);
  const order = cards[0].children.map((c) => (c.dataset.lookEraseWarning !== undefined ? "warning" : c.name));
  expect(order).toEqual(["p", "warning", "code", "button"]); // the why, the warning, then the line and Copy
  expect(cards[0].find("erase-warning")[0].textContent).toBe(WORDS.lookEraseWarning);
  expect(p.root.all().filter((e) => e.name === "button" && e.textContent !== "Copy" && e.textContent !== "Look again").length).toBe(0);
});

test("a step with no erase has no erase warning", async () => {
  const answer = JSON.parse(JSON.stringify(fixture("look.ok.sketch.json")));
  answer.next[0].effects = ["reads"];
  const p = page(answer);
  open(p);
  await look(p);
  expect(p.root.find("line-card").length).toBe(1);
  expect(p.root.find("erase-warning").length).toBe(0);
});

test("the focus goes once for each answer, to the first finding", async () => {
  const p = page(fixture("look.no_port.json"));
  open(p);
  await look(p);
  expect(p.root.find("findings")[0].focused).toBe(1);
  p.screen["d"].render(p.screen.state!);
  expect(p.root.find("findings")[0].focused).toBe(0); // a repaint of the same answer moves nothing
});

test("beside an open question the person's step is a line to copy even where the server marks it pressable, never a button that asks again", async () => {
  const answer = JSON.parse(JSON.stringify(fixture("look.needs_reply.sketch.json")));
  answer.next[0].pressable = true; // as `--web`'s for_host marks a needs_person step (P1686)
  answer.next[0].values = {};
  const p = page(answer);
  open(p);
  await look(p);
  expect(p.root.find("line-card").length).toBe(1);
  expect(p.root.all().filter((e) => e.name === "button" && e.textContent !== "Copy" && e.textContent !== "Look again").length).toBe(0);
});

test("with no open question a pressable step is still a button", async () => {
  const answer = JSON.parse(JSON.stringify(fixture("look.ok.sketch.json")));
  answer.next[0].pressable = true;
  const p = page(answer);
  open(p);
  await look(p);
  expect(p.root.all().filter((e) => e.name === "button" && e.textContent !== "Look again").length).toBe(1);
  expect(p.root.find("line-card").length).toBe(0);
});
