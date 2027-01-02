// P2135 #3033: note mode. The strokes, the names under a mark and what the screen says of itself are pure; NoteMode runs here over plain objects.
import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { ADD_OP, markOf, nameOf, NoteMode, pathOf, type Point, stateOf } from "../src/note_mode";
import { FakeOperationRunner, type OperationRunner, type RunResult } from "../src/operation_runner";

const size = { width: 200, height: 100 };
const none = () => null;
const circle: Point[] = [...Array(21).keys()].map((i) => [100 + 40 * Math.cos((i * Math.PI) / 10), 50 + 40 * Math.sin((i * Math.PI) / 10)]);

test("a stroke that comes back to its start is a circle, an open one is a line, and a tap is no mark", () => {
  expect(markOf("pen", circle, size, none)!.kind).toBe("loop");
  expect(markOf("pen", [[0, 0], [50, 10], [100, 0]], size, none)!.kind).toBe("pen");
  expect(markOf("pen", [[10, 10], [12, 11], [10, 10]], size, none)).toBeNull();
  expect(markOf("pen", [[10, 10]], size, none)).toBeNull();
  expect(markOf("arrow", circle, size, none)).toBeNull(); // the arrow would go nowhere
});

test("the points are fractions of the page from 0 to 1, also for a stroke that leaves it, and an arrow keeps its two ends", () => {
  expect(markOf("arrow", [[20, 50], [90, 90], [260, -10]], size, none)).toEqual({ kind: "arrow", points: [[0.1, 0.5], [1, 0]], under: [] });
});

test("a long stroke is thinned and keeps its last point", () => {
  const long: Point[] = [...Array(1501).keys()].map((i) => [i / 10, 10]);
  const { points } = markOf("pen", long, size, none)!;
  expect(points.length).toBeLessThanOrEqual(202);
  expect(points.at(-1)).toEqual([0.75, 0.1]);
});

test("a circle names what is inside it and not in the corners of its box, a line what it crosses, an arrow only its tip, each name once", () => {
  const asked: Point[] = [];
  const mark = markOf("pen", circle, size, (p) => (asked.push(p), p[0] < 100 ? "led" : "r1"))!;
  expect(mark.under.toSorted()).toEqual(["led", "r1"]);
  expect(asked.length).toBeGreaterThan(10);
  expect(asked.every(([x, y]) => Math.hypot(x - 100, y - 50) <= 40)).toBe(true);
  const byX = ([x]: Point) => (x < 50 ? "start" : x > 90 ? "end" : null);
  expect(markOf("pen", [[0, 0], [50, 10], [100, 0]], size, byX)!.under).toEqual(["start", "end"]);
  expect(markOf("arrow", [[0, 0], [50, 10], [100, 0]], size, byX)!.under).toEqual(["end"]);
});

test("a mark's path is in px of the page: a circle is closed and an arrow has a head at its tip", () => {
  expect(pathOf({ kind: "loop", points: [[0, 0], [0.5, 0], [0.5, 1]] }, size)).toBe("M0.0 0.0 L100.0 0.0 L100.0 100.0 Z");
  const arrow = pathOf({ kind: "arrow", points: [[0, 0.5], [0.5, 0.5]] }, size);
  expect(arrow).toStartWith("M0.0 50.0 L100.0 50.0 M");
  expect(arrow.match(/L100\.0 50\.0/g)).toHaveLength(2); // the line's end and the head's tip
});

test("a name is the board's part, else the words of the nearest thing that a person reads, cut to 80 letters", () => {
  const on = (part: string | null, words: string | null) => ({ closest: (what: string) => (what === "[data-part]" ? part && { getAttribute: () => part } : words && { textContent: words }) }) as unknown as Element;
  expect(nameOf(on("led-red", "Next"))).toBe("led-red");
  expect(nameOf(on(null, "  Keep\n this move "))).toBe("Keep this move");
  expect(nameOf({ closest: (what: string) => (what === "[data-part]" ? null : { textContent: "Needsnot started", innerText: "Needs\nnot started" }) } as unknown as Element)).toBe("Needs not started");
  expect(nameOf(on(null, "x".repeat(300)))).toHaveLength(80);
  expect(nameOf(on(null, null))).toBeNull();
});

const nothing = { project: null, surface: null, fingerprint: null };
const pageOf = (dataset: Record<string, string>, words: Record<string, string> = {}, picked = true) =>
  ({ body: { dataset }, documentElement: { dataset: {} }, getElementById: (id: string) => (id === "pickbar" ? { hidden: !picked } : id in words ? { textContent: words[id] } : null) }) as unknown as Document;

test("the state says the board's step, pick, surface and fingerprint on the board, and only the tool on a journey's screen", () => {
  const words = { step: " Step 2 of 9 ", readout: "Picked: led" };
  expect(stateOf(pageOf({ host: "page", view: "board", view3d: "on" }, words), 800, "show-layout", { project: "/p", surface: "breadboard", fingerprint: "f1" }))
    .toEqual({ host: "page", screen: "board", view: "3d", surface: "breadboard", step: "Step 2 of 9", pick: "Picked: led", scene_fingerprint: "f1", width: 800 });
  expect(stateOf(pageOf({ host: "page", view: "journey" }, words), 390, "needs", nothing)).toEqual({ host: "page", screen: "needs", width: 390 });
  expect(stateOf(pageOf({}, { readout: "Drag a pin to a hole." }, false), 600, null, nothing)).toEqual({ host: "app", screen: "board", view: "2d", width: 600 });
});

test("each key of the state is one that a note keeps", () => {
  const kept = readFileSync(join(import.meta.dir, "../../scripts/platform_base/memory/feedback.py"), "utf8").match(/^STATE_KEYS = \((.*)\)$/m)![1];
  const said = stateOf(pageOf({ view3d: "on" }, { step: "s", readout: "r" }), 1, "t", { project: "p", surface: "s", fingerprint: "f" });
  for (const key of Object.keys(said)) expect(kept).toContain(`"${key}"`);
});

// The page as plain objects: each element of the shell's note parts, by its id.
const shell = readFileSync(join(import.meta.dir, "../shells/app.html"), "utf8");
class Part {
  hidden = false;
  value = "";
  textContent = "";
  readOnly = false;
  disabled = false;
  clientWidth = 200;
  focused = 0;
  attributes = new Map<string, string>();
  dataset: Record<string, string | undefined> = {};
  heard: Record<string, Array<(e: unknown) => void>> = {};
  drawn: unknown[] = [];
  addEventListener(name: string, f: (e: unknown) => void) { (this.heard[name] ??= []).push(f); }
  setAttribute(k: string, v: string) { this.attributes.set(k, v); }
  removeAttribute(k: string) { this.attributes.delete(k); }
  box = { left: 0, top: 0, width: 200, height: 100 };
  getBoundingClientRect() { return this.box; }
  setPointerCapture() {}
  querySelector() { return this; }
  replaceChildren(...c: unknown[]) { this.drawn = c; }
  contains(one: unknown) { return one === this; }
  closest() { return null; }
  focus() { this.focused++; }
  fire(name: string, e: object = {}) { this.heard[name]?.forEach((f) => f({ preventDefault() {}, stopPropagation() {}, isPrimary: true, button: 0, pointerId: 1, ...e })); }
}
function noteOn(runner: OperationRunner, project: string | null = "/p") {
  const parts: Record<string, Part> = {};
  for (const [, id] of shell.matchAll(/id="(note[a-z-]*)"/g)) parts[id] = new Part();
  Object.assign(parts["note"].dataset, { saving: "saving", kept: "kept {id}", keptPlain: "kept {id}", failed: "failed", away: "away" });
  for (const id of ["note-open", "note-panel", "note-layer"]) parts[id].hidden = true;
  const doc = new Part();
  const place = { step: "Step 9 of 9", tool: null as string | null, asked: [] as Point[], canvas: false, fingerprint: null as string | null, picture: (async () => null) as () => Promise<string | null> };
  const body = { dataset: {} as Record<string, string> };
  Object.assign(doc, {
    body, documentElement: { dataset: {}, clientWidth: 200 }, getElementById: (id: string) => parts[id] ?? (id === "step" ? { textContent: place.step } : null),
    createElementNS: () => new Part(), elementsFromPoint: (x: number, y: number) => (place.asked.push([x, y]), [parts["note-layer"], { closest: (what: string) => (what === (place.canvas ? "#canvas3d" : "[data-part]") ? { getAttribute: () => "led" } : null) }]),
  });
  const note = new NoteMode({ doc: doc as unknown as Document, runner, board: () => ({ ...nothing, project, fingerprint: place.fingerprint }), tool: () => place.tool, partAt3d: () => "r1", picture: () => place.picture() });
  note.ready();
  const draw = (...way: Point[]) => {
    parts["note-layer"].fire("pointerdown", { clientX: way[0][0], clientY: way[0][1] });
    for (const [clientX, clientY] of way.slice(1)) parts["note-layer"].fire("pointermove", { clientX, clientY });
    parts["note-layer"].fire("pointerup");
  };
  const key = (name: string, e: object = {}) => doc.fire("keydown", { key: name, target: null, ...e });
  return { note, parts, draw, key, doc, place, body };
}
const answered = (envelope: Record<string, unknown>): RunResult => ({ ok: true, structured: envelope, text: "" });
const kept = answered({ status: "ok", data: { id: "20261231-030000-ab12" } });

test("the button shows only when the host can run a tool, and N opens nothing before that", () => {
  const runner = new FakeOperationRunner();
  runner.canRun = false;
  const { parts, key } = noteOn(runner);
  key("n");
  expect([parts["note-open"].hidden, parts["note-panel"].hidden]).toEqual([true, true]);
});

test("a circle and an arrow with words are saved once, with the project, the names under them and the state, and the note is empty again", async () => {
  const runner = new FakeOperationRunner({ [ADD_OP]: kept });
  const { note, parts, draw } = noteOn(runner);
  parts["note-open"].fire("click");
  draw([20, 20], [60, 20], [60, 60], [20, 60], [20, 21]);
  parts["note-arrow"].fire("click");
  draw([0, 0], [100, 50]);
  parts["note-words"].value = "The label sits on the jumper";
  await Promise.all([note.save(), note.save()]); // a double press
  expect(runner.calls).toHaveLength(1);
  const { op, values } = runner.calls[0];
  const { marks, state } = values.capture as { marks: Array<{ kind: string; under: string[] }>; state: object };
  expect([op, values.project, values.text]).toEqual(["add-feedback", "/p", "The label sits on the jumper"]);
  expect(marks.map((mark) => [mark.kind, mark.under])).toEqual([["loop", ["led"]], ["arrow", ["led"]]]);
  expect(state).toEqual({ host: "app", screen: "board", view: "2d", step: "Step 9 of 9", width: 200 });
  expect(parts["note-said"].textContent).toBe("kept 20261231-030000-ab12");
  expect([parts["note-words"].value, parts["note-panel"].hidden, parts["note-layer"].drawn.length]).toEqual(["", true, 0]);
});

test("a page that knows no project leaves it out: its server fills in its own", async () => {
  const runner = new FakeOperationRunner({ [ADD_OP]: kept });
  const { note, parts } = noteOn(runner, null);
  parts["note-words"].value = "x";
  await note.save();
  expect("project" in runner.calls[0].values).toBe(false);
});

test("a note that is not kept loses nothing: the words and the marks stay, under spark's own sentence or the shell's", async () => {
  const refused = { status: "could-not-run", data: null, unchecked: [{ sentence: "a note's words are 1 to 4000 characters" }] };
  const thrown = { ...new FakeOperationRunner(), available: () => true, onChanged() {}, run: () => Promise.reject(new Error("gone")) } as OperationRunner;
  const cases: Array<[OperationRunner, string]> = [
    [new FakeOperationRunner({ [ADD_OP]: { ok: false, refused: false, finding: "spark says no" } }), "spark says no"],
    [new FakeOperationRunner({ [ADD_OP]: answered(refused) }), "a note's words are 1 to 4000 characters"],
    [new FakeOperationRunner(), "failed"],
    [thrown, "failed"],
  ];
  for (const [runner, says] of cases) {
    const { note, parts, draw } = noteOn(runner);
    note.open();
    draw([0, 0], [100, 50]);
    parts["note-words"].value = "keep me";
    await note.save();
    expect([parts["note-said"].textContent, parts["note-words"].value, parts["note-panel"].hidden, parts["note-layer"].drawn.length]).toEqual([says, "keep me", false, 2]);
    expect([parts["note-words"].readOnly, parts["note-save"].attributes.has("aria-disabled")]).toEqual([false, false]); // Save works again
  }
});

test("Undo takes the last mark, Clear takes all, and a tool pressed again gives the screen back", () => {
  const { note, parts, draw } = noteOn(new FakeOperationRunner());
  const marks = () => parts["note-layer"].drawn.length / 2; // a casing and an ink line for each
  note.open();
  for (const y of [10, 20, 30]) draw([0, y], [100, y]);
  parts["note-undo"].fire("click");
  expect(marks()).toBe(2);
  parts["note-clear"].fire("click");
  expect(marks()).toBe(0);
  parts["note-pen"].fire("click");
  expect([parts["note-layer"].dataset.tool, parts["note-pen"].attributes.get("aria-pressed")]).toEqual(["", "false"]);
  draw([0, 10], [100, 10]);
  expect(marks()).toBe(0);
});

test("N opens and Esc closes with the words and marks kept, and an N that is typed or held with Ctrl opens nothing", () => {
  const { parts, key, draw } = noteOn(new FakeOperationRunner());
  key("n", { target: { closest: () => ({}) } });
  key("n", { ctrlKey: true });
  expect(parts["note-panel"].hidden).toBe(true);
  key("n");
  expect(parts["note-panel"].hidden).toBe(false);
  draw([0, 0], [100, 50]);
  parts["note-words"].value = "half a thought";
  key("Escape");
  expect([parts["note-panel"].hidden, parts["note-layer"].hidden, parts["note-open"].focused]).toEqual([true, true, 1]);
  key("n");
  expect([parts["note-words"].value, parts["note-layer"].drawn.length]).toEqual(["half a thought", 2]);
});

test("a mark that is drawn while the note is on its way is not taken, so what is cleared is what was sent", async () => {
  let answer = (_: RunResult) => {};
  const runner = { available: () => true, onChanged() {}, run: () => new Promise<RunResult>((done) => (answer = done)) } as OperationRunner;
  const { note, parts, draw } = noteOn(runner);
  note.open();
  const saving = note.save();
  draw([0, 0], [100, 50]);
  expect([parts["note-layer"].drawn.length, parts["note-words"].readOnly]).toEqual([0, true]);
  await Bun.sleep(0); // the picture is made before the run
  answer(kept);
  await saving;
});

type Sent = { marks: Array<{ points: Point[]; under: string[] }>; state: Record<string, unknown> };
const sent = (runner: FakeOperationRunner) => runner.calls[0].values.capture as Sent;

test("a note says the screen its marks were drawn on, not the one that shows at Save, and the marks hide while another shows", async () => {
  const runner = new FakeOperationRunner({ [ADD_OP]: kept });
  const { note, parts, draw, place } = noteOn(runner);
  note.open();
  draw([0, 0], [100, 50]);
  place.step = "Step 1 of 9";
  note.moved();
  expect([parts["note-layer"].drawn.length, parts["note-said"].textContent]).toEqual([0, "away"]);
  parts["note-layer"].fire("pointerdown", { clientX: 0, clientY: 0 });
  parts["note-layer"].fire("pointermove", { clientX: 90, clientY: 50 });
  expect(parts["note-layer"].drawn.length).toBe(2); // the new stroke shows while it is drawn
  parts["note-layer"].fire("pointercancel");
  place.step = "Step 9 of 9";
  note.moved();
  expect([parts["note-layer"].drawn.length, parts["note-said"].textContent]).toEqual([2, ""]);
  place.step = "Step 1 of 9";
  await note.save();
  expect([sent(runner).state.step, sent(runner).marks.length]).toEqual(["Step 9 of 9", 1]);
  expect(parts["note-layer"].dataset.away).toBeUndefined();
});

test("a mark on another screen takes the place of the old marks, so no note mixes two screens", async () => {
  const runner = new FakeOperationRunner({ [ADD_OP]: kept });
  const { note, draw, place, body, parts } = noteOn(runner);
  note.open();
  draw([0, 0], [100, 50]);
  draw([0, 10], [100, 50]);
  [body.dataset.view, place.tool] = ["journey", "needs"];
  note.moved();
  draw([0, 20], [100, 50]);
  expect(parts["note-layer"].dataset.away).toBeUndefined();
  await note.save();
  expect([sent(runner).state.screen, sent(runner).marks.length]).toEqual(["needs", 1]);
});

test("only the pointer that began a stroke moves, ends or stops it, and only a main press begins one", () => {
  const { note, parts } = noteOn(new FakeOperationRunner());
  const layer = parts["note-layer"];
  const marks = () => layer.drawn.length / 2;
  note.open();
  layer.fire("pointerdown", { clientX: 0, clientY: 0, button: 2 });
  layer.fire("pointermove", { clientX: 90, clientY: 50 });
  layer.fire("pointerdown", { clientX: 0, clientY: 0, isPrimary: false, pointerId: 2 });
  layer.fire("pointermove", { clientX: 90, clientY: 50, pointerId: 2 });
  expect(marks()).toBe(0);
  layer.fire("pointerdown", { clientX: 0, clientY: 0 });
  layer.fire("pointermove", { clientX: 40, clientY: 0 });
  for (const other of ["pointermove", "pointerup", "pointercancel"]) layer.fire(other, { clientX: 0, clientY: 90, pointerId: 2 });
  layer.fire("pointermove", { clientX: 100, clientY: 0 });
  expect((layer.drawn[1] as Part).attributes.get("d")).toBe("M0.0 0.0 L40.0 0.0 L100.0 0.0");
  layer.fire("pointercancel");
  expect(marks()).toBe(0); // a stroke that the browser took away is no mark
  layer.fire("pointerup");
  expect(marks()).toBe(0);
});

test("on a scrolled page the points count from the page's corner and the names are asked where the pointer is", async () => {
  const runner = new FakeOperationRunner({ [ADD_OP]: kept });
  const { note, parts, draw, place } = noteOn(runner);
  parts["note-layer"].box = { left: 10, top: -50, width: 200, height: 100 };
  note.open();
  parts["note-arrow"].fire("click");
  draw([10, -50], [110, 0]);
  expect(place.asked).toEqual([[110, 0]]);
  await note.save();
  expect(sent(runner).marks[0].points).toEqual([[0, 0], [0.5, 0.5]]);
});

test("in the 3D view, whose canvas holds no elements, the view names the part", async () => {
  const runner = new FakeOperationRunner({ [ADD_OP]: kept });
  const { note, draw, place } = noteOn(runner);
  place.canvas = true;
  note.open();
  draw([0, 0], [100, 50]);
  await note.save();
  expect(sent(runner).marks[0].under).toEqual(["r1"]);
});

test("a key in the note's own row does not reach the board, and a page that does not serve the note shows no button", () => {
  const { note, parts } = noteOn(new FakeOperationRunner());
  let stopped = 0;
  parts["note"].fire("keydown", { key: "ArrowLeft", stopPropagation: () => stopped++ });
  expect(stopped).toBe(1);
  note.ready(false);
  expect(parts["note-open"].hidden).toBe(true);
});

const withPicture = answered({ status: "ok", data: { id: "20261231-030000-ab12", picture: true } });
const pictureSent = (runner: FakeOperationRunner, i = 0) => (runner.calls[i].values.capture as { picture_png_base64?: string }).picture_png_base64;

test("a note holds a picture of the screen, and the words say if it was kept", async () => {
  const runner = new FakeOperationRunner({ [ADD_OP]: withPicture });
  const { note, parts, place } = noteOn(runner);
  place.picture = async () => "iVBORw0";
  note.open();
  await note.save();
  expect([pictureSent(runner), parts["note-said"].textContent]).toEqual(["iVBORw0", "kept 20261231-030000-ab12"]);
});

test("a browser that cannot draw the page costs the picture and never the words", async () => {
  const runner = new FakeOperationRunner({ [ADD_OP]: kept });
  const { note, parts, place } = noteOn(runner);
  parts["note"].dataset.keptPlain = "kept {id}, no picture";
  place.picture = async () => { throw new Error("SecurityError"); };
  note.open();
  await note.save();
  expect(runner.calls[0].values.capture).not.toHaveProperty("picture_png_base64");
  expect(parts["note-said"].textContent).toBe("kept 20261231-030000-ab12, no picture");
});

test("a note whose marks are on another screen takes no picture of the one that shows", async () => {
  const runner = new FakeOperationRunner({ [ADD_OP]: kept });
  const { note, draw, place } = noteOn(runner);
  let asked = 0;
  place.picture = async () => (asked++, "iVBORw0");
  note.open();
  draw([0, 0], [100, 50]);
  place.step = "Step 1 of 9";
  note.moved();
  await note.save();
  expect([asked, pictureSent(runner)]).toEqual([0, undefined]);
});

test("after a Save with a picture that nobody answered the next goes without it, but not after spark's own answer", async () => {
  for (const [first, second] of [[{ ok: false, refused: true, finding: null }, undefined], [{ ok: false, refused: false, finding: "no words" }, "iVBORw0"]] as Array<[RunResult, string | undefined]>) {
    const runner = new FakeOperationRunner({ [ADD_OP]: first });
    const { note, place } = noteOn(runner);
    place.picture = async () => "iVBORw0";
    note.open();
    await note.save();
    await note.save();
    expect([pictureSent(runner, 0), pictureSent(runner, 1)]).toEqual(["iVBORw0", second]);
  }
});

test("the state is of the moment of Save, also when the page moves on while the picture is made", async () => {
  const runner = new FakeOperationRunner({ [ADD_OP]: kept });
  const { note, place } = noteOn(runner);
  place.picture = async () => ((place.step = "Step 1 of 9"), "iVBORw0");
  note.open();
  await note.save();
  expect(sent(runner).state.step).toBe("Step 9 of 9");
});

test("the picture is of the page as the person marked it, before the note says that it is on its way", async () => {
  const { note, parts, place } = noteOn(new FakeOperationRunner({ [ADD_OP]: kept }));
  let said = "none";
  place.picture = async () => ((said = parts["note-said"].textContent), null);
  note.open();
  await note.save();
  expect(said).toBe("");
});

test("a board that changed under the marks gives no picture: the circle would lie on another place", async () => {
  const runner = new FakeOperationRunner({ [ADD_OP]: kept });
  const { note, draw, place } = noteOn(runner);
  place.picture = async () => "iVBORw0";
  place.fingerprint = "before";
  note.open();
  draw([0, 0], [100, 50]);
  place.fingerprint = "after";
  await note.save();
  expect([pictureSent(runner), sent(runner).state.scene_fingerprint]).toEqual([undefined, "before"]);
});
