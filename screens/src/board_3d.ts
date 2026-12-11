// The numbers of the 3D view (P1889): a breadboard scene in mm, with no DOM and no three. Python keeps every position; this only turns
// the scene's px into mm. Nothing that a check, a case or a record reads comes from here.
import { joinsAt, partsAt, veilAt } from "./player";
import { type Family, type Scene, SceneError } from "./scene";

// The scene's unit, 96 px to the inch (scripts/spark/breadboard/part_shape.py PX_PER_MM; tests/test_screens_contract.py keeps them equal).
export const PX_PER_MM = 96 / 25.4;
// temporary: P1892 #2709 (the breadboard's true size): Pololu's 400 point board, research/f-realism.md.
export const BOARD_THICKNESS_MM = 8.3;
// temporary: P1891 #2708 (the wire routes): the scene holds no route in 3D, so each jumper arches this high over the board.
export const WIRE_RISE_MM = 6;
// temporary: P1891 #2708: assumed, 1.4 mm insulation (research/f-realism.md).
export const WIRE_RADIUS_MM = 0.7;

export interface Wire3d {
  step: number;
  from: [number, number]; // mm from the board's corner, along the sheet's x and y
  to: [number, number];
  colour: string | null;
}
// How a part of a known family looks in 3D: its kind of shape and the look its parameters give (P1889 step 6). Looks only, no size.
export type Look3d = { kind: "led"; lens: string } | { kind: "resistor"; bands: string[] } | { kind: "button" };
export interface Part3d {
  id: string;
  name: string; // the sheet's caption of it (the record's name, or its id where it has none), as the 2D sheet names it
  pins: [number, number][]; // mm, as a wire's ends
  look: Look3d | null; // null: no family, or one that 3D has no shape for, so it lies flat in the plate
  assumed: boolean; // spark chose its family (the circuit's resistor), as the 2D sheet says
}
export interface Board3d {
  size: [number, number]; // temporary: P1891 #2708 (the outline): the scene's view_box, with the picture's white margin
  origin: [number, number]; // px, the view_box's corner
  wires: Wire3d[];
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

// The 3D look of a family, or null for none or a family with no shape here (the XIAO and every other board stay flat).
export function lookOf(family: Family | undefined): Look3d | null {
  if (!family) return null;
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

// shortcut: a wire's colour is read from its end dot on the sheet (svg_diagram.py `_jumper`); upgrade when #2708 adds joins[].color.
const coloursOf = (svg: string): Map<number, string> =>
  new Map([...svg.matchAll(/<g class="wire" data-step="(\d+)">.*?<circle [^>]*fill="([^"]+)"/g)].map((m) => [Number(m[1]), m[2]]));

// shortcut: a part's name is its caption on the sheet (part_captions.py `PartCaption.words`); upgrade when the scene carries the name.
const ENTITIES: Record<string, string> = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'" };
const captionsOf = (svg: string): Map<string, string> =>
  new Map([...svg.matchAll(/<text ([^>]*)>([^<]*)<\/text>/g)].flatMap(([, attrs, words]) => {
    const id = /\bclass="caption"/.test(attrs) ? attrs.match(/\bdata-part="([^"]+)"/)?.[1] : undefined;
    return id ? [[id, words.replace(/&(amp|lt|gt|quot|apos);/g, (_, name: string) => ENTITIES[name])] as [string, string]] : [];
  }));

// The board that the 3D view draws, or null for a scene that it does not draw: not a breadboard, or no view_box, holes or picture.
export function board3dOf(scene: Scene): Board3d | null {
  if (scene.surface.kind !== "breadboard" || !scene.view_box || !scene.holes || !scene.svg) return null;
  const [x, y, w, h] = scene.view_box;
  const at = new Map(scene.holes.map((hole) => [hole.name, hole.at]));
  const mm = (name: string): [number, number] => {
    const place = at.get(name);
    if (!place) throw new SceneError(`The scene names hole ${name} for a join or a pin, and its holes do not hold it.`);
    return [(place[0] - x) / PX_PER_MM, (place[1] - y) / PX_PER_MM];
  };
  const colours = coloursOf(scene.svg);
  const names = captionsOf(scene.svg);
  const wires = (scene.joins ?? []).map((join) => ({
    step: join.step,
    from: mm(join.holes[0]),
    to: mm(join.holes[1]),
    colour: colours.get(join.step) ?? null,
  }));
  const parts = (scene.parts ?? []).map((part) => ({
    id: part.id,
    name: names.get(part.id) ?? part.id,
    pins: part.pins.map((pin) => mm(pin.hole)),
    look: part.pins.length >= 2 ? lookOf(part.family) : null, // a shape stands on two pins or more
    assumed: part.family?.assumed === true,
  }));
  return { size: [w / PX_PER_MM, h / PX_PER_MM], origin: [x, y], wires, parts };
}

// What the 3D view shows at step n (P1948): the same parts and jumpers as the 2D view (player.ts, the one walk), and the step's spotlight as the
// veil draws it: the parts it names, and the jumpers whose step is n. A null spotlight (the first step, a step that opens nothing, a preview's last step) lights nothing.
export interface Step3d {
  parts: string[];
  wires: number[]; // the steps of the shown jumpers, as a Wire3d's `step`
  spotlight: { parts: string[]; wires: number[] } | null;
}
export function step3dAt(scene: Scene, n: number, preview: boolean, last: number): Step3d {
  const veil = veilAt(scene, n, preview, last);
  const wires = joinsAt(scene, n);
  return { parts: partsAt(scene, n), wires, spotlight: veil && { parts: veil.parts, wires: wires.filter((step) => step === n) } };
}
