// The breadboard's real body in 3D (P2037 PR 7a-2): its face with a square well at every hole, the channel between its two halves and its corners, from the
// scene's `surface.relief`. Every length comes from there; what is this file's own is a look: the channel's edge and a hole's funnel are flat slopes, the channel's at
// 45 degrees as the drawing's end view shows it, and the shades (a well is darker the deeper it goes). No DOM, no WebGL: bun checks it.
import { BufferGeometry, Float32BufferAttribute, Mesh, MeshStandardMaterial, PlaneGeometry, Shape, ShapeGeometry, Path, Vector2, Vector3 } from "three";
import type { Board3d, Relief3d } from "./board_3d";

type Point = [number, number, number];
const ARC_STEPS = 8; // the straight runs that draw one round corner
const SHADE = { face: 1, edge: 0.9, wall: 0.72, floor: 0.6, funnel: 0.5, well: 0.12 }; // how much of the plastic's colour is left at each place
const ROUND_MM = 5; // how much plain table shows round the body: a look
const TABLE = 0xf3f2ee; // the table's colour: a look
const OVER_MM = 0.02; // the wires' plane lies this much over the face, so the two never flicker

// Flat four-cornered faces in one mesh, each with its own shade at its first two and its last two corners.
class Quads {
  private readonly at: number[] = [];
  private readonly shades: number[] = [];
  // `toward`: a direction that the face looks to, which sets its winding
  add([a, b, c, d]: [Point, Point, Point, Point], toward: Point, from: number, to = from): void {
    const [p, q, r] = [a, b, d].map((point) => new Vector3(...point));
    const faces = q.sub(p).cross(r.sub(p)).dot(new Vector3(...toward)) > 0;
    const corners: [Point, number][] = [[a, from], [b, from], [c, to], [d, to]];
    for (const i of faces ? [0, 1, 2, 0, 2, 3] : [0, 2, 1, 0, 3, 2]) {
      this.at.push(...corners[i][0]);
      this.shades.push(...Array(3).fill(corners[i][1]));
    }
  }
  geometry(): BufferGeometry {
    const geometry = new BufferGeometry();
    geometry.setAttribute("position", new Float32BufferAttribute(this.at, 3));
    geometry.setAttribute("color", new Float32BufferAttribute(this.shades, 3));
    geometry.computeVertexNormals(); // no corner is shared, so each face keeps its own flat normal
    return geometry;
  }
}

// shortcut: a radius that reaches a corner hole (7 mm on the half board, whose corners are square) breaks the face; bound it in the record's rule when a record has round corners.
// One half's edge from the channel round its two corners and back to the channel, [x, z]; `side` is -1 for the far half (row a's) and 1 for the near one.
function edgeOf([left, top, width, height]: [number, number, number, number], relief: Relief3d, side: number): [number, number][] {
  const right = left + width, end = side < 0 ? top : top + height, mouth = relief.channel.z + (side * relief.channel.mouth) / 2, r = relief.corner;
  const steps = r > 0 ? ARC_STEPS : 0;
  const arc = [...Array(steps + 1).keys()].map((i) => (steps ? (i / steps) * (Math.PI / 2) : 0));
  const across = (a: number) => r * (1 - Math.cos(a)), along = (a: number) => end - side * r * (1 - Math.sin(a));
  return [[left, mouth], ...arc.map((a): [number, number] => [left + across(a), along(a)]), ...arc.reverse().map((a): [number, number] => [right - across(a), along(a)]), [right, mouth]];
}

// The face at y 0: the two halves, each with its holes cut out, and the plate's picture on it.
function faceOf(edges: [number, number][][], { holes, channel }: Relief3d, [w, d]: [number, number]): BufferGeometry {
  const half = holes.mouth / 2;
  const square = ([x, z]: [number, number]) => new Path([[-half, -half], [half, -half], [half, half], [-half, half]].map(([dx, dz]) => new Vector2(x + dx, -(z + dz))));
  const shapes = edges.map((edge, i) => {
    const shape = new Shape(edge.map(([x, z]) => new Vector2(x, -z)));
    shape.holes.push(...holes.at.filter(([, z]) => (z < channel.z ? 0 : 1) === i).map(square));
    return shape;
  });
  const geometry = new ShapeGeometry(shapes).rotateX(-Math.PI / 2);
  const at = geometry.getAttribute("position"), uv = geometry.getAttribute("uv");
  for (let i = 0; i < at.count; i++) uv.setXY(i, at.getX(i) / w, 1 - at.getZ(i) / d);
  return geometry;
}

// The outer walls, the channel and the wells.
function bodyOf(edges: [number, number][][], thickness: number, [left, , width]: [number, number, number, number], { channel, holes }: Relief3d): BufferGeometry {
  const quads = new Quads();
  const right = left + width, middle: [number, number] = [left + width / 2, channel.z];
  for (const edge of edges) for (let i = 1; i < edge.length; i++) {
    const [[x0, z0], [x1, z1]] = [edge[i - 1], edge[i]];
    quads.add([[x0, 0, z0], [x1, 0, z1], [x1, -thickness, z1], [x0, -thickness, z0]], [(x0 + x1) / 2 - middle[0], 0, (z0 + z1) / 2 - middle[1]], SHADE.face);
  }
  const slope = Math.min((channel.mouth - channel.width) / 2, channel.depth);
  const ends: [number, number][] = [[left, -1], [right, 1]]; // where each end is, and which way it looks
  for (const side of [-1, 1]) {
    const outer = channel.z + (side * channel.mouth) / 2, inner = channel.z + (side * channel.width) / 2;
    quads.add([[left, 0, outer], [right, 0, outer], [right, -slope, inner], [left, -slope, inner]], [0, 1, -side], SHADE.face, SHADE.edge);
    quads.add([[left, -slope, inner], [right, -slope, inner], [right, -channel.depth, inner], [left, -channel.depth, inner]], [0, 0, -side], SHADE.edge, SHADE.wall);
    for (const [x, way] of ends) quads.add([[x, 0, outer], [x, -slope, inner], [x, -channel.depth, inner], [x, -channel.depth, outer]], [way, 0, 0], SHADE.face);
  }
  const [far, near] = [channel.z - channel.mouth / 2, channel.z + channel.mouth / 2], floor = -channel.depth;
  quads.add([[left, floor, channel.z - channel.width / 2], [right, floor, channel.z - channel.width / 2], [right, floor, channel.z + channel.width / 2], [left, floor, channel.z + channel.width / 2]], [0, 1, 0], SHADE.floor);
  for (const [x, way] of ends) quads.add([[x, floor, far], [x, floor, near], [x, -thickness, near], [x, -thickness, far]], [way, 0, 0], SHADE.face);

  const corners = (x: number, y: number, z: number, half: number): Point[] => [[x - half, y, z - half], [x + half, y, z - half], [x + half, y, z + half], [x - half, y, z + half]];
  const inward: Point[] = [[0, 0, 1], [-1, 0, 0], [0, 0, -1], [1, 0, 0]]; // the way each side of a well looks, in the order of its corners
  for (const [x, z] of holes.at) {
    const mouth = corners(x, 0, z, holes.mouth / 2), neck = corners(x, -holes.funnel, z, holes.inside / 2), foot = corners(x, -holes.depth, z, holes.inside / 2);
    inward.forEach((way, i) => {
      const next = (i + 1) % 4;
      quads.add([mouth[i], mouth[next], neck[next], neck[i]], [way[0], 1, way[2]], SHADE.edge, SHADE.funnel);
      quads.add([neck[i], neck[next], foot[next], foot[i]], way, SHADE.funnel / 2, SHADE.well);
    });
    quads.add(foot as [Point, Point, Point, Point], [0, 1, 0], SHADE.well);
  }
  return quads.geometry();
}

// The plain table round the body, [left, top, width, height]: what the camera frames too. Null for a board with no relief, which lies on the plate's picture.
export function tableOf({ relief, thickness, outline }: Board3d): [number, number, number, number] | null {
  if (!relief || thickness === null || outline === null) return null;
  const [left, top, width, height] = outline;
  return [left - ROUND_MM, top - ROUND_MM, width + 2 * ROUND_MM, height + 2 * ROUND_MM];
}

// The body's meshes on their plain table: the face with the plate's material `top`, the plastic under it, and over both a clear plane for what lies on the board (the
// wires and the flat parts), so a painted wire bridges the channel and the holes at the face's height. Null where the scene gives no relief, thickness or outline.
export interface Relief {
  meshes: Mesh[];
  over: MeshStandardMaterial; // the clear plane's, its picture set at each step
  dims: MeshStandardMaterial[]; // the plastic's and the table's, which dim with the step's veil
}
export function reliefOf(board: Board3d, top: MeshStandardMaterial, colour: number): Relief | null {
  const { relief, thickness, outline, size } = board;
  const table = tableOf(board);
  if (!table || !relief || thickness === null || outline === null) return null;
  const edges = [-1, 1].map((side) => edgeOf(outline, relief, side));
  const body = new MeshStandardMaterial({ color: colour, roughness: 0.7, vertexColors: true });
  const plain = new MeshStandardMaterial({ color: TABLE, roughness: 0.9 });
  for (const material of [body, plain]) material.userData.base = material.color.clone();
  const ground = new Mesh(new PlaneGeometry(table[2], table[3]).rotateX(-Math.PI / 2), plain);
  ground.position.set(table[0] + table[2] / 2, -thickness, table[1] + table[3] / 2);
  const over = new MeshStandardMaterial({ roughness: 0.6, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -1 });
  over.visible = false; // until its picture is drawn
  const [face, under] = [new Mesh(faceOf(edges, relief, size), top), new Mesh(bodyOf(edges, thickness, outline, relief), body)];
  const wires = new Mesh(new PlaneGeometry(...size).rotateX(-Math.PI / 2), over);
  wires.position.set(size[0] / 2, OVER_MM, size[1] / 2);
  wires.renderOrder = -1; // the first of what is clear: the LED's lens is drawn over it
  ground.receiveShadow = face.receiveShadow = under.receiveShadow = under.castShadow = wires.receiveShadow = true;
  return { meshes: [ground, face, under, wires], over, dims: [body, plain] };
}
