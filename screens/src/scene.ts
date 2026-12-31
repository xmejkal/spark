// The scene of schema 1: show-layout's `data` (scripts/spark/layout/surface_kind.py SCENE_SCHEMA,
// docs/guide/agents/layout.md). Python writes it; this file only reads it. A null stays null.

export const SCHEMA = 1;
// The Operations whose answer is a written or previewed edit of the layout, drawn the same way: edit-layout's, and the undo and redo of it (P1629).
export const EDIT_OPS = ["edit-layout", "undo-layout-edit", "redo-layout-edit"];

export interface Hole {
  name: string;
  group: string;
  at: [number, number];
  taken_by: { part?: string; join?: number; body?: boolean } | null;
}
export interface Part {
  id: string;
  step: number | null;
  turn: number;
  moves_with?: string; // the id of the part this one only moves with (a resistor, with the part its leg joins): spark refuses its edit, so it has no grab (P1646)
  words?: string; // what a person reads and Claude is told of the part, as Python wrote it (P1483); a part with none is not pickable
  pins: { pin: string; hole: string; step: number | null }[];
  family?: Family; // P1889: the family the 2D picture draws it by; a part with none has no key
  body?: Body; // P2037: the 3D body the core picked (a breadboard part's); a perfboard part has none
}
export interface ModelBox {
  lo: number[]; // mm, x y z, the model's own frame
  hi: number[];
}
export interface Seat {
  turn_deg: number; // degrees about the board's up axis, as the core says
  lift_mm: number; // mm above the board's face
}
// Which maker gave a part its 3D body (P2037): `made_by` null means it lies flat, and each decline says why, with the fields it lacked.
export interface Body {
  made_by: string | null;
  declines: { maker: string; reason: string; missing: string[] }[];
  // P2037 PR 2: a `stored` body's facts: its file (by sha256; never a path or bytes), where it sits, and what nobody verified
  model?: { part_id: string; sha256: string; bytes: number; triangles: number; box_mm: ModelBox };
  seat?: Seat;
  not_verified?: { name: string; words: string; value: unknown; origin: string }[];
}
// The words of the parts that lie flat (P2037): `words` holds `{parts}` once, for the sheet's names of the parts shown at the step.
export interface BodyNote {
  words: string;
  parts: string[];
}
// Which family a part is (data/part-families.json) and its own values, as Python's picture_makers.family_of gives them. `assumed` only when
// spark chose the family (the circuit's resistor with a value and no record), as the 2D sheet says.
export interface Family {
  id: string;
  parameters: Record<string, unknown>;
  assumed?: true;
  sizes?: Record<string, number | number[] | null>; // P1893: the family's _mm facts, a verified value or null
  conventions?: Record<string, number | number[]>; // P1893: its _mm drawing choices, spark's own, never a datasheet fact
  bands?: string[]; // P2037: a resistor's band colours by name (the core's ohms rule), never a hex
}
export interface Join {
  kind: string;
  holes: string[];
  ends: string[];
  step: number;
  // A breadboard jumper's allowed holes (P1746), one list per end in `holes`' order: Python's, never computed here.
  allowed_holes?: string[][];
}
// What one step is about, for the App's veil (P1549): the holes and the parts that it puts in. Python writes it for a breadboard's steps after the first.
export interface Spotlight {
  holes: string[];
  parts: string[];
}
export interface Step {
  number: number;
  words: string;
  holes?: string | null;
  // The two holes of the step's jumper, as its words say them (P1267 PR 2); null for a step with no jumper. The viewer draws nothing from them.
  from?: string | null;
  to?: string | null;
  spotlight?: Spotlight;
}
export interface Edit {
  part: string;
  pin: string;
  hole: string;
  turn: number;
  kept: boolean | null;
}
export interface JoinEdit {
  ends: string[];
  holes: string[];
  kept: boolean | null;
}
// What an edit-layout or undo would hold (P1485): the words of the newest edit that can be undone, the words of the edit a redo brings back
// (P1629), and how many each side holds.
export interface History {
  last: string | null;
  redo_last: string | null;
  undo: number;
  redo: number;
}
// What to check before power (P888): the sheet's "Before you power it" as data. Python says each item's words in `said`; this file draws none.
export interface BeforePowerItem {
  kind: string;
  subject: string;
  pin: string | null;
  record: string | null;
  said: string | null;
  users: string[];
}
export interface BeforePower {
  items: BeforePowerItem[];
  records: string[];
}
// The breadboard's body for the 3D view (P2037 PR 7a-2): the channel's middle (`y`) and every hole's in px, the sizes in mm as the record gives them, and the core's words for those nobody verified.
export interface SurfaceRelief {
  channel: { y: number; width_mm: number; mouth_mm: number; depth_mm: number };
  holes: { at: [number, number][]; mouth_mm: number; inside_mm: number; funnel_mm: number; depth_mm: number };
  table: [number, number, number, number]; // px: all that is drawn, without the note's room
  corner_radius_mm: number;
  words: string | null;
}
export interface Scene {
  schema: typeof SCHEMA;
  // outline: the body as drawn, [left, top, width, height] in px, null with no record (P1892, only with --svg); relief: null for a record with none (P2037)
  surface: { id: string; kind: string; record: string | null; title: string | null; thickness_mm: number | null; outline: [number, number, number, number] | null; relief: SurfaceRelief | null };
  surfaces: string[];
  holes: Hole[] | null;
  parts: Part[] | null;
  joins: Join[] | null;
  steps: Step[];
  edits: Edit[];
  join_edits: JoinEdit[];
  view_box: [number, number, number, number] | null;
  svg: string | null;
  undrawn: string | null; // P1717: with the picture, Python's one sentence for the jumpers not drawn, or null
  picture_note: string | null; // P2037: with the picture, the note painted under a breadboard in one sentence, for the 3D view, whose table is plain
  body_notes: BodyNote[] | null; // P2037: with the picture, the flat parts' words; null on a perfboard or with no picture
  flat_note: string | null; // P2037: with the picture, the words for a part whose model this screen does not show, with `{parts}` once; null on a perfboard or with no picture
  fingerprint: string | null; // show-layout's sha256 of what the scene is drawn from (P1579); null in an edit-layout's scene
  history: History | null; // show-layout's counts of undo and redo (P1579); null in an edit-layout's scene
  before_power: BeforePower | null; // show-layout's items to check before power (P888); null in an edit-layout's scene
  finished_words: string | null; // show-layout's sentence for a board opened on its last step (P1854); null on a board of one step or with a finding, and in an edit-layout's scene
}

export class SceneError extends Error {
  override name = "SceneError";
}

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);
const isInt = (v: unknown): v is number => Number.isInteger(v);
const isStr = (v: unknown): v is string => typeof v === "string";

function list<T>(key: string, v: unknown, ok: (x: unknown) => boolean, nullable: boolean): T[] | null {
  if (v === null && nullable) return null;
  if (!Array.isArray(v)) throw new SceneError(`The scene's ${key} is not a list.`);
  v.forEach((x, i) => {
    if (!ok(x)) throw new SceneError(`The scene's ${key}[${i}] does not fit schema 1.`);
  });
  return v as T[];
}

const okHole = (x: unknown): boolean =>
  isObj(x) && isStr(x.name) && isStr(x.group) && Array.isArray(x.at) && x.at.length === 2 && x.at.every((n) => typeof n === "number") &&
  (x.taken_by === null || isObj(x.taken_by));
const okPin = (x: unknown): boolean => isObj(x) && isStr(x.pin) && isStr(x.hole) && (x.step === null || isInt(x.step));
// P1893: a family's size is a finite number or a list of them; `nulls` lets a size that no datasheet verified be null
const isLength = (v: unknown): boolean => Number.isFinite(v) || (Array.isArray(v) && v.every((n) => Number.isFinite(n)));
const okLengths = (v: unknown, nulls: boolean): boolean =>
  v === undefined || (isObj(v) && Object.values(v).every((n) => (nulls && n === null) || isLength(n)));
const okStrings = (v: unknown): boolean => Array.isArray(v) && v.every(isStr);
const okFamily = (f: unknown): boolean =>
  isObj(f) && isStr(f.id) && isObj(f.parameters) && (f.assumed === undefined || f.assumed === true) && okLengths(f.sizes, true) &&
  okLengths(f.conventions, false) && (f.bands === undefined || okStrings(f.bands));
const okDecline = (d: unknown): boolean => isObj(d) && isStr(d.maker) && isStr(d.reason) && okStrings(d.missing);
const okBody = (b: unknown): boolean => isObj(b) && (b.made_by === null || isStr(b.made_by)) && Array.isArray(b.declines) && b.declines.every(okDecline);
const okBodyNote = (x: unknown): boolean => isObj(x) && isStr(x.words) && okStrings(x.parts);
const okPart = (x: unknown): boolean =>
  isObj(x) && isStr(x.id) && (x.step === null || isInt(x.step)) && isInt(x.turn) && Array.isArray(x.pins) && x.pins.every(okPin) &&
  (x.words === undefined || isStr(x.words)) && (x.moves_with === undefined || isStr(x.moves_with)) &&
  (x.family === undefined || okFamily(x.family)) && (x.body === undefined || okBody(x.body));
const okJoin = (x: unknown): boolean =>
  isObj(x) && isStr(x.kind) && Array.isArray(x.holes) && Array.isArray(x.ends) && isInt(x.step) &&
  (x.allowed_holes === undefined || (Array.isArray(x.allowed_holes) && x.allowed_holes.every((e) => Array.isArray(e) && e.every(isStr))));
const okEdit = (x: unknown): boolean =>
  isObj(x) && isStr(x.part) && isStr(x.pin) && isStr(x.hole) && isInt(x.turn) &&
  (x.kept === null || typeof x.kept === "boolean");
const okJoinEdit = (x: unknown): boolean =>
  isObj(x) && Array.isArray(x.ends) && (x.ends.length === 1 || x.ends.length === 2) && x.ends.every(isStr) && Array.isArray(x.holes) && x.holes.every(isStr) &&
  (x.kept === null || typeof x.kept === "boolean");
const okSpotlight = (x: unknown): boolean =>
  isObj(x) && Array.isArray(x.holes) && x.holes.every(isStr) && Array.isArray(x.parts) && x.parts.every(isStr);
const okMaybe = (x: unknown): boolean => x === undefined || x === null || isStr(x);
const okStep = (x: unknown): boolean => isObj(x) && isInt(x.number) && isStr(x.words) && okMaybe(x.holes) && okMaybe(x.from) && okMaybe(x.to) && (x.spotlight === undefined || okSpotlight(x.spotlight));

// Four finite numbers whose width and height are above 0 (P1892).
const okOutline = (x: unknown): boolean =>
  Array.isArray(x) && x.length === 4 && x.every((n) => typeof n === "number" && Number.isFinite(n)) && x[2] > 0 && x[3] > 0;

const above0 = (x: unknown): boolean => typeof x === "number" && Number.isFinite(x) && x > 0;
const from0 = (x: unknown): boolean => x === 0 || above0(x);
const okRelief = (x: unknown): boolean =>
  isObj(x) && isObj(x.channel) && Number.isFinite(x.channel.y) && [x.channel.width_mm, x.channel.mouth_mm, x.channel.depth_mm].every(above0) &&
  isObj(x.holes) && [x.holes.mouth_mm, x.holes.inside_mm, x.holes.depth_mm].every(above0) && from0(x.holes.funnel_mm) &&
  Array.isArray(x.holes.at) && x.holes.at.every((at) => Array.isArray(at) && at.length === 2 && at.every(Number.isFinite)) &&
  okOutline(x.table) && from0(x.corner_radius_mm) && (x.words === null || isStr(x.words));

// Read a scene of schema 1, or throw a SceneError that says what does not fit.
export function readScene(value: unknown): Scene {
  if (!isObj(value)) throw new SceneError("The scene is not an object.");
  if (value.schema !== SCHEMA) {
    throw new SceneError(`The scene has schema ${String(value.schema)}; this viewer reads schema ${SCHEMA} only.`);
  }
  const surface = value.surface;
  if (!isObj(surface) || !isStr(surface.id) || !isStr(surface.kind) ||
      !(surface.record === null || isStr(surface.record)) || !(surface.title == null || isStr(surface.title)) ||
      !(surface.thickness_mm == null || (typeof surface.thickness_mm === "number" && surface.thickness_mm > 0 && Number.isFinite(surface.thickness_mm))) ||
      !(surface.outline == null || okOutline(surface.outline)) || !(surface.relief == null || okRelief(surface.relief))) {
    throw new SceneError("The scene's surface does not fit schema 1.");
  }
  const viewBox = value.view_box;
  if (viewBox !== null && viewBox !== undefined &&
      !(Array.isArray(viewBox) && viewBox.length === 4 && viewBox.every((n) => typeof n === "number"))) {
    throw new SceneError("The scene's view_box is not four numbers.");
  }
  const svg = value.svg;
  if (svg !== null && svg !== undefined && !isStr(svg)) throw new SceneError("The scene's svg is not text.");
  const undrawn = value.undrawn;
  if (undrawn !== null && undrawn !== undefined && !isStr(undrawn)) throw new SceneError("The scene's undrawn is not text.");
  const pictureNote = value.picture_note;
  if (pictureNote !== null && pictureNote !== undefined && !isStr(pictureNote)) throw new SceneError("The scene's picture_note is not text.");
  const finished = value.finished_words;
  if (finished !== null && finished !== undefined && !isStr(finished)) throw new SceneError("The scene's finished_words is not text.");
  const fingerprint = value.fingerprint;
  if (fingerprint !== null && fingerprint !== undefined && !isStr(fingerprint)) throw new SceneError("The scene's fingerprint is not text.");
  const history = value.history;
  if (history !== null && history !== undefined && !(isObj(history) && (history.last === null || isStr(history.last)) && (history.redo_last === null || isStr(history.redo_last)) && isInt(history.undo) && isInt(history.redo))) {
    throw new SceneError("The scene's history does not fit schema 1.");
  }
  const power = value.before_power;
  if (power !== null && power !== undefined && !(isObj(power) && Array.isArray(power.items) && Array.isArray(power.records))) {
    throw new SceneError("The scene's before_power does not fit schema 1.");
  }
  return {
    schema: SCHEMA,
    surface: { ...surface, title: surface.title ?? null, thickness_mm: surface.thickness_mm ?? null, outline: surface.outline ?? null, relief: surface.relief ?? null } as Scene["surface"], // a scene with no title, thickness, outline or relief key has none
    surfaces: list<string>("surfaces", value.surfaces, isStr, false) as string[],
    holes: list<Hole>("holes", value.holes, okHole, true),
    parts: list<Part>("parts", value.parts, okPart, true),
    joins: list<Join>("joins", value.joins, okJoin, true),
    steps: list<Step>("steps", value.steps, okStep, false) as Step[],
    edits: list<Edit>("edits", value.edits, okEdit, false) as Edit[],
    join_edits: list<JoinEdit>("join_edits", value.join_edits, okJoinEdit, false) as JoinEdit[],
    view_box: (viewBox ?? null) as Scene["view_box"],
    svg: (svg ?? null) as string | null,
    undrawn: (undrawn ?? null) as string | null,
    picture_note: (value.picture_note ?? null) as string | null,
    body_notes: value.body_notes == null ? null : list<BodyNote>("body_notes", value.body_notes, okBodyNote, false),
    flat_note: (value.flat_note ?? null) as string | null,
    fingerprint: (fingerprint ?? null) as string | null,
    history: (history ?? null) as History | null,
    before_power: (power ?? null) as BeforePower | null,
    finished_words: (finished ?? null) as string | null,
  };
}

// The scene of one answer that holds a picture: show-layout's envelope (the scene is its `data`), or edit-layout's, the move
// preview of P1491 (the scene is its `data.scene`). The envelope is the one the CLI prints with --json.
export function sceneOf(answer: unknown): Scene {
  if (!isObj(answer)) throw new SceneError("The answer is not an object.");
  if (EDIT_OPS.includes(answer.op as string)) {
    if (!isObj(answer.data) || !isObj(answer.data.scene)) throw new SceneError("The answer of an edit holds no scene to draw.");
    return readScene(answer.data.scene);
  }
  if (answer.op !== "show-layout") {
    throw new SceneError(`The answer is of ${String(answer.op)}, not show-layout or an edit.`);
  }
  return readScene(answer.data);
}
