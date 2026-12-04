// P1592: the kept board on a move's preview. A fake doc holds the button and its row; the runner is a table.
import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { AppDrawer, keptCall, keptShown, sheetHold } from "../src/app_draw";
import { openingStep } from "../src/player";
import { sceneOf } from "../src/scene";
import { contextLine } from "../src/context_sink";
import { FakeOperationRunner } from "../src/operation_runner";

const fixture = (name: string): any => JSON.parse(readFileSync(join(import.meta.dir, "fixtures", name), "utf8"));
const SHOW = fixture("button-light-xiao.scene.json");
const PREVIEW = fixture("edit-layout-move-preview.answer.json");
const WRITTEN = { ...PREVIEW, data: { ...PREVIEW.data, preview: { ...PREVIEW.data.preview, written: true } } };
const KEPT = { ok: true as const, structured: SHOW, text: "" };

test("contextLine joins the board line and the pick line with a newline and leaves an empty one out", () => {
  expect([contextLine("board", "Picked R1"), contextLine("board", ""), contextLine("", "Picked R1"), contextLine("", "")]).toEqual(["board\nPicked R1", "board", "Picked R1", ""]);
});

test("keptCall takes the project of the tool input and the surface of the move, and is null when either is missing", () => {
  expect(keptCall({ project: "/p" }, PREVIEW)).toEqual({ project: "/p", surface: "breadboard" });
  expect(keptCall({}, PREVIEW)).toBeNull();
  expect(keptCall({ project: "/p" }, SHOW)).toBeNull();
  expect(keptCall({ project: "/p" }, { data: { edit: {} } })).toBeNull();
});

test("the button shows for an unkept preview when a runner is available, and for nothing else", () => {
  expect([keptShown(PREVIEW, true), keptShown(PREVIEW, false), keptShown(WRITTEN, true), keptShown(SHOW, true)]).toEqual([true, false, false, false]);
});

// A drawer with the button: `open` records what it was given and tells the sink a pick's line (a stand-in: the real open tells nothing on open).
function withButton(runner: FakeOperationRunner) {
  const opens: string[] = [];
  const told: string[] = [];
  const refusals: string[] = [];
  const attrs: Record<string, string> = {};
  const row = { hidden: true, dataset: {} as Record<string, string> };
  const strip = { textContent: "" };
  const sheet = { offsetHeight: 306, style: { minHeight: "" } };
  const kept = { ownerDocument: { getElementById: (id: string) => (id === "sheet" ? sheet : strip) }, parentElement: row, dataset: { toldKept: "KEPT", toldMove: "MOVE" }, setAttribute: (k: string, v: string) => void (attrs[k] = v) };
  const steps: Array<number | null> = [];
  const at = { step: 1 };
  const keeps: boolean[] = [];
  const deps: any = {
    doc: {},
    host: { runner, sink: { tell: (t: string) => void told.push(t) } },
    revalidator: { track: () => {}, untrack: () => {} },
    open: (_s: any, _d: any, host: any, preview: any, stay: number | null, keep = false) => {
      steps.push(stay);
      keeps.push(keep);
      opens.push(preview === null ? "kept" : "move");
      host.sink.tell("Picked R1");
      return () => at.step;
    },
    refuse: (_doc: any, words: string) => void refusals.push(words),
    tell: () => {},
    afterDraw: () => {},
    kept,
  };
  const d = new AppDrawer(deps);
  d.use({ project: "/p" });
  return { d, deps, steps, keeps, strip, sheet, at, opens, told, refusals, attrs, row };
}

test("a press runs show-layout once, shows the kept board with no marks and tells Claude the board line, which a later pick keeps; the press back runs nothing", async () => {
  const runner = new FakeOperationRunner({ "show-layout": KEPT });
  const { d, opens, told, attrs, row } = withButton(runner);
  d.draw({ structuredContent: PREVIEW });
  expect(row.hidden).toBe(false);
  await d.switchBoard();
  expect([runner.calls, opens, attrs["aria-pressed"]]).toEqual([[{ op: "show-layout", values: { project: "/p", surface: "breadboard" } }], ["move", "kept"], "true"]);
  expect(told.slice(-2)).toEqual(["KEPT\nPicked R1", "KEPT"]);
  await d.switchBoard();
  expect([runner.calls.length, opens, attrs["aria-pressed"], told.at(-1)]).toEqual([1, ["move", "kept", "move"], "false", "MOVE"]);
});

test("the button is hidden on a show-layout answer, on a written edit and with no runner", () => {
  const off = new FakeOperationRunner();
  off.canRun = false;
  const shown = (runner: FakeOperationRunner, answer: any) => {
    const { d, row } = withButton(runner);
    row.hidden = false;
    d.draw({ structuredContent: answer });
    return !row.hidden;
  };
  expect([shown(new FakeOperationRunner(), SHOW), shown(new FakeOperationRunner(), WRITTEN), shown(off, PREVIEW)]).toEqual([false, false, false]);
});

test("a tool-input that arrives after the result still lets the press build its call", async () => {
  const runner = new FakeOperationRunner({ "show-layout": KEPT });
  const { d, row } = withButton(runner);
  d.use({});
  d.draw({ structuredContent: PREVIEW });
  expect(row.hidden).toBe(false); // shown from the envelope, not from the input
  d.use({ project: "/p" });
  await d.switchBoard();
  expect(runner.calls.length).toBe(1);
});

test("a new result while the kept board's run is out draws nothing of the old answer", async () => {
  let release: (r: any) => void = () => {};
  const runner = new FakeOperationRunner();
  runner.run = (op, values) => (runner.calls.push({ op, values }), new Promise((r) => (release = r)));
  const { d, opens } = withButton(runner);
  d.draw({ structuredContent: PREVIEW });
  const pending = d.switchBoard();
  d.draw({ structuredContent: PREVIEW });
  release(KEPT);
  await pending;
  expect(opens).toEqual(["move", "move"]);
});

test("a second press while the first run is out wins: the first answer, late, draws nothing", async () => {
  const releases: Array<(r: any) => void> = [];
  const runner = new FakeOperationRunner();
  runner.run = (op, values) => (runner.calls.push({ op, values }), new Promise((r) => releases.push(r)));
  const { d, opens } = withButton(runner);
  d.draw({ structuredContent: PREVIEW });
  const first = d.switchBoard();
  const second = d.switchBoard();
  releases[1](KEPT);
  await second;
  releases[0](KEPT);
  await first;
  expect(opens).toEqual(["move", "kept"]);
});

test("a run that is not ok is a refusal with its finding or the fallback, the button stays unpressed; an open that throws is a refusal too", async () => {
  const a = withButton(new FakeOperationRunner({ "show-layout": { ok: false, refused: false, finding: "no layout yet" } }));
  a.d.draw({ structuredContent: PREVIEW });
  await a.d.switchBoard();
  expect([a.refusals, a.attrs["aria-pressed"]]).toEqual([["no layout yet"], "false"]);
  const none = withButton(new FakeOperationRunner());
  none.d.draw({ structuredContent: PREVIEW });
  await none.d.switchBoard();
  expect(none.refusals).toEqual(["The call failed and gave no finding."]);
  const boom = withButton(new FakeOperationRunner({ "show-layout": KEPT }));
  boom.d.draw({ structuredContent: PREVIEW });
  boom.deps.open = () => {
    throw new Error("The scene has no steps.");
  };
  await boom.d.switchBoard();
  expect(boom.refusals.at(-1)).toBe("The scene has no steps.");
});

test("the kept board opens on the step the person was on, and the press back keeps it", async () => {
  const { d, steps } = withButton(new FakeOperationRunner({ "show-layout": KEPT }));
  d.draw({ structuredContent: PREVIEW });
  await d.switchBoard();
  await d.switchBoard();
  expect(steps).toEqual([null, 1, 1]);
});

test("a walk that stands on step 3 opens the kept board on 3 and the press back on 3, not on the move's last step", async () => {
  const { d, steps, keeps, at } = withButton(new FakeOperationRunner({ "show-layout": KEPT }));
  d.draw({ structuredContent: PREVIEW });
  at.step = 3;
  await d.switchBoard();
  await d.switchBoard();
  expect([steps, keeps]).toEqual([[null, 3, 3], [false, false, true]]);
  expect([openingStep(sceneOf(PREVIEW), true, 3, true), openingStep(sceneOf(PREVIEW), true, 3)]).toEqual([3, 9]);
});

test("the sheet keeps the move's height while the kept board shows, and is freed on the press back and on a new draw", async () => {
  expect([sheetHold(306, true), sheetHold(306, false)]).toEqual(["306px", ""]);
  const { d, sheet } = withButton(new FakeOperationRunner({ "show-layout": KEPT }));
  d.draw({ structuredContent: PREVIEW });
  await d.switchBoard();
  expect(sheet.style.minHeight).toBe("306px");
  await d.switchBoard();
  expect(sheet.style.minHeight).toBe("");
  await d.switchBoard();
  d.draw({ structuredContent: PREVIEW });
  expect(sheet.style.minHeight).toBe("");
});

test("the kept board keeps the move's strip space, and the move's own board drops that mark", async () => {
  const { d, strip, row } = withButton(new FakeOperationRunner({ "show-layout": KEPT }));
  d.draw({ structuredContent: PREVIEW });
  await d.switchBoard();
  expect([row.dataset.board, strip.textContent]).toEqual(["kept", PREVIEW.data.preview.words]);
  await d.switchBoard();
  expect(row.dataset.board).toBe("");
});
