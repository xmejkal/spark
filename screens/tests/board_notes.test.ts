// P1980 #2816, point 5: the App in Claude shows an answer's notes over the board, and a button that asks Claude for the build that the answer offers.
import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { AppDrawer } from "../src/app_draw";
import { BoardNotes, notesIn } from "../src/board_notes";
import { FakeOperationRunner, type RunResult } from "../src/operation_runner";
import { SceneRevalidator } from "../src/revalidator";
import { doc, El } from "./fake_dom";

const fixture = (name: string): any => JSON.parse(readFileSync(join(import.meta.dir, "fixtures", name), "utf8"));
const STALE = { subject: "breadboard.md", code: "sheet_stale", sentence: "The wiring sheet is out of date. Build the board again.", sentence_on_page: "PAGE" };
const BUILD = { op: "build-board", argv: ["/home/p/lamp/requirements.json", "--keep", "/home/p/lamp"], why: "Build the board" };
const SHOW = fixture("button-light-xiao.scene.json");
const STALE_SHOW = { ...SHOW, notes: [STALE], next: [BUILD] };
const REFUSED = { envelope: 1, op: "show-layout", status: "could-not-run", data: null, problems: [], unchecked: [{ code: "built_from_other_requirements", sentence: "The build is old.", fix: "build again" }], next: [BUILD] };
const SAYS = "Build the project {project} again.";

function box(send?: (text: string) => Promise<boolean>) {
  const els = { box: new El("section"), list: new El("div"), ask: new El("button"), told: new El("span") };
  Object.assign(els.ask.dataset, { says: SAYS, failed: "NOT-SENT", sent: "SENT" });
  const notes = new BoardNotes(doc, els as any, send);
  const shown = () => ({ box: !(els.box as any).hidden, lines: els.list.children.map((line) => line.textContent), ask: !(els.ask as any).hidden, told: els.told.textContent });
  return { notes, els, shown, press: () => (els.ask as any).onclick() as Promise<void> };
}

test("the notes stand as the web page words them, with the button only when the answer offers the build", () => {
  const { notes, shown } = box(async () => true);
  notes.show(STALE_SHOW, () => "/home/p/lamp");
  expect(shown()).toEqual({ box: true, lines: ["breadboard.md: The wiring sheet is out of date. Build the board again."], ask: true, told: "" });
  notes.show({ ...SHOW, notes: [STALE], next: [{ op: "show-layout" }] }, () => "/home/p/lamp");
  expect([shown().box, shown().ask]).toEqual([true, false]);
  notes.show(REFUSED, () => "/home/p/lamp"); // no note: the refusal's words stand where the step's go, and the button under them
  expect([shown().box, shown().lines, shown().ask]).toEqual([true, [], true]);
  notes.show(SHOW, () => "/home/p/lamp");
  expect([shown().box, shown().lines, shown().ask]).toEqual([false, [], false]);
});

test("a host that takes no message shows the notes and no button", () => {
  const { notes, shown } = box(undefined);
  notes.show(STALE_SHOW, () => "/home/p/lamp");
  expect([shown().box, shown().lines.length, shown().ask]).toEqual([true, 1, false]);
  notes.show(REFUSED, () => "/home/p/lamp");
  expect(shown().box).toBe(false); // nothing to show: no empty box
});

test("the press sends the shell's words with the folder's name, never its path, and says whether it was sent", async () => {
  const sent: string[] = [];
  let takes = true;
  const { notes, shown, press } = box(async (text) => (sent.push(text), takes));
  for (const [path, name] of [["/home/p/lamp", "lamp"], ["/home/p/lamp/", "lamp"], ["C:\\p\\lamp", "lamp"], ["/p/a $& b", "a $& b"]]) {
    notes.show(STALE_SHOW, () => path);
    await press();
    expect(sent.pop()).toBe(`Build the project ${name} again.`);
  }
  expect(shown().told).toBe("SENT");
  takes = false;
  await press();
  expect(shown().told).toBe("NOT-SENT");
  notes.show(STALE_SHOW, () => "/home/p/lamp"); // the same answer again (a refused re-check comes every 3 s): the words stay
  expect(shown().told).toBe("NOT-SENT");
  notes.show(REFUSED, () => "/home/p/lamp"); // another answer: the old press's words go
  expect(shown().told).toBe("");
});

test("with no project from the host yet the press sends nothing and says so", async () => {
  const sent: string[] = [];
  const { notes, shown, press } = box(async (text) => (sent.push(text), true));
  notes.show(STALE_SHOW, () => undefined);
  await press();
  expect([sent, shown().told]).toEqual([[], "NOT-SENT"]);
  let late: string | undefined;
  notes.show(REFUSED, () => late);
  late = "/home/p/lamp"; // the host's tool input came after its result
  await press();
  expect([sent, shown().told]).toEqual([["Build the project lamp again."], "SENT"]);
});

test("a second press while the first is out sends nothing more, and a press after it does", async () => {
  const sent: string[] = [];
  const answers: Array<(took: boolean) => void> = [];
  const { notes, press } = box((text) => (sent.push(text), new Promise((resolve) => answers.push(resolve))));
  notes.show(STALE_SHOW, () => "/home/p/lamp");
  const first = press();
  await press();
  expect(sent.length).toBe(1);
  answers[0](true);
  await first;
  void press();
  expect(sent.length).toBe(2);
});

test("only a host with Claude gets the notes: a browser's page, whose host lists the tools, and a shell with no place for them get none", () => {
  const els: Record<string, El> = Object.fromEntries(["notes", "notes-list", "ask-build", "asked"].map((id) => [id, new El(id)]));
  const page = (found: Record<string, El>) => ({ ...doc, getElementById: (id: string) => found[id] ?? null }) as unknown as Document;
  expect(notesIn(page(els), {})).toBeInstanceOf(BoardNotes);
  expect(notesIn(page(els), { listTools: async () => [] })).toBeNull();
  expect(notesIn(page({}), {})).toBeNull();
});

test("a send that ends after a newer answer writes nothing under it", async () => {
  let done = (_: boolean): void => {};
  const { notes, shown, press } = box(() => new Promise((resolve) => (done = resolve)));
  notes.show(STALE_SHOW, () => "/home/p/lamp");
  const pending = press();
  notes.show(REFUSED, () => "/home/p/lamp");
  done(true);
  await pending;
  expect(shown().told).toBe("");
});

// The App's drawer over the notes: every answer it draws tells them, a preview and the kept board of the switch too.
function drawer(runner = new FakeOperationRunner(), withNotes = true) {
  const shown: Array<[unknown, unknown]> = [];
  const refusals: string[] = [];
  const kept: any = { dataset: {}, setAttribute() {}, parentElement: { hidden: true, dataset: {} } };
  const d = new AppDrawer({
    doc: { getElementById: () => null } as any,
    host: { runner },
    revalidator: { track: () => {}, untrack: () => {} },
    open: (() => () => 1) as any,
    refuse: (_doc: any, words: string) => void refusals.push(words),
    tell: () => {},
    afterDraw: () => {},
    kept,
    ...(withNotes && { notes: { show: (envelope: unknown, project: () => unknown) => void shown.push([envelope, project()]) } }),
  });
  d.use({ project: "/p" });
  return { d, shown, refusals };
}

test("each answer the drawer draws hands its envelope and the project to the notes, a refused one too; a page with none draws as before", () => {
  const { d, shown } = drawer();
  d.draw({ structuredContent: STALE_SHOW });
  d.draw({ structuredContent: REFUSED, isError: true });
  d.draw({ structuredContent: SHOW }, true);
  expect(shown).toEqual([[STALE_SHOW, "/p"], [REFUSED, "/p"], [SHOW, "/p"]]);
  drawer(undefined, false).d.draw({ structuredContent: STALE_SHOW });
});

test("the switch to the kept board shows that board's notes, and the press back the move's", async () => {
  const MOVE = fixture("edit-layout-move-preview.answer.json");
  const { d, shown } = drawer(new FakeOperationRunner({ "show-layout": { ok: true, structured: STALE_SHOW, text: "" } }));
  d.draw({ structuredContent: MOVE });
  await d.switchBoard();
  await d.switchBoard();
  expect(shown.map(([envelope]) => envelope)).toEqual([MOVE, STALE_SHOW, MOVE]);
});

test("a re-check that spark refuses hands the refusal on, so the build it offers can be pressed", async () => {
  const { d, shown, refusals } = drawer();
  for (const ran of [{ ok: false, refused: false, finding: "WORDS", structured: REFUSED }, { ok: true, structured: REFUSED, text: "" }] as RunResult[]) {
    const revalidator = new SceneRevalidator(new FakeOperationRunner({ "show-layout": ran }), () => {}, (words, envelope) => d.refusal(words, envelope));
    revalidator.use({ project: "/p" });
    revalidator.track("a".repeat(64));
    await revalidator.revalidate();
  }
  expect(refusals).toEqual(["WORDS", "The build is old. Build again."]);
  expect(shown).toEqual([[REFUSED, "/p"], [REFUSED, "/p"]]);
});

test("a board with a finding has no fingerprint, so the re-check draws nothing, but its notes are the answer's: after the build the note goes", async () => {
  const { d, shown } = drawer();
  const built = { ...SHOW, status: "problems", data: { ...SHOW.data, fingerprint: undefined } };
  const drawn: unknown[] = [];
  const revalidator = new SceneRevalidator(new FakeOperationRunner({ "show-layout": { ok: true, structured: built, text: "" } }), (envelope) => drawn.push(envelope), () => {}, (envelope) => d.still(envelope));
  revalidator.use({ project: "/p" });
  revalidator.track(null);
  await revalidator.revalidate();
  expect([drawn, shown]).toEqual([[], [[built, "/p"]]]);
});

test("the App's shell holds the notes under the words (a refusal's words come before its button) and over the board, hidden, with the button's words", () => {
  const html = readFileSync(join(import.meta.dir, "..", "shells", "app.html"), "utf8");
  expect(html).toMatch(/<section id="notes" aria-label="Notes" hidden>/);
  expect(html.indexOf('id="words"')).toBeLessThan(html.indexOf('id="notes"'));
  expect(html.indexOf('id="notes"')).toBeLessThan(html.indexOf('id="sheet"'));
  expect(html).toMatch(/<div id="notes-list" role="status"><\/div>/);
  expect(html).toMatch(/<button id="ask-build" type="button" data-says="[^"]*\{project\}[^"]*" data-sent="[^"]+" data-failed="[^"]+" hidden>Ask Claude to build the board<\/button>/);
  expect(html).toMatch(/<span id="asked" role="status"><\/span>/);
});
