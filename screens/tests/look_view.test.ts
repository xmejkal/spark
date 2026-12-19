import { afterEach, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { findingCode, findingWords } from "../src/envelope";
import { LookView } from "../src/look_view";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";
import { doc, El } from "./fake_dom";

// a test that fakes the clipboard puts the real navigator back (GLTFLoader reads navigator.userAgent in a later file)
const realNavigator = (globalThis as any).navigator;
afterEach(() => void ((globalThis as any).navigator = realNavigator));

const tools: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;
// The answers of `look` through the --web policy, run by spark's own code with a fake mpremote and esptool, never a board (P1692): `no_port` is the real
// answer of a look with no board on USB; the others carry `sketch` in their names until the bench gives real ones. A busy port has no fixture: nothing
// in spark raises one yet.
const fixture = (name: string) => JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "p1692", name), "utf8"));
// P1727: the real `--web` answers of the look (tests/test_mcp_bench.py writes them): the first look's open question and the answer to its Yes.
const web = (name: string) => JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "p1727", name), "utf8"));
const WORDS = { refused: "Not passed on.", lookRun: "Look at the board", lookAgain: "Look again", lookWorking: "Reading the board.", lookWaiting: "Another run is working.",
  lookStopped: "The server stopped.", lookEraseWarning: "This erases ALL of the board's flash. It runs in your terminal, not here.", copy: "Copy",
  lookYes: "Yes, read this board", lookYesSays: "It restarts while it is read: a running program stops, then starts again. Nothing is erased or written.",
  lookYesNote: "Your press is your yes. spark keeps it as given through the spark page. Or run the line below in your own terminal window.",
  lookYesNoteAlone: "Your press is your yes. spark keeps it as given through the spark page.",
  lookKept: "spark saved what this look found in your project, so it can tell you again later.", yes: "Yes, run it", outcomeRan: "spark answers: {status}", yesSays: "Yes runs it on {project}. It {effects}.", noLine: "No line" };

class Recorder implements OperationRunner {
  calls: Array<{ op: string; values: Record<string, unknown> }> = [];
  constructor(private answer: unknown) {} // one answer for every call, or a list: the nth call gets the nth (the last one after)
  available = () => true;
  onChanged = () => {};
  async run(op: string, values: Record<string, unknown>): Promise<RunResult> {
    this.calls.push({ op, values });
    const structured = (Array.isArray(this.answer) ? this.answer[Math.min(this.calls.length - 1, this.answer.length - 1)] : this.answer) as Record<string, unknown>;
    // as the host answers: a could-not-run envelope comes as an error that still carries it (operation_runner.ts)
    if (structured.status === "host-refused") return { ok: false, refused: true, finding: "Not passed on.", code: null }; // the host did not pass the call on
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
  p.root.all().find((e) => e.name === "button" && e.textContent === "Look at the board" && e.has("image-run"))!.click(); // P1758: the look's own yes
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
  expect(said).toContain("no board found. No USB port is listed (mpremote devs). Plug it straight into the computer with a data cable");
  expect(said).toContain("USB-A to USB-C cable");
});

test("a look that was kept says so in words, and the page shows no raw written row (P1758)", async () => {
  const p = page(fixture("look.no_port.json"));
  open(p);
  await look(p);
  expect(p.root.find("look-kept")[0].textContent).toBe("spark saved what this look found in your project, so it can tell you again later.");
  expect(p.root.find("look-rows").length).toBe(0);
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

test("the page draws the step as the server gives it: beside an open question (the real answer marks it not pressable) a line to copy, never a button that asks again", async () => {
  const answer = askedWithLine();
  expect(answer.next[0].pressable).toBe(false);
  answer.next[0].line = "look.py --project p";
  const p = page(answer);
  open(p);
  await look(p);
  expect(p.root.find("line-card").length).toBe(1);
  expect(p.root.all().filter((e) => e.name === "button" && e.textContent !== "Copy" && e.textContent !== "Look again" && e.textContent !== WORDS.lookYes).length).toBe(0);
});

test("with no open question a pressable step is still a button", async () => {
  const answer = JSON.parse(JSON.stringify(fixture("look.ok.sketch.json")));
  answer.next[0].pressable = true;
  const p = page(answer);
  open(p);
  await look(p);
  expect(p.root.all().filter((e) => e.name === "button" && e.textContent !== "Look again").length).toBe(1);
  expect(p.root.find("line-card").length).toBe(0);
  p.root.all().find((e) => e.name === "button" && e.textContent !== "Look again")!.click();
  expect(p.screen.state!.go).toBe(true); // P1854: a press names the tool, so its yes card is the person's ask
});

// P1727: the page's Yes to the look's open question.
const yes = (p: ReturnType<typeof page>) => p.root.all().filter((e) => e.name === "button" && e.dataset.lookYes !== undefined); // the root holds the words under the same names
const pressYes = async (p: ReturnType<typeof page>) => {
  yes(p)[0].click();
  await settle();
};
const asked = () => web("look.needs_reply.web.json");
// The answer of a project under the home folder: the one step has its line (the scratch project of the fixture has none, so Python leaves the step out).
const askedWithLine = () => ({ ...asked(), next: [{ op: "look", argv: ["--project", "p"], why: "the same look in the person's terminal", effects: ["reads", "runs", "board"], needs_yes: false, needs_person: true, line: "look.py --project p", values: {}, pressable: false, label: "Look at the board" }] });

test("an open question the server marks answerable shows its why, one Yes button, the lead line and the small line, as one labelled group, and no open row", async () => {
  const p = page(askedWithLine());
  open(p);
  await look(p);
  const buttons = yes(p);
  expect(buttons.length).toBe(1);
  expect(buttons[0].name).toBe("button");
  expect(buttons[0].textContent).toBe(WORDS.lookYes);
  const group = p.root.find("look-yes")[0];
  expect(group.attrs.get("role")).toBe("group");
  const label = p.root.find("findings")[0];
  expect(group.attrs.get("aria-labelledby")).toBe((label as any).id);
  expect(group.children.map((c) => c.textContent)).toContain(asked().data.open[0].why);
  expect(group.withData("lookYesSays")[0].textContent).toBe(WORDS.lookYesSays);
  expect(group.withData("lookYesNote")[0].textContent).toBe(WORDS.lookYesNote);
  expect(p.root.all().filter((e) => e.name === "dt").map((e) => e.textContent)).not.toContain("open");
});

test("the order with an open question is the findings, the Yes block, the line, then the form with Look again last", async () => {
  const p = page(askedWithLine());
  open(p);
  await look(p);
  const at = (match: (e: any) => boolean) => p.root.children.findIndex(match);
  const order = [at((e) => e.has("findings")), at((e) => e.has("look-yes")), at((e) => e.has("line-card")), at((e) => e.name === "form")];
  expect(order.every((n) => n >= 0)).toBe(true);
  expect([...order].sort((a, b) => a - b)).toEqual(order);
});

test("the Yes runs the look once more with the port that was sent and the question's key, with no yes card between, and Look again asks no yes", async () => {
  const p = page([asked(), web("look.kept_by_page.web.json"), web("look.kept_by_page.web.json")]);
  open(p);
  port(p).value = "/dev/cu.usbmodem101";
  await look(p);
  await pressYes(p);
  const key = asked().data.open[0].key;
  expect(p.runner.calls.map((c) => c.values)).toEqual([{ port: "/dev/cu.usbmodem101", yes_to: "look" }, { port: "/dev/cu.usbmodem101", yes_to: key }]);
  expect(yes(p).length).toBe(0); // the answer is ok: no question is open
  expect(p.root.find("notes")[0].children.map((li) => li.textContent).join("")).toContain("kept: spark remembers the board"); // "kept" only with the note
  await look(p);
  expect(p.runner.calls[2].values).toEqual({ port: "/dev/cu.usbmodem101", yes_to: "look" });
});

test("a press that is refused or asks again shows it and puts the Yes back with the new key", async () => {
  const again = JSON.parse(JSON.stringify(asked()));
  again.data.open[0].key = "look.read_board.b111";
  const p = page([asked(), again, again]);
  open(p);
  await look(p);
  await pressYes(p);
  expect(yes(p).length).toBe(1);
  expect(p.root.find("findings")[0].textContent).toContain("Read the board");
  await pressYes(p);
  expect(p.runner.calls.map((c) => c.values.yes_to)).toEqual(["look", asked().data.open[0].key, "look.read_board.b111"]);
  expect(p.root.all().some((e) => e.textContent.startsWith("kept"))).toBe(false); // no note, no "kept"
});

test("a press that the host does not pass on shows the refusal, no kept note and no Yes, and the form can look again from the start", async () => {
  const p = page([asked(), { status: "host-refused" }]);
  open(p);
  await look(p);
  await pressYes(p);
  expect(p.root.find("refusal").length + p.root.find("findings").length).toBeGreaterThan(0);
  expect(yes(p).length).toBe(0);
  expect(p.root.all().some((e) => e.textContent.startsWith("kept"))).toBe(false);
  expect(p.root.all().filter((e) => e.name === "button" && e.textContent === WORDS.lookRun).length).toBe(1); // no answer to look again from: the form's first button
});

test("the Yes block is gone while the press is out (the press cannot be repeated), and a second press of the same screen sends nothing", async () => {
  const p = page(asked());
  open(p);
  await look(p);
  yes(p)[0].click();
  expect(yes(p).length).toBe(0);
  await p.screen.answer(asked().data.open[0].key);
  expect(p.runner.calls.length).toBe(2);
  await settle();
});

test("an open item that the server does not mark answerable gets no Yes, and its data row stays", async () => {
  const answer = asked();
  delete answer.data.open[0].answerable_on_page;
  const p = page(answer);
  open(p);
  await look(p);
  expect(yes(p).length).toBe(0);
  expect(p.root.all().filter((e) => e.name === "dt").map((e) => e.textContent)).toContain("open");
});

// P1852: a press that opens the look while it is out draws the working line, not a yes card with a live yes button.
test("P1852: a press that opens the look while it runs shows no yes card", async () => {
  const lands: Array<(r: RunResult) => void> = [];
  const p = page(fixture("look.ok.sketch.json"));
  p.runner.run = () => new Promise<RunResult>((r) => lands.push(r));
  open(p);
  form(p).listeners.submit[0]();
  const out = p.screen.yes();
  await settle();
  p.screen.open("show-flow");
  p.screen.open("look", true); // `go` submits the form by itself
  await settle();
  const yes = () => p.root.all().filter((e) => e.name === "button" && e.has("image-run") && e.textContent === "Look at the board"); // P1758: the look's own yes
  expect(yes().length).toBe(0);
  for (const land of lands) land({ ok: true, structured: fixture("look.ok.sketch.json"), text: "" });
  await out;
});

test("P1758: the look's yes is one green Look at the board and Cancel, with no values and no generic Yes", async () => {
  const p = page(fixture("look.ok.sketch.json"));
  open(p);
  form(p).listeners.submit[0]();
  const buttons = p.root.all().filter((e) => e.name === "button");
  expect(buttons.map((e) => e.textContent)).toEqual(["Look at the board", "Cancel"]);
  expect(buttons[0].has("image-run")).toBe(true);
  expect(p.root.all().filter((e) => e.name === "pre").length).toBe(0);
  expect(p.root.all().some((e) => e.textContent === "Yes, run it")).toBe(false);
  expect(p.root.find("yes-says")[0].textContent).toContain("Yes runs it on");
  buttons[0].click();
  await settle();
  expect(p.runner.calls.length).toBe(1);
});

// P1758: the board question in words: the board in one sentence, no raw row, no header that says could-not-run, and no "line below" where there is no line.
test("P1758: the board question shows the board sentence and no port, product or known_board row", async () => {
  const p = page(asked());
  open(p);
  await look(p);
  expect(p.root.find("board-says")[0].textContent).toBe(asked().data.board_says);
  expect(p.root.all().filter((e) => e.name === "dt").map((e) => e.textContent)).toEqual([]);
});

test("P1758: a question that waits for the Yes has no could-not-run header", async () => {
  const p = page(asked());
  open(p);
  await look(p);
  expect(p.root.find("outcome").length).toBe(0);
});

test("P1758: with no step to run the page has no no-line box and no small line that points to a line", async () => {
  const answer = asked();
  expect(answer.next).toEqual([]);
  const p = page(answer);
  open(p);
  await look(p);
  expect(p.root.find("line-card").length).toBe(0);
  expect(p.root.find("look-yes")[0].withData("lookYesNote").map((e) => e.textContent)).toEqual([WORDS.lookYesNoteAlone]); // the first half stays, the pointer to a line goes
});
