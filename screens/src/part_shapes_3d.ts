// spark's own shapes of three basic parts for the 3D view (P1889 step 6), from P1873's trial (docs/discovery/2026-12-11-p1873-3d-parts/
// trial/parts-own.js): the 5 mm LED, the axial resistor and the 6 x 6 tactile button. One unit is one mm, y 0 the board's face, the legs
// go down into the board. A shape's sizes are the trial's (its notes.md); its colours come from the part's family (board_3d.ts lookOf).
import {
  CurvePath, CylinderGeometry, ExtrudeGeometry, Group, LatheGeometry, LineCurve3, type Material, Mesh, MeshPhysicalMaterial,
  MeshStandardMaterial, QuadraticBezierCurve3, Shape, TubeGeometry, Vector2, Vector3,
} from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import type { Look3d, Part3d } from "./board_3d";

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
const box = (g: Group, w: number, h: number, d: number, m: Material, x: number, y: number, z: number, r = 0.15) =>
  add(g, new RoundedBoxGeometry(w, h, d, 3, Math.min(r, w / 2.01, h / 2.01, d / 2.01)), m, x, y, z);
const lathe = (g: Group, profile: number[][], m: Material, x = 0, y = 0, z = 0) =>
  add(g, new LatheGeometry(profile.map(([a, b]) => new Vector2(a, b)), 48), m, x, y, z);
const puck = (g: Group, r: number, h: number, m: Material, x: number, y: number, z: number, b = 0.15) =>
  lathe(g, [[0, 0], [r - b, 0], [r, b], [r, h - b], [r - b, h], [0, h]], m, x, y, z);
// A leg or a bond wire: straight runs with a small round bend at each corner.
function wire(g: Group, points: Vector3[], radius: number, m: Material): void {
  const path = new CurvePath<Vector3>();
  let from = points[0];
  for (let i = 1; i < points.length - 1; i++) {
    const a = points[i].clone().add(from.clone().sub(points[i]).setLength(0.7));
    const b = points[i].clone().add(points[i + 1].clone().sub(points[i]).setLength(0.7));
    path.add(new LineCurve3(from, a));
    path.add(new QuadraticBezierCurve3(a, points[i], b));
    from = b;
  }
  path.add(new LineCurve3(from, points[points.length - 1]));
  add(g, new TubeGeometry(path, 48, radius, 8), m);
}

const LEG = () => metal(0xd4d4ce, { roughness: 0.32 });

// The LED, its anode on local -x and its cathode on +x, 2.54 apart.
export function led(lens: string): Group {
  const g = new Group();
  const p = 1.27;
  const glass = new MeshPhysicalMaterial({ color: lens, roughness: 0.08, transparent: true, opacity: 0.72, clearcoat: 1, emissive: lens, emissiveIntensity: 0.12, depthWrite: false });
  const rim = new Shape();
  const cut = Math.acos(2.55 / 2.95);
  rim.absarc(0, 0, 2.95, cut, Math.PI * 2 - cut, false);
  add(g, new ExtrudeGeometry(rim, { depth: 0.8, bevelEnabled: true, bevelSize: 0.08, bevelThickness: 0.1, curveSegments: 48 }).rotateX(-Math.PI / 2), glass, 0, 2.1, 0);
  const profile = [[2.5, 2.9]];
  for (let a = 0; a <= 90; a += 6) profile.push([2.5 * Math.cos((a * Math.PI) / 180), 10.6 - 2.5 + 2.5 * Math.sin((a * Math.PI) / 180)]);
  for (const [x, low] of [[-p, 5], [p, 3.8]]) wire(g, [V(x * 0.55, 3.6, 0), V(x * 0.55, 2.3, 0), V(x, 0.8, 0), V(x, -low, 0)], 0.25, LEG());
  lathe(g, profile, glass).renderOrder = 1;
  return g;
}

// The resistor, its legs on local -x and +x, `span` apart, with its four bands.
export function resistor(bands: string[], span: number): Group {
  const g = new Group();
  const y = 1.3;
  const body = [[0.28, -3.2], [0.8, -3.15], [1.12, -2.9], [1.22, -2.4], [1.15, -1.9], [1.0, -1.55], [1.0, 1.55], [1.15, 1.9], [1.22, 2.4], [1.12, 2.9], [0.8, 3.15], [0.28, 3.2]];
  add(g, new LatheGeometry(body.map(([a, b]) => new Vector2(a, b)), 48).rotateZ(-Math.PI / 2), gloss(0xd5b684), 0, y, 0);
  bands.forEach((colour, i) => {
    const x = [-2.3, -1.1, -0.15, 2.3][i];
    const r = Math.abs(x) > 1.7 ? 1.232 : 1.012;
    add(g, new CylinderGeometry(r, r, 0.5, 48, 1, true).rotateZ(-Math.PI / 2), gloss(colour), x, y, 0);
  });
  for (const s of [-1, 1]) wire(g, [V(s * 3.15, y, 0), V((s * span) / 2, y, 0), V((s * span) / 2, -3, 0)], 0.275, LEG());
  return g;
}

// The Omron B3F-1000 button, its legs bent to the holes at +-px on local x and +-pz on z.
export function button(px: number, pz: number): Group {
  const g = new Group();
  const y = 0.35;
  const black = plain(0x1b1c1f, { roughness: 0.42 });
  box(g, 6, 3.1, 6, black, 0, y + 1.55, 0, 0.3);
  box(g, 6.05, 0.35, 6.05, metal(0xc2c5c9, { roughness: 0.4 }), 0, y + 3.25, 0, 0.15);
  puck(g, 2.05, 0.28, plain(0x35363a), 0, y + 3.42, 0, 0.08);
  puck(g, 1.75, 0.8, plain(0x222327, { roughness: 0.32 }), 0, y + 3.55, 0, 0.28);
  for (const a of [-1, 1]) for (const b of [-1, 1]) wire(g, [V(a * 2.25, 1.55, b * 2.9), V(a * px, 0.35, b * pz), V(a * px, -3.2, b * pz)], 0.27, LEG());
  return g;
}

const middle = (pins: [number, number][]): [number, number] => [
  pins.reduce((sum, p) => sum + p[0], 0) / pins.length,
  pins.reduce((sum, p) => sum + p[1], 0) / pins.length,
];
const span = (pins: [number, number][], i: 0 | 1) => Math.max(...pins.map((p) => p[i])) - Math.min(...pins.map((p) => p[i]));

// A part's shape at its pins, or null for a part with no look (it stays flat in the plate). Its local x runs from its first pin to its last.
export function shapeOf(part: Part3d): Group | null {
  const look: Look3d | null = part.look;
  if (!look) return null;
  const [first, last] = [part.pins[0], part.pins[part.pins.length - 1]];
  let shape: Group;
  let turn = Math.atan2(-(last[1] - first[1]), last[0] - first[0]);
  if (look.kind === "led") shape = led(look.lens);
  else if (look.kind === "resistor") shape = resistor(look.bands, Math.hypot(last[0] - first[0], last[1] - first[1]));
  else {
    const [x, z] = [span(part.pins, 0), span(part.pins, 1)];
    shape = button(Math.min(x, z) / 2, Math.max(x, z) / 2);
    turn = x > z ? Math.PI / 2 : 0; // the long way of its legs (6.5) goes across the longer span of its holes
  }
  const [cx, cz] = middle(part.pins);
  shape.position.set(cx, 0, cz);
  shape.rotation.y = turn;
  shape.name = part.id;
  return shape;
}
