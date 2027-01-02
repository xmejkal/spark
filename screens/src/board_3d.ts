// The numbers of the 3D view (P1889): a breadboard scene in mm, with no DOM and no three. Python keeps every position; this only turns
// the scene's px into mm. Nothing that a check, a case or a record reads comes from here.
import { joinsAt, partsAt, veilAt } from "./player";
import { type BodyNote, type Family, type Part, type Scene, SceneError, type Seat, type SurfaceRelief } from "./scene";

// The scene's unit, 96 px to the inch (scripts/spark/layout/surface_record.py PX_PER_MM; tests/test_screens_contract.py keeps them equal).
export const PX_PER_MM = 96 / 25.4;
// How a part looks in 3D: its kind of shape and the look its parameters give (P1889 step 6), and its `lengths` (P1893): the mm its shape is built
// from, the family's verified sizes and its _mm drawing conventions merged (a size wins over a convention of the same name; test_part_families
// pins that no family has one). Which part stands and which lies flat is the core's answer, `parts[].body` (P2037, part_bodies.py): this only
// draws it.
export type Lengths = Record<string, number | number[]>;
type Shape3d = { kind: "led"; lens: string } | { kind: "resistor"; bands: string[] } | { kind: "button" };
// A kept model's look (P2037 PR 2b-2): the file by its sha256, and where the core seats it; the loader gives its meshes late (model_3d.ts), so a part with it lies flat until then.
export type StoredLook = { kind: "stored"; partId: string; sha256: string; seat: Seat }; // partId: the record that keeps the file (`show-model`'s part_id), not the scene's part id
export type Look3d = (Shape3d & { lengths: Lengths }) | StoredLook;
export interface Part3d {
  id: string;
  name: string; // the sheet's caption of it (the record's name, or its id where it has none), as the 2D sheet names it
  pins: [number, number][]; // mm, as a wire's ends
  look: Look3d | null; // null: no maker gave it a body (the core's `body.made_by`), or the model did not load, so it lies flat in the plate
  assumed: boolean; // spark chose its family (the circuit's resistor), as the 2D sheet says
  made: boolean; // a maker gave it a body (the core's `body.made_by`): with no look here, its model is not shown and `flatNote` names it (P2037 PR 2b-1)
}
// The scene's `surface.relief` in mm from the plate's corner: the channel's middle at `z`, the middle of every hole, and the sizes as the record gives them.
export interface Relief3d {
  channel: { z: number; width: number; mouth: number; depth: number };
  holes: { at: [number, number][]; mouth: number; inside: number; funnel: number; depth: number };
  table: [number, number, number, number]; // [left, top, width, height]: round all that is drawn
  corner: number;
  words: string | null; // the core's words for the sizes that nobody verified
}
export interface Board3d {
  size: [number, number]; // mm: the scene's view_box, with the picture's white margin
  origin: [number, number]; // px, the view_box's corner
  thickness: number | null; // mm, the scene's surface.thickness_mm. Null: no record holds it, so the board lies flat
  outline: [number, number, number, number] | null; // mm from the plate's corner: the body [left, top, width, height] (P1892), null with no record
  parts: Part3d[];
  relief: Relief3d | null; // the body's channel, holes and corners (P2037 PR 7a-2), null for a record with none
  notes: BodyNote[]; // P2037: the core's words for the parts that lie flat, each with `{parts}` (the scene's body_notes)
  note: string | null; // P2037: the core's sentence of the note that the sheet paints under the board (the scene's picture_note)
  flatNote: string | null; // P2037: the core's words, with `{parts}`, for a part that has a body whose model this screen does not show (the scene's flat_note)
}

// The lens colours an LED family names (parameters.lens_color), as the 3D lens: a look, not a fact. The core's LENS_COLORS
// (part_bodies.py) are these keys (test_screens_contract).
const LENSES: Record<string, string> = { red: "#e0161a", green: "#12b347", yellow: "#f2c010", blue: "#1760e8", white: "#f4f4f0" };
// The hex of each band colour name the core writes (family.bands), as data/part-families.json's cited color_code of
// resistor-axial-quarter-watt gives it (test_screens_contract pins them equal).
export const BAND_COLOURS: Record<string, string> = {
  black: "#000000", brown: "#993300", red: "#ff0000", orange: "#ff6600", yellow: "#ffff00", green: "#008000", blue: "#0000ff",
  violet: "#cc99ff", grey: "#969696", white: "#ffffff", gold: "#ffcc99", silver: "#c0c0c0",
};
// The kind of shape of each family the core's FamilyBodyMaker gives a body (FAMILY_BODIES, test_screens_contract).
const KINDS: Record<string, Shape3d["kind"]> = { "led-round-5mm": "led", "resistor-axial-quarter-watt": "resistor", "tactile-button-6mm": "button" };

// The look of a family the core gave a body: never null, never a throw (a throw would say "breadboard only"). The core checked its sizes,
// its pairs, its lens colour and its bands.
function familyLook(family: Family): Look3d {
  const lengths = Object.fromEntries(Object.entries({ ...family.conventions, ...family.sizes }).filter(([, value]) => value !== null)) as Lengths;
  const kind = KINDS[family.id];
  if (kind === "led") return { kind, lens: LENSES[String(family.parameters.lens_color)], lengths };
  if (kind === "resistor") return { kind, bands: (family.bands ?? []).map((name) => BAND_COLOURS[name]), lengths };
  return { kind: "button", lengths };
}
// The look of each maker the core may name in `body.made_by` (part_bodies.py BODY_MAKERS, test_screens_contract).
// A part with no look lies flat in the plate: a maker's body that lacks what its look needs gives null, never a throw.
const familyLookOf = (part: Part): Look3d | null => (part.family ? familyLook(part.family) : null);
const storedLook = ({ body }: Part): Look3d | null => (body?.model && body.seat ? { kind: "stored", partId: body.model.part_id, sha256: body.model.sha256, seat: body.seat } : null);
const BODIES: Record<string, (part: Part) => Look3d | null> = { family: familyLookOf, stored: storedLook };

// The 3D look of a part, or null when it lies flat: no maker gave it a body, or a maker this viewer has no look for.
export function lookOf(part: Part): Look3d | null {
  const made = part.body?.made_by;
  return made ? BODIES[made]?.(part) ?? null : null;
}

// shortcut: a part's name is its caption on the sheet (part_captions.py `PartCaption.words`); upgrade when the scene carries the name.
const ENTITIES: Record<string, string> = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'" };
const captionsOf = (svg: string): Map<string, string> =>
  new Map([...svg.matchAll(/<text ([^>]*)>([^<]*)<\/text>/g)].flatMap(([, attrs, words]) => {
    const id = /\bclass="caption"/.test(attrs) ? attrs.match(/\bdata-part="([^"]+)"/)?.[1] : undefined;
    return id ? [[id, words.replace(/&(amp|lt|gt|quot|apos);/g, (_, name: string) => ENTITIES[name])] as [string, string]] : [];
  }));

// The body's outline in mm from the plate's corner (x, y), from the scene's px.
const outlineMm = ([ox, oy, ow, oh]: [number, number, number, number], x: number, y: number): [number, number, number, number] =>
  [(ox - x) / PX_PER_MM, (oy - y) / PX_PER_MM, ow / PX_PER_MM, oh / PX_PER_MM];

const reliefMm = ({ channel, holes, table, corner_radius_mm, words }: SurfaceRelief, x: number, y: number): Relief3d => ({
  channel: { z: (channel.y - y) / PX_PER_MM, width: channel.width_mm, mouth: channel.mouth_mm, depth: channel.depth_mm },
  holes: { at: holes.at.map(([hx, hy]) => [(hx - x) / PX_PER_MM, (hy - y) / PX_PER_MM]), mouth: holes.mouth_mm, inside: holes.inside_mm, funnel: holes.funnel_mm, depth: holes.depth_mm },
  table: outlineMm(table, x, y),
  corner: corner_radius_mm,
  words,
});

// The board that the 3D view draws, or null for a scene that it does not draw: not a breadboard, or no view_box, holes or picture.
export function board3dOf(scene: Scene): Board3d | null {
  if (scene.surface.kind !== "breadboard" || !scene.view_box || !scene.holes || !scene.svg) return null;
  const [x, y, w, h] = scene.view_box;
  const at = new Map(scene.holes.map((hole) => [hole.name, hole.at]));
  const mm = (name: string): [number, number] => {
    const place = at.get(name);
    if (!place) throw new SceneError(`The scene names hole ${name} for a pin, and its holes do not hold it.`);
    return [(place[0] - x) / PX_PER_MM, (place[1] - y) / PX_PER_MM];
  };
  const names = captionsOf(scene.svg);
  const parts = (scene.parts ?? []).map((part) => ({
    id: part.id,
    name: names.get(part.id) ?? part.id,
    pins: part.pins.map((pin) => mm(pin.hole)),
    look: lookOf(part),
    assumed: part.family?.assumed === true,
    made: !!part.body?.made_by,
  }));
  const { outline: body, relief } = scene.surface;
  return { size: [w / PX_PER_MM, h / PX_PER_MM], origin: [x, y], thickness: scene.surface.thickness_mm, parts, outline: body && outlineMm(body, x, y), relief: relief && reliefMm(relief, x, y), notes: scene.body_notes ?? [], note: scene.picture_note, flatNote: scene.flat_note };
}

// Half a hole pitch: how far from its pins' box a point still hits a flat part. A reach for a pointer, not a size.
export const REACH_MM = 1.27;
// The flat part (no shape, `look === null`) that a point `at` (mm from the plate's corner) is on, or null. A flat part has no body in the scene, so it is the box of its pins.
// shortcut: a flat part is the box of its pins. If the scene gets a part's body (P1893), upgrade it.
// The smallest box wins where boxes overlap. The step is not asked: Pick.order gates the pick and the hover's words.
export function flatPartAt(board: Board3d, at: [number, number]): string | null {
  let found: string | null = null;
  let area = Infinity;
  for (const part of board.parts) {
    if (part.look !== null || part.pins.length === 0) continue;
    const xs = part.pins.map((pin) => pin[0]);
    const ys = part.pins.map((pin) => pin[1]);
    const [x0, x1, y0, y1] = [Math.min(...xs) - REACH_MM, Math.max(...xs) + REACH_MM, Math.min(...ys) - REACH_MM, Math.max(...ys) + REACH_MM];
    const size = (x1 - x0) * (y1 - y0);
    if (at[0] >= x0 && at[0] <= x1 && at[1] >= y0 && at[1] <= y1 && size < area) [found, area] = [part.id, size];
  }
  return found;
}

// What the 3D view shows at step n (P1948): the same parts and jumpers as the 2D view (player.ts, the one walk), and the step's spotlight as the
// veil draws it: the parts it names, and the jumpers whose step is n. A null spotlight (the first step, a step that opens nothing, a preview's last step) lights nothing.
export interface Step3d {
  parts: string[];
  wires: number[]; // the steps of the shown jumpers, as the join's `step`
  spotlight: { parts: string[]; wires: number[] } | null;
}
export function step3dAt(scene: Scene, n: number, preview: boolean, last: number): Step3d {
  const veil = veilAt(scene, n, preview, last);
  const wires = joinsAt(scene, n);
  return { parts: partsAt(scene, n), wires, spotlight: veil && { parts: veil.parts, wires: wires.filter((step) => step === n) } };
}
