// Note mode (P2135 #3033): the person draws a circle, a line or an arrow over any screen of spark, writes what is wrong or missing, and Save keeps it as a
// feedback note through `add-feedback`, with what lies under each mark and what the screen showed. Save is the yes (the PO, 2026-12-14), so there is no preview.
// It works beside the board and the journey and changes nothing on them: the layer lies over the page only while a drawing tool is on.
// The words are the shell's (`#note`'s data-*) or a finding of Python's. The note holds no picture yet (PR 3b).
import { findingWords } from "./envelope";
import type { OperationRunner } from "./operation_runner";
import { isObj, type Obj, text } from "./view_parts";

export type Point = [number, number];
export type Tool = "pen" | "arrow";
export interface NoteMark {
  kind: "pen" | "loop" | "arrow";
  points: Point[]; // fractions of the page, each from 0 to 1
  under: string[]; // the names shown under the mark
}
export interface Size {
  width: number;
  height: number;
}
export type NameAt = (point: Point) => string | null; // the name shown at a point of the page, in px

export const ADD_OP = "add-feedback";
const MIN_PX = 6; // a shorter stroke is a tap
const CLOSED = 0.25; // a stroke whose ends are nearer than this part of its size is a circle
const GRID = 6; // a circle asks for the names at GRID x GRID places of its box
const MOST_NAMES = 12;
const MOST_POINTS = 200;
const NAME_LENGTH = 80;
const HEAD = { length: 14, spread: 0.5 }; // an arrow's head: px, and radians off its line

const distance = (a: Point, b: Point): number => Math.hypot(a[0] - b[0], a[1] - b[1]);
const boxOf = (path: readonly Point[]) => {
  const [xs, ys] = [path.map((p) => p[0]), path.map((p) => p[1])];
  const [x, y] = [Math.min(...xs), Math.min(...ys)];
  return { x, y, width: Math.max(...xs) - x, height: Math.max(...ys) - y };
};
const inside = ([x, y]: Point, path: readonly Point[]): boolean =>
  path.reduce((held, [ax, ay], i) => {
    const [bx, by] = path[(i + 1) % path.length];
    return ay > y !== by > y && x < ((bx - ax) * (y - ay)) / (by - ay) + ax ? !held : held;
  }, false);

// The places of a mark where the names are asked: the arrow's tip, all along a line, and the inside of a circle.
function placesOf(kind: NoteMark["kind"], path: readonly Point[]): readonly Point[] {
  if (kind === "arrow") return path.slice(-1);
  if (kind === "pen") return path;
  const box = boxOf(path);
  const steps = [...Array(GRID).keys()].map((i) => (i + 0.5) / GRID);
  return steps.flatMap((v) => steps.map((u): Point => [box.x + u * box.width, box.y + v * box.height])).filter((p) => inside(p, path));
}

// The mark of one stroke (px of the page of `size`), or null for a tap.
export function markOf(tool: Tool, stroke: readonly Point[], size: Size, nameAt: NameAt): NoteMark | null {
  if (stroke.length < 2 || size.width <= 0 || size.height <= 0) return null;
  const box = boxOf(stroke);
  const across = Math.max(box.width, box.height);
  if (across < MIN_PX) return null;
  const [first, last] = [stroke[0], stroke[stroke.length - 1]];
  const every = Math.ceil(stroke.length / MOST_POINTS);
  const path = tool === "arrow" ? [first, last] : stroke.filter((_, i) => i % every === 0 || i === stroke.length - 1);
  if (tool === "arrow" && distance(first, last) < MIN_PX) return null;
  const kind = tool === "arrow" ? "arrow" : distance(first, last) <= CLOSED * across ? "loop" : "pen";
  const names = placesOf(kind, path).map(nameAt).filter((name): name is string => !!name);
  const part = (value: number, whole: number): number => Math.round(Math.min(1, Math.max(0, value / whole)) * 1e4) / 1e4;
  return { kind, points: path.map(([x, y]) => [part(x, size.width), part(y, size.height)]), under: [...new Set(names)].slice(0, MOST_NAMES) };
}

// The SVG path of a mark on a page of `size`: a circle is closed, an arrow has its head.
export function pathOf(mark: Pick<NoteMark, "kind" | "points">, size: Size): string {
  const at = mark.points.map(([x, y]): Point => [x * size.width, y * size.height]);
  const line = (way: readonly Point[]): string => way.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join(" ");
  if (mark.kind !== "arrow") return line(at) + (mark.kind === "loop" ? " Z" : "");
  const [from, tip] = at;
  const angle = Math.atan2(tip[1] - from[1], tip[0] - from[0]);
  const side = (turn: number): Point => [tip[0] - HEAD.length * Math.cos(angle + turn), tip[1] - HEAD.length * Math.sin(angle + turn)];
  return `${line(at)} ${line([side(HEAD.spread), tip, side(-HEAD.spread)])}`;
}

// What an element is called on the screen: the board's part it belongs to, else the words of the nearest thing that a person reads or presses
// (`innerText` keeps the words of two lines apart).
const NAMED = "button, a, h1, h2, h3, h4, p, li, td, th, dt, dd, label, legend, summary";
export function nameOf(element: Pick<Element, "closest">): string | null {
  const part = element.closest("[data-part]")?.getAttribute("data-part");
  const near = part ? null : element.closest<HTMLElement>(NAMED);
  const words = part ?? (near?.innerText ?? near?.textContent)?.replace(/\s+/g, " ").trim();
  return words ? words.slice(0, NAME_LENGTH) : null;
}

// What of the board the App's drawer knows (AppDrawer.shown).
export interface ShownBoard {
  project: string | null;
  surface: string | null;
  fingerprint: string | null;
}
type Page = Pick<Document, "body" | "documentElement" | "getElementById">;

// What the screen says of itself, by the note's own keys (STATE_KEYS in scripts/platform_base/memory/feedback.py). A key with nothing to say is left out.
export function stateOf(doc: Page, width: number, tool: string | null, board: ShownBoard): Obj {
  const words = (id: string): string => doc.getElementById(id)?.textContent?.trim() ?? "";
  const { view, view3d, host } = doc.body.dataset;
  const said: Obj = { host: host ?? "app", screen: view === "journey" ? tool : "board", width, theme: doc.documentElement.dataset.theme };
  if (view !== "journey") Object.assign(said, { view: view3d === "on" ? "3d" : "2d", surface: board.surface, step: words("step"), pick: doc.getElementById("pickbar")?.hidden === false ? words("readout") : null, scene_fingerprint: board.fingerprint });
  return Object.fromEntries(Object.entries(said).filter(([, value]) => value !== null && value !== undefined && value !== ""));
}

// The keys of the state that say which screen it is: a mark belongs to the screen that it was drawn on.
const PLACE = ["screen", "view", "surface", "step"];
const samePlace = (a: Obj, b: Obj): boolean => PLACE.every((key) => a[key] === b[key]);

export interface NoteDeps {
  doc: Document;
  runner: OperationRunner;
  board: () => ShownBoard;
  tool: () => string | null; // the journey's tool on screen
  partAt3d: (x: number, y: number) => string | null; // the part under a point of the window in the 3D view, whose canvas holds no elements
  picture: () => Promise<string | null>; // the page as a PNG in base64, or null when the browser cannot draw it
}

const isTyping = (target: EventTarget | null): boolean => !!(target as Element | null)?.closest?.("input, textarea, select, [contenteditable]");

export class NoteMode {
  private marks: NoteMark[] = [];
  private drawnOn: Obj | null = null; // what the screen said at the first of the marks
  private stroke: Point[] = [];
  private pointer = -1; // the finger or the mouse that draws the stroke
  private tool: Tool | null = null;
  private saving = false;
  private plain = false; // the last Save with a picture got no answer: the next one goes without, in case the picture was too much
  private readonly root: HTMLElement;
  private readonly opener: HTMLButtonElement;
  private readonly panel: HTMLElement;
  private readonly words: HTMLTextAreaElement;
  private readonly said: HTMLElement;
  private readonly saver: HTMLButtonElement;
  private readonly layer: HTMLElement;
  private readonly tools: Record<Tool, HTMLButtonElement>;

  constructor(private d: NoteDeps) {
    this.root = this.get("note");
    this.opener = this.get("note-open");
    this.panel = this.get("note-panel");
    this.words = this.get("note-words");
    this.said = this.get("note-said");
    this.saver = this.get("note-save");
    this.layer = this.get("note-layer");
    this.tools = { pen: this.get("note-pen"), arrow: this.get("note-arrow") };
    this.opener.addEventListener("click", () => this.open());
    this.get("note-close").addEventListener("click", () => this.close());
    this.get("note-undo").addEventListener("click", () => this.keep(this.marks.slice(0, -1)));
    this.get("note-clear").addEventListener("click", () => this.keep([]));
    this.saver.addEventListener("click", () => void this.save());
    for (const tool of ["pen", "arrow"] as const) this.tools[tool].addEventListener("click", () => this.pick(this.tool === tool ? null : tool)); // off again: the page scrolls and takes presses
    this.layer.addEventListener("pointerdown", (e) => this.start(e));
    this.layer.addEventListener("pointermove", (e) => this.move(e));
    this.layer.addEventListener("pointerup", (e) => this.end(e));
    this.layer.addEventListener("pointercancel", (e) => this.drop(e));
    d.doc.addEventListener("keydown", (e) => this.key(e), true); // before the board's own keys: an Esc that leaves the note mode clears no pick
    this.root.addEventListener("keydown", (e) => e.stopPropagation()); // an arrow key in the words walks no step
  }

  private get<T extends HTMLElement>(id: string): T {
    return this.d.doc.getElementById(id) as T;
  }

  // The button shows once the host can run a tool. `served` false: this page's server does not list the note's.
  ready(served = true): void {
    this.opener.hidden = !served || !this.d.runner.available();
  }

  open(): void {
    if (this.opener.hidden || !this.panel.hidden) return;
    this.panel.hidden = false;
    this.root.dataset.open = "";
    this.opener.setAttribute("aria-expanded", "true");
    if (!this.saving) this.said.textContent = this.layer.dataset.away === undefined ? "" : this.root.dataset.away ?? "";
    this.pick("pen");
    this.tools.pen.focus();
  }

  // The words and the marks stay for the next open: a slip of Esc loses nothing.
  close(): void {
    this.panel.hidden = true;
    delete this.root.dataset.open;
    this.opener.setAttribute("aria-expanded", "false");
    this.pick(null);
    this.opener.focus();
  }

  private pick(tool: Tool | null): void {
    this.tool = tool;
    this.stroke = [];
    for (const name of ["pen", "arrow"] as const) this.tools[name].setAttribute("aria-pressed", String(name === tool));
    this.layer.dataset.tool = tool ?? "";
    this.layer.hidden = this.panel.hidden;
    this.draw();
  }

  private key(e: KeyboardEvent): void {
    if (e.isComposing || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === "Escape" && !this.panel.hidden) this.close();
    else if (e.key.toLowerCase() === "n" && this.panel.hidden && !this.opener.hidden && !isTyping(e.target)) this.open();
    else return;
    e.preventDefault();
    e.stopPropagation();
  }

  private at(e: PointerEvent): Point {
    const box = this.layer.getBoundingClientRect();
    return [e.clientX - box.left, e.clientY - box.top];
  }

  private start(e: PointerEvent): void {
    if (this.tool === null || !e.isPrimary || e.button !== 0) return;
    e.preventDefault();
    this.layer.setPointerCapture(e.pointerId);
    this.pointer = e.pointerId;
    this.stroke = [this.at(e)];
  }

  private move(e: PointerEvent): void {
    if (this.stroke.length === 0 || e.pointerId !== this.pointer) return;
    this.stroke.push(this.at(e));
    this.draw();
  }

  private end(e: PointerEvent): void {
    if (e.pointerId !== this.pointer) return; // another finger's
    const box = this.layer.getBoundingClientRect();
    const mark = this.tool && markOf(this.tool, this.stroke, box, ([x, y]) => this.nameAt(box.left + x, box.top + y));
    this.stroke = [];
    if (!mark || this.saving) return this.draw(); // a note that is on its way stays as it was sent
    const here = this.state();
    if (this.marks.length === 0 || !this.drawnOn || !samePlace(this.drawnOn, here)) [this.marks, this.drawnOn] = [[], here]; // a note is about one screen
    this.keep([...this.marks, mark]);
  }

  private drop(e: PointerEvent): void {
    if (e.pointerId !== this.pointer) return;
    this.stroke = [];
    this.draw();
  }

  private nameAt(x: number, y: number): string | null {
    const seen = this.d.doc.elementsFromPoint(x, y).find((one) => !this.layer.contains(one) && !this.root.contains(one));
    return seen?.closest("#canvas3d") ? this.d.partAt3d(x, y) : seen ? nameOf(seen) : null;
  }

  private state(): Obj {
    return stateOf(this.d.doc, this.layer.clientWidth || this.d.doc.documentElement.clientWidth, this.d.tool(), this.d.board());
  }

  // The page may show another screen or step now: marks of another one hide until the person is back there, and the note says so.
  moved(): void {
    const away = this.marks.length > 0 && this.drawnOn !== null && !samePlace(this.drawnOn, this.state());
    if (away === (this.layer.dataset.away !== undefined)) return;
    if (away) this.layer.dataset.away = "";
    else delete this.layer.dataset.away;
    this.draw();
    if (!this.saving && !this.panel.hidden) this.said.textContent = away ? this.root.dataset.away ?? "" : "";
  }

  private keep(marks: NoteMark[]): void {
    if (this.saving) return;
    this.marks = marks;
    this.draw();
    this.moved();
  }

  private draw(): void {
    const { width, height } = this.layer.getBoundingClientRect();
    const svg = this.layer.querySelector("svg")!;
    svg.setAttribute("viewBox", `0 0 ${width || 1} ${height || 1}`);
    const making = this.tool && markOf(this.tool, this.stroke, { width, height }, () => null);
    const shown = this.layer.dataset.away === undefined ? this.marks : [];
    const ways = [...shown, ...(making ? [making] : [])].map((mark) => pathOf(mark, { width, height }));
    svg.replaceChildren(...ways.flatMap((d) => ["casing", "ink"].map((cls) => {
      const path = this.d.doc.createElementNS(svg.namespaceURI, "path");
      path.setAttribute("d", d);
      path.setAttribute("class", cls);
      return path;
    })));
  }

  async save(): Promise<void> {
    if (this.saving) return;
    this.saving = true;
    const capture = { marks: this.marks, state: (this.marks.length > 0 && this.drawnOn) || this.state() }; // marks: the screen that they were drawn on
    // Before the words below, which may push the page down under its marks. None of another screen, or of a board that changed under the marks.
    const drawing = this.plain || this.layer.dataset.away !== undefined || capture.state.scene_fingerprint !== this.state().scene_fingerprint ? null : this.d.picture().catch(() => null);
    this.words.readOnly = true;
    this.saver.setAttribute("aria-disabled", "true"); // not `disabled`: the focus stays on it
    this.said.textContent = this.root.dataset.saving ?? "";
    const board = this.d.board();
    const picture = await drawing;
    const values = {
      text: this.words.value,
      ...(board.project ? { project: board.project } : {}), // a page's server fills in its own
      capture: { ...capture, ...(picture && { picture_png_base64: picture }) },
    };
    let words = this.root.dataset.failed ?? "";
    let id = "";
    let answered = false;
    let pictured = false;
    try {
      const ran = await this.d.runner.run(ADD_OP, values);
      answered = ran.ok || !ran.refused;
      pictured = ran.ok && isObj(ran.structured.data) && ran.structured.data.picture === true;
      id = ran.ok && isObj(ran.structured.data) ? text(ran.structured.data.id) : "";
      words = (ran.ok ? findingWords(ran.structured) : ran.finding) ?? words;
    } catch {
      // the shell's words: nobody knows whether it was kept
    }
    this.plain = !answered && picture !== null;
    this.saving = false;
    this.words.readOnly = false;
    this.saver.removeAttribute("aria-disabled");
    if (id) {
      this.words.value = "";
      this.marks = [];
      this.draw();
      this.moved();
      if (!this.panel.hidden) this.close();
      words = ((pictured ? this.root.dataset.kept : this.root.dataset.keptPlain) ?? "").replace("{id}", id);
    }
    this.said.textContent = words;
  }
}
