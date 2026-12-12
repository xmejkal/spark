// The numbers of the 3D view (P1889): a breadboard scene in mm, with no DOM and no three. Python keeps every position; this only turns
// the scene's px into mm. Nothing that a check, a case or a record reads comes from here.
import { joinsAt, partsAt, veilAt } from "./player";
import { type Family, type Scene, SceneError } from "./scene";

// The scene's unit, 96 px to the inch (scripts/spark/layout/surface_record.py PX_PER_MM; tests/test_screens_contract.py keeps them equal).
export const PX_PER_MM = 96 / 25.4;
// How a part of a known family looks in 3D: its kind of shape and the look its parameters give (P1889 step 6), and its `lengths` (P1893):
// the mm its shape is built from, the family's verified sizes and its _mm drawing conventions merged (a size wins over a convention of the
// same name; test_part_families pins that no family has one).
export type Lengths = Record<string, number | number[]>;
type Shape3d = { kind: "led"; lens: string } | { kind: "resistor"; bands: string[] } | { kind: "button" };
export type Look3d = Shape3d & { lengths: Lengths };
export interface Part3d {
  id: string;
  name: string; // the sheet's caption of it (the record's name, or its id where it has none), as the 2D sheet names it
  pins: [number, number][]; // mm, as a wire's ends
  look: Look3d | null; // null: no family, or one that 3D has no shape for, so it lies flat in the plate
  assumed: boolean; // spark chose its family (the circuit's resistor), as the 2D sheet says
}
export interface Board3d {
  size: [number, number]; // mm: the scene's view_box, with the picture's white margin
  origin: [number, number]; // px, the view_box's corner
  thickness: number | null; // mm, the scene's surface.thickness_mm. Null: no record holds it, so the board lies flat
  outline: [number, number, number, number] | null; // mm from the plate's corner: the body [left, top, width, height] (P1892), null with no record
  parts: Part3d[];
}

// The lens colours an LED family names (parameters.lens_color), as the 3D lens: a look, not a fact.
const LENSES: Record<string, string> = { red: "#e0161a", green: "#12b347", yellow: "#f2c010", blue: "#1760e8", white: "#f4f4f0" };
// The resistor colour code by digit, in the hexes of data/part-families.json (resistor-axial-quarter-watt's color_code); gold is the
// family's tolerance band, and the multiplier of a value under 10 ohms.
const CODE = ["#000000", "#993300", "#ff0000", "#ff6600", "#ffff00", "#008000", "#0000ff", "#cc99ff", "#969696", "#ffffff"];
const GOLD = "#ffcc99";
const SUFFIX: Record<string, number> = { "": 1, k: 1e3, K: 1e3, M: 1e6 };

// The four bands of a value as the circuit writes it ("330", "4.7k", "10k", "1M"), or null for a value that is no number of ohms (1 ohm up).
export function bandsOf(ohms: unknown): string[] | null {
  const found = typeof ohms === "string" ? ohms.trim().match(/^(\d+(?:\.\d+)?)([kKM]?)$/) : null;
  const value = found ? Number(found[1]) * SUFFIX[found[2]] : NaN;
  if (!(value >= 1)) return null;
  let power = Math.floor(Math.log10(value)) - 1;
  let two = Math.round(value / 10 ** power);
  if (two === 100) [two, power] = [10, power + 1];
  if (power > 9) return null;
  return [CODE[Math.floor(two / 10)], CODE[two % 10], power < 0 ? GOLD : CODE[power], GOLD];
}

// The names of the lengths each shape is built from (part_shapes_3d.ts), and no number: a part that lacks one lies flat (P1893).
const NEEDS: Record<Look3d["kind"], string[]> = {
  led: ["lens_diameter_mm", "flange_diameter_mm", "flange_thickness_mm", "height_mm", "flat_from_center_mm"],
  resistor: ["body_length_mm", "body_diameter_mm", "lead_diameter_mm", "band_centers_mm", "band_width_mm"],
  button: ["body_mm", "body_height_mm", "height_mm", "plunger_diameter_mm"],
};

// The 3D look of a family, or null for none, a family with no shape here (the XIAO and every other board stay flat) or one whose
// shape lacks a size (P1893): a null size is one that no datasheet verified, and it is never filled. A size of the wrong form, or a
// pair that no part can have, lies flat too (review R2, A3), so a broken file never draws a wrong shape with no caption.
export function lookOf(family: Family | undefined): Look3d | null {
  const look = family ? shapeOf(family) : null;
  if (!look) return null;
  const lengths = Object.fromEntries(Object.entries({ ...family!.conventions, ...family!.sizes }).filter(([, value]) => value !== null)) as Lengths;
  return NEEDS[look.kind].every((name) => fitsAs(name, lengths[name], look)) && fitsTogether(look, lengths as Record<string, number>) ? { ...look, lengths } : null;
}

// A needed number is a finite length above 0; the band centres are a list of finite numbers, one for each band.
function fitsAs(name: string, value: unknown, look: Shape3d): boolean {
  if (name === "band_centers_mm") {
    return Array.isArray(value) && value.length >= (look.kind === "resistor" ? look.bands.length : 0) && value.every((x) => Number.isFinite(x));
  }
  return typeof value === "number" && Number.isFinite(value) && value > 0;
}

// The pairs a body must hold: the LED's flat inside its flange, and the button's plunger above its body.
function fitsTogether(look: Shape3d, mm: Record<string, number>): boolean {
  if (look.kind === "led") return mm.flat_from_center_mm <= mm.flange_diameter_mm / 2;
  if (look.kind === "button") return mm.height_mm > mm.body_height_mm;
  return true;
}

// The kind of shape and the look of a family's parameters, with no size yet.
function shapeOf(family: Family): Shape3d | null {
  if (family.id === "led-round-5mm") {
    const lens = LENSES[String(family.parameters.lens_color)];
    return lens ? { kind: "led", lens } : null;
  }
  if (family.id === "resistor-axial-quarter-watt") {
    const bands = bandsOf(family.parameters.ohms);
    return bands ? { kind: "resistor", bands } : null;
  }
  return family.id === "tactile-button-6mm" ? { kind: "button" } : null;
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
    look: part.pins.length >= 2 ? lookOf(part.family) : null, // a shape stands on two pins or more
    assumed: part.family?.assumed === true,
  }));
  const body = scene.surface.outline;
  return { size: [w / PX_PER_MM, h / PX_PER_MM], origin: [x, y], thickness: scene.surface.thickness_mm, parts, outline: body && outlineMm(body, x, y) };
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
