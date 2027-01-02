// spark's own shapes of three basic parts for the 3D view (P1889 step 6), first drawn in P1873's trial (docs/discovery/2026-12-11-p1873-3d-parts/
// trial/parts-own.js): the 5 mm LED, the axial resistor and the 6 x 6 tactile button. One unit is one mm, y 0 the board's face. Every size comes
// from the part's look's `lengths` (board_3d.ts lookOf): its family's cited sizes and drawing conventions (P1893); a shape holds none of its own. What no
// datasheet dimensions is not drawn: the legs under the face (but for the end of a resistor's, `dip`), the LED's stand-off, the resistor's bulged ends, the button's cover and terminals.
// The colours are the trial's looks, not sizes.
import {
  CurvePath, CylinderGeometry, ExtrudeGeometry, Group, LatheGeometry, LineCurve3, type Material, Mesh, MeshPhysicalMaterial,
  MeshStandardMaterial, QuadraticBezierCurve3, Shape, TubeGeometry, Vector2, Vector3,
} from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import type { Lengths, Look3d, Part3d } from "./board_3d";

const V = (x: number, y: number, z: number) => new Vector3(x, y, z);
const plain = (color: number | string, more = {}) => new MeshStandardMaterial({ color, roughness: 0.5, ...more });
const metal = (color: number, more = {}) => plain(color, { metalness: 1, roughness: 0.3, ...more });
const gloss = (color: number | string, more = {}) => new MeshPhysicalMaterial({ color, roughness: 0.3, clearcoat: 0.6, clearcoatRoughness: 0.25, ...more });

function add(g: Group, geometry: ConstructorParameters<typeof Mesh>[0], material: Material, x = 0, y = 0, z = 0): Mesh {
  const mesh = new Mesh(geometry, material);
  mesh.position.set(x, y, z);
  mesh.castShadow = true;
  g.add(mesh);
  return mesh;
}
// A look constant, not a size: how round a box's edges are (no datasheet dimensions it).
const CORNER = 0.3;
// A look constant with no unit: a band stands this many times the body's radius, a hair proud of it so that it shows (as FILL in viewer_3d.ts).
const BAND_PROUD = 1.01;
const box = (g: Group, w: number, h: number, d: number, m: Material, x: number, y: number, z: number) =>
  add(g, new RoundedBoxGeometry(w, h, d, 3, Math.min(CORNER, w / 2.01, h / 2.01, d / 2.01)), m, x, y, z);
const lathe = (g: Group, profile: number[][], m: Material, x = 0, y = 0, z = 0) =>
  add(g, new LatheGeometry(profile.map(([a, b]) => new Vector2(a, b)), 48), m, x, y, z);
// A leg: straight runs with a round bend of `bend` at each corner.
function wire(g: Group, points: Vector3[], radius: number, bend: number, m: Material): void {
  const path = new CurvePath<Vector3>();
  let from = points[0];
  for (let i = 1; i < points.length - 1; i++) {
    const a = points[i].clone().add(from.clone().sub(points[i]).setLength(bend));
    const b = points[i].clone().add(points[i + 1].clone().sub(points[i]).setLength(bend));
    path.add(new LineCurve3(from, a));
    path.add(new QuadraticBezierCurve3(a, points[i], b));
    from = b;
  }
  path.add(new LineCurve3(from, points[points.length - 1]));
  add(g, new TubeGeometry(path, 48, radius, 8), m);
}

const LEG = () => metal(0xd4d4ce, { roughness: 0.32 });

// The LED, its anode on local -x and its cathode on +x. The flange sits on the face, and the lens's dome tops it at height_mm (from the
// flange's back to the lens's top). The datasheet does not dimension the dome, so it is a half sphere of the lens's radius. The flat is on
// local +x: the family's fact flat_side says the cathode, and the cathode is the last pin, as the record's pin_order is ["A", "K"].
export function led(lens: string, s: Lengths): Group {
  const mm = s as Record<string, number>;
  const g = new Group();
  const glass = new MeshPhysicalMaterial({ color: lens, roughness: 0.08, transparent: true, opacity: 0.72, clearcoat: 1, emissive: lens, emissiveIntensity: 0.12, depthWrite: false });
  const rim = new Shape();
  const flange = mm.flange_diameter_mm / 2;
  const cut = Math.acos(mm.flat_from_center_mm / flange);
  rim.absarc(0, 0, flange, cut, Math.PI * 2 - cut, false);
  add(g, new ExtrudeGeometry(rim, { depth: mm.flange_thickness_mm, bevelEnabled: false, curveSegments: 48 }).rotateX(-Math.PI / 2), glass, 0, 0, 0);
  const r = mm.lens_diameter_mm / 2;
  const domeFoot = mm.height_mm - mm.lens_diameter_mm / 2;
  const profile = [[r, mm.flange_thickness_mm]];
  for (let a = 0; a <= 90; a += 6) profile.push([r * Math.cos((a * Math.PI) / 180), domeFoot + r * Math.sin((a * Math.PI) / 180)]);
  lathe(g, profile, glass).renderOrder = 1;
  return g;
}

// The resistor, its legs on local -x and +x, `span` apart, with its four bands at the family's band centres. Its body rests on the face. A leg ends `dip` under
// the face: 0 on a flat board, the funnel's depth over an open hole (P2037 PR 7a-2), so it goes into the hole and does not stop in the air over it.
export function resistor(bands: string[], span: number, s: Lengths, dip = 0): Group {
  const mm = s as Record<string, number>;
  const centers = s.band_centers_mm as number[];
  const g = new Group();
  const y = mm.body_diameter_mm / 2; // the axis: the body rests on the face
  const half = mm.body_length_mm / 2;
  add(g, new CylinderGeometry(mm.body_diameter_mm / 2, mm.body_diameter_mm / 2, mm.body_length_mm, 48).rotateZ(-Math.PI / 2), gloss(0xd5b684), 0, y, 0);
  bands.forEach((colour, i) => {
    const r = (mm.body_diameter_mm / 2) * BAND_PROUD;
    add(g, new CylinderGeometry(r, r, mm.band_width_mm, 48, 1, true).rotateZ(-Math.PI / 2), gloss(colour), centers[i], y, 0);
  });
  for (const side of [-1, 1]) {
    // a look choice, no datasheet's: each lead bends by its own diameter. No span gives NaN (the refuter's 2.54 to 15.24 runs)
    wire(g, [V(side * half, y, 0), V((side * span) / 2, y, 0), V((side * span) / 2, -dip, 0)], mm.lead_diameter_mm / 2, mm.lead_diameter_mm, LEG());
  }
  return g;
}

// The Omron B3F-1000 button: its body on the face, its plunger up to height_mm. Its square body stands square to the board's grid.
export function button(s: Lengths): Group {
  const mm = s as Record<string, number>;
  const g = new Group();
  box(g, mm.body_mm, mm.body_height_mm, mm.body_mm, plain(0x1b1c1f, { roughness: 0.42 }), 0, mm.body_height_mm / 2, 0);
  const plunger = mm.height_mm - mm.body_height_mm;
  add(g, new CylinderGeometry(mm.plunger_diameter_mm / 2, mm.plunger_diameter_mm / 2, plunger, 48), plain(0x222327, { roughness: 0.32 }), 0, mm.body_height_mm + plunger / 2, 0);
  return g;
}

export const middle = (pins: [number, number][]): [number, number] => [
  pins.reduce((sum, p) => sum + p[0], 0) / pins.length,
  pins.reduce((sum, p) => sum + p[1], 0) / pins.length,
];

// A part's shape at its pins, or null for a part with no look (it stays flat in the plate). Its local x runs from its first pin to its last,
// except the button's: a square body and a round plunger, so it stands square to the board's grid (from its first pin to its last is a diagonal).
export function shapeOf(part: Part3d, dip = 0): Group | null {
  const look: Look3d | null = part.look;
  if (!look || look.kind === "stored") return null; // a kept model is not a shape: model_3d.ts places it, late
  const [first, last] = [part.pins[0], part.pins[part.pins.length - 1]];
  let shape: Group;
  let turn = Math.atan2(-(last[1] - first[1]), last[0] - first[0]);
  if (look.kind === "led") shape = led(look.lens, look.lengths);
  else if (look.kind === "resistor") shape = resistor(look.bands, Math.hypot(last[0] - first[0], last[1] - first[1]), look.lengths, dip);
  else {
    shape = button(look.lengths);
    turn = 0;
  }
  const [cx, cz] = middle(part.pins);
  shape.position.set(cx, 0, cz);
  shape.rotation.y = turn;
  shape.name = part.id;
  return shape;
}
