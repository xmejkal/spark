import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { Box3, BoxGeometry, Color, Group, Mesh, MeshStandardMaterial, type Object3D, PlaneGeometry, Raycaster, SphereGeometry, Vector3 } from "three";
import { board3dOf, flatPartAt, type Lengths, PX_PER_MM, step3dAt } from "../src/board_3d";
import { button, led, resistor } from "../src/part_shapes_3d";
import { tableOf } from "../src/board_relief_3d";
import { sceneOf } from "../src/scene";
import { VEIL } from "../src/step_veil";
import { buildBoard, buildParts, DIM_3D, frameOf, hitPart, labelOf, layerOf, light, outlined, shiftOf, trimPlate } from "../src/viewer_3d";

const scene = sceneOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light-xiao.scene.json"), "utf8")));
const board = board3dOf(scene)!;
// The half board as it was before P1892: no record, so no thickness and no outline, and it lies flat.
const flat = board3dOf({ ...scene, surface: { ...scene.surface, thickness_mm: null, outline: null } })!;
// A record with a thickness and an outline and no relief (a project's own): the board is a plain slab.
const plain = board3dOf({ ...scene, surface: { ...scene.surface, relief: null } })!;
const meshes = (of = flat): Mesh[] => buildBoard(of, null).children as Mesh[];
const colourOf = (mesh: Mesh): string => ((mesh.material as MeshStandardMaterial).color).getHexString();

describe("buildBoard", () => {
  test("one flat plane, face up at y 0, the board's size, with no thickness and no tube (P1891)", () => {
    const all = meshes();
    expect(all.length).toBe(1);
    const plane = all[0];
    expect(plane.geometry).toBeInstanceOf(PlaneGeometry);
    const { width, height } = (plane.geometry as PlaneGeometry).parameters;
    expect([width, height]).toEqual([348.699 / PX_PER_MM, 267.515 / PX_PER_MM]); // P2039: was 324.867 high, with pill 7 below the board. P2029: was 356.75 x 257.915 (P1892: on the flat copy, 360 x 280 before)
    expect(plane.position.y).toBe(0);
    expect(plane.geometry.getAttribute("normal").getY(0)).toBeCloseTo(1, 9);
    expect(plane.geometry.getAttribute("normal").getZ(0)).toBeCloseTo(0, 9);
  });

  test("a board with a thickness and an outline stands on a slab of them, its top at y 0, the table 8.3 mm under it (P1892)", () => {
    const [table, slab] = meshes(plain);
    expect(slab.geometry).toBeInstanceOf(BoxGeometry);
    const { width, height, depth } = (slab.geometry as BoxGeometry).parameters;
    expect(width).toBeCloseTo(82.1, 1);
    expect(height).toBeCloseTo(8.3, 1);
    expect(depth).toBeCloseTo(53.0, 1);
    expect(slab.position.y + height / 2).toBeCloseTo(0, 9);
    expect(table.position.y).toBeCloseTo(-8.3, 9);
    expect(slab.castShadow).toBe(true);
  });

  test("a thickness with no outline builds no slab and does not throw: the board lies flat (P1892)", () => {
    const all = meshes({ ...board, outline: null });
    expect(all.length).toBe(1);
    expect(all[0].geometry).toBeInstanceOf(PlaneGeometry);
    expect(all[0].position.y).toBe(0);
  });

  test("an outline with no thickness builds no slab: the board lies flat (P1892)", () => {
    const all = meshes({ ...board, thickness: null });
    expect(all.length).toBe(1);
    expect(all[0].geometry).toBeInstanceOf(PlaneGeometry);
    expect(all[0].position.y).toBe(0);
  });

  test("the slab's top shows the plate cropped to the outline, and its top is the plate's material (P1892)", () => {
    const [table, slab] = meshes(plain);
    const materials = slab.material as MeshStandardMaterial[];
    expect(materials[2]).toBe(table.material as MeshStandardMaterial);
    expect(materials.filter((material) => material === table.material).length).toBe(1);
    const uv = slab.geometry.getAttribute("uv");
    const normal = slab.geometry.getAttribute("normal");
    const up = [...Array(uv.count).keys()].filter((i) => normal.getY(i) > 0.5);
    const us = up.map((i) => uv.getX(i)), vs = up.map((i) => uv.getY(i));
    expect(Math.min(...us)).toBeCloseTo(0.0551, 3); // P2029: 0.0764, 0.9462, 0.1489 and 0.9256 before the view box changed (the wires lie inside the body, one runs past the foot)
    expect(Math.max(...us)).toBeCloseTo(0.9449, 3);
    expect(Math.min(...vs)).toBeCloseTo(0.1794, 3); // P2039: 0.3243 and 0.9409 before the view box lost pill 7's 57.4 px below the board
    expect(Math.max(...vs)).toBeCloseTo(0.9282, 3);
  });

  test("the 3D sources fetch nothing and hold no loader (the PO's two conditions for three)", () => {
    for (const name of ["board_3d.ts", "viewer_3d.ts", "stage3d.ts"]) {
      const source = readFileSync(join(import.meta.dir, "..", "src", name), "utf8");
      expect(source).not.toContain("fetch(");
      expect(source).not.toContain("Loader");
    }
  });
});

describe("buildParts (P1889 step 6)", () => {
  test("the LED, the button and the resistor stand at the middle of their pins; the XIAO has no shape", () => {
    const shapes = buildParts(board).children;
    expect(shapes.map((shape) => shape.name).sort()).toEqual(["LedRed5mm", "R1", "TactileButton"]);
    for (const shape of shapes) {
      const pins = board.parts.find((part) => part.id === shape.name)!.pins;
      expect(shape.position.x).toBeCloseTo(pins.reduce((sum, p) => sum + p[0], 0) / pins.length, 9);
      expect(shape.position.z).toBeCloseTo(pins.reduce((sum, p) => sum + p[1], 0) / pins.length, 9);
      expect(shape.position.y).toBe(0);
    }
  });

  test("P2037 PR 2b-2: a part with a kept model has no shape here: the model joins late, so the part lies flat until then", () => {
    const model = board3dOf(sceneOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light-model.scene.json"), "utf8"))))!;
    expect(model.parts.find((part) => part.id === "board")!.look!.kind).toBe("stored");
    expect(buildParts(model).children.map((shape) => shape.name).sort()).toEqual(["LedRed5mm", "R1", "TactileButton"]);
  });

  test("the part shapes fetch nothing and hold no loader", () => {
    const source = readFileSync(join(import.meta.dir, "..", "src", "part_shapes_3d.ts"), "utf8");
    expect(source).not.toContain("fetch(");
    expect(source).not.toContain("Loader");
  });
});

describe("the shapes from their families' sizes (P1893)", () => {
  const lengthsOf = (id: string): Lengths => board.parts.find((part) => part.id === id)!.look!.lengths;
  const boxOf = (shape: Object3D) => new Box3().setFromObject(shape);
  const near = (got: number[], want: number[]) => got.forEach((value, i) => expect(value).toBeCloseTo(want[i], 2));
  const span = 15.24; // the PO's resistor: six holes, as the planner places it

  test("the LED stands on the face, 8.6 high, 5.9 across, with its flat at 2.5 on its cathode's side", () => {
    const shape = led("#e0161a", lengthsOf("LedRed5mm"));
    const { min, max } = boxOf(shape);
    near([min.x, min.y, min.z, max.x, max.y, max.z], [-2.95, 0, -2.95, 2.5, 8.6, 2.95]);
    const flange = boxOf(shape.children[0]);
    near([flange.min.y, flange.max.y], [0, 1.0]);
  });

  test("the resistor's body is 6.3 long and 2.4 across, resting on the face, and its bands sit at the family's centres", () => {
    const shape = resistor(["#ff6600", "#ff6600", "#993300", "#ffcc99"], span, lengthsOf("R1"));
    const body = boxOf(shape.children[0]);
    near([body.max.x - body.min.x, body.max.y - body.min.y, body.max.z - body.min.z, (body.min.y + body.max.y) / 2], [6.3, 2.4, 2.4, 1.2]);
    near(shape.children.slice(1, 5).map((band) => band.position.x), [-2.5, -1.4, -0.5, 2.175]);
    // the body and both leads reach the face; the bands stand BAND_PROUD over the body, so they dip a hair (0.012) under it
    near([body.min.y, ...shape.children.slice(5).map((lead) => boxOf(lead).min.y)], [0, 0, 0]);
  });

  test("the button's body is 6 square and 3.4 high, its plunger's top at 4.3, and it stands square to the grid", () => {
    const shape = button(lengthsOf("TactileButton"));
    const { min, max } = boxOf(shape);
    near([min.y, max.y, max.x - min.x, max.z - min.z], [0, 4.3, 6.0, 6.0]);
    expect(boxOf(shape.children[0]).max.y).toBeCloseTo(3.4, 2);
    expect(buildParts(board).children.find((part) => part.name === "TactileButton")!.rotation.y).toBe(0);
  });

  test("every length comes from the look's lengths: with each doubled, each shape's box doubles", () => {
    const doubled = (sizes: Lengths): Lengths =>
      Object.fromEntries(Object.entries(sizes).map(([name, value]) => [name, Array.isArray(value) ? value.map((v) => 2 * v) : 2 * value]));
    const made: [string, (sizes: Lengths, wide: number) => Object3D][] = [
      ["LedRed5mm", (sizes) => led("#e0161a", sizes)],
      ["R1", (sizes, wide) => resistor(["#ff6600", "#ff6600", "#993300", "#ffcc99"], wide, sizes)],
      ["TactileButton", (sizes) => button(sizes)],
    ];
    for (const [id, make] of made) {
      const once = boxOf(make(lengthsOf(id), span)), twice = boxOf(make(doubled(lengthsOf(id)), 2 * span));
      near([twice.min.x, twice.min.y, twice.min.z, twice.max.x, twice.max.y, twice.max.z], [once.min.x, once.min.y, once.min.z, once.max.x, once.max.y, once.max.z].map((v) => 2 * v));
    }
  });
});

describe("light (P1948)", () => {
  const COLOURS = ["#ff0000", "#00ff00", "#0000ff", "#ffff00", "#00ffff"];
  const made = () => {
    const world = buildBoard(board, null);
    // no jumper has a mesh yet (P1891): five plain meshes stand for the jumpers of steps 5 to 9, so `light` keeps its tests
    COLOURS.forEach((colour, i) => {
      const wire = new Mesh(new SphereGeometry(1), new MeshStandardMaterial({ color: colour }));
      wire.userData.step = 5 + i;
      world.add(wire);
    });
    world.add(buildParts(board));
    return world;
  };
  const tubes = (world: Group) => world.children.filter((c): c is Mesh => c instanceof Mesh && c.userData.step !== undefined);
  const shapes = (world: Group) => world.children.find((c) => c instanceof Group)!.children;

  test("each wire mesh carries its step and each shape its part", () => {
    const world = made();
    expect(tubes(world).map((t) => t.userData.step)).toEqual([5, 6, 7, 8, 9]);
    expect(shapes(world).map((s) => s.userData.part).sort()).toEqual(["LedRed5mm", "R1", "TactileButton"]);
  });

  test("at step 3 the parts placed by then show and no jumper; the LED keeps its colour and the others are mixed toward the veil", () => {
    const world = made();
    const led = shapes(world).find((s) => s.userData.part === "LedRed5mm")!;
    const button = shapes(world).find((s) => s.userData.part === "TactileButton")!;
    const colour = () => ((button.children[0] as Mesh).material as MeshStandardMaterial).color.getHexString();
    const before = colour();
    light(world, step3dAt(scene, 3, false, 9));
    expect(tubes(world).map((t) => t.visible)).toEqual([false, false, false, false, false]);
    expect(shapes(world).map((s) => [s.userData.part, s.visible]).sort()).toEqual([["LedRed5mm", true], ["R1", false], ["TactileButton", true]]);
    const lens = (led.children[0] as Mesh).material as MeshStandardMaterial;
    expect(lens.color.getHexString()).toBe(lens.userData.base.getHexString());
    expect(colour()).not.toBe(before);
  });

  test("at step 6 jumper 6 keeps its colour, jumpers 5 and 6 show and the later ones hide; a later step puts the colours back", () => {
    const world = made();
    const base = tubes(world).map(colourOf);
    expect(base).toEqual(["ff0000", "00ff00", "0000ff", "ffff00", "00ffff"]);
    light(world, step3dAt(scene, 6, false, 9));
    expect(tubes(world).map((t) => t.visible)).toEqual([true, true, false, false, false]);
    expect(colourOf(tubes(world)[1])).toBe(base[1]);
    const mixed = new Color("#" + base[0]).lerp(new Color(VEIL), DIM_3D).getHexString();
    expect(colourOf(tubes(world)[0])).toBe(mixed);
    light(world, step3dAt(scene, 9, true, 9)); // a preview's last step lights nothing: all colours back
    expect(tubes(world).map(colourOf)).toEqual(base);
  });

  test("P1949: in Whole board nothing is mixed toward the veil, and the next dim step mixes again and puts the base back after", () => {
    const world = made();
    const base = tubes(world).map(colourOf);
    light(world, step3dAt(scene, 6, false, 9), false);
    expect(tubes(world).map(colourOf)).toEqual(base);
    light(world, step3dAt(scene, 6, false, 9));
    expect(colourOf(tubes(world)[0])).not.toBe(base[0]);
    light(world, step3dAt(scene, 6, false, 9), false);
    expect(tubes(world).map(colourOf)).toEqual(base);
  });

  test("P1949: outlined() names the visible jumpers and parts that the step's spotlight lights, in both views, and nothing without a spotlight", () => {
    const world = made();
    light(world, step3dAt(scene, 6, false, 9));
    expect(outlined(world, step3dAt(scene, 6, false, 9)).map((o) => o.userData.step)).toEqual([6]);
    light(world, step3dAt(scene, 3, false, 9));
    expect(outlined(world, step3dAt(scene, 3, false, 9)).map((o) => o.userData.part)).toEqual(["LedRed5mm"]);
    expect(outlined(world, step3dAt(scene, 1, false, 9))).toEqual([]);
    expect(outlined(world, step3dAt(scene, 9, true, 9))).toEqual([]);
  });

  test("one material on two meshes keeps its first base colour", () => {
    const material = new MeshStandardMaterial({ color: "#ff0000" });
    const group = new Group();
    group.userData.part = "P";
    group.add(new Mesh(new SphereGeometry(1), material), new Mesh(new SphereGeometry(1), material));
    light(group, { parts: ["P"], wires: [], spotlight: { parts: [], wires: [] } });
    light(group, { parts: ["P"], wires: [], spotlight: { parts: [], wires: [] } });
    light(group, { parts: ["P"], wires: [], spotlight: null });
    expect(material.color.getHexString()).toBe("ff0000");
  });

  test("the glow of a lit-or-not material dims with its colour and comes back", () => {
    const glass = new MeshStandardMaterial({ color: "#ff0000", emissive: "#ff0000", emissiveIntensity: 0.12 });
    const group = new Group();
    group.userData.part = "P";
    group.add(new Mesh(new SphereGeometry(1), glass));
    light(group, { parts: ["P"], wires: [], spotlight: { parts: [], wires: [] } });
    expect(glass.emissive.getHexString()).not.toBe("ff0000");
    light(group, { parts: ["P"], wires: [], spotlight: null });
    expect(glass.emissive.getHexString()).toBe("ff0000");
  });

  test("the canvas label ends with the step line", () => {
    expect(labelOf("The breadboard in 3D.", "Step 3 of 9")).toBe("The breadboard in 3D. Step 3 of 9.");
  });

  test("viewer_3d.ts never listens to key events, so the arrows stay the walk's", () => {
    expect(readFileSync(join(import.meta.dir, "..", "src", "viewer_3d.ts"), "utf8")).not.toContain("listenToKeyEvents");
  });
});

describe("the board's relief (P2037 PR 7a-2)", () => {
  const relief = board.relief!;
  // what is straight under a point of the board: the depth of the nearest face that looks up, and the mesh
  const built = buildBoard(board, null);
  built.updateMatrixWorld(true);
  const under = (x: number, z: number) => {
    const [, face, body] = built.children as Mesh[];
    const hit = new Raycaster(new Vector3(x, 100, z), new Vector3(0, -1, 0)).intersectObjects([face, body])[0];
    return { y: Math.round(hit.point.y * 1e6) / 1e6 + 0, face: hit.object === face };
  };
  const [hx, hz] = relief.holes.at[0];
  const between = hx + 1.27; // half a pitch on: the plastic between two holes

  test("the face is at y 0 between the holes, and each hole is open down to its floor", () => {
    expect(under(between, hz)).toEqual({ y: 0, face: true });
    for (const [x, z] of relief.holes.at) expect(under(x, z).y).toBeCloseTo(-relief.holes.depth, 5);
  });
  test("a hole is as wide as its mouth at the face, and its funnel ends at the inside's width", () => {
    const { mouth, inside, funnel } = relief.holes;
    expect(under(hx + mouth / 2 + 0.01, hz).y).toBe(0);
    expect(under(hx + mouth / 2 - 0.01, hz).y).toBeLessThan(0);
    expect(under(hx + inside / 2 + 0.001, hz).y).toBeCloseTo(-funnel, 1);
    expect(under(hx + (mouth + inside) / 4, hz).y).toBeCloseTo(-funnel / 2, 5); // a flat slope
  });
  test("the channel runs the whole length between rows e and f: its floor at its depth, its edge at 45 degrees", () => {
    const { z, width, mouth, depth } = relief.channel;
    const [left, , wide] = board.outline!;
    for (const x of [left + 0.1, left + wide / 2, left + wide - 0.1]) expect(under(x, z).y).toBeCloseTo(-depth, 5);
    for (const side of [-1, 1]) {
      expect(under(between, z + side * (mouth / 2 + 0.01)).y).toBe(0);
      expect(under(between, z + side * (width / 2 + 0.2)).y).toBeCloseTo(0.2 - (mouth - width) / 2, 5);
      expect(under(between, z + side * (width / 2 - 0.01)).y).toBeCloseTo(-depth, 5);
    }
    const rows = relief.holes.at.map((at) => at[1]).sort((a, b) => a - b);
    expect(rows.filter((row) => Math.abs(row - z) < mouth / 2 + relief.holes.mouth / 2)).toEqual([]);
  });
  test("every face of the body looks out: from each side and from above no back is seen", () => {
    const body = built.children[2] as Mesh;
    const [left, top, wide, deep] = board.outline!;
    const half = -board.thickness! / 2;
    const seen = (from: Vector3, way: Vector3) => new Raycaster(from, way).intersectObject(body)[0]?.distance;
    expect(seen(new Vector3(left - 10, half, top + 5), new Vector3(1, 0, 0))).toBeCloseTo(10, 4);
    expect(seen(new Vector3(left + wide + 10, half, top + 5), new Vector3(-1, 0, 0))).toBeCloseTo(10, 4);
    expect(seen(new Vector3(left + 5, half, top - 10), new Vector3(0, 0, 1))).toBeCloseTo(10, 4);
    expect(seen(new Vector3(left + 5, half, top + deep + 10), new Vector3(0, 0, -1))).toBeCloseTo(10, 4);
    expect(seen(new Vector3(left - 10, -1, relief.channel.z), new Vector3(1, 0, 0))).toBeUndefined(); // the channel is open at both ends
    expect(seen(new Vector3(left - 10, half, relief.channel.z), new Vector3(1, 0, 0))).toBeCloseTo(10, 4); // the plastic under its floor
  });
  test("the corners are square at 0 and round at a radius", () => {
    const [left, top] = board.outline!;
    const corner = (radius: number) => {
      const box = buildBoard({ ...board, relief: { ...relief, corner: radius } }, null);
      box.updateMatrixWorld(true);
      return new Raycaster(new Vector3(left + 0.2, 100, top + 0.2), new Vector3(0, -1, 0)).intersectObject(box.children[1]).length;
    };
    expect([corner(0), corner(2)]).toEqual([1, 0]);
  });
  test("the face shows the plate where the plate has it, with the plate's own material", () => {
    const face = built.children[1] as Mesh;
    expect(face.material).toBe(built.userData.top);
    const at = face.geometry.getAttribute("position"), uv = face.geometry.getAttribute("uv");
    for (let i = 0; i < at.count; i += 97) {
      expect(uv.getX(i)).toBeCloseTo(at.getX(i) / board.size[0], 5);
      expect(uv.getY(i)).toBeCloseTo(1 - at.getZ(i) / board.size[1], 5);
    }
  });
  test("the table is plain, round the body and at its foot, with no picture and no material of the plate's", () => {
    const table = built.children[0] as Mesh;
    expect(table.material).not.toBe(built.userData.top);
    const { min, max } = new Box3().setFromObject(table);
    for (const y of [min.y, max.y]) expect(y).toBeCloseTo(-board.thickness!, 5);
    const [left, top, wide, deep] = relief.table;
    [[min.x, left], [min.z, top], [max.x, left + wide], [max.z, top + deep]].forEach(([is, wanted]) => expect(is).toBeCloseTo(wanted, 4));
    expect(wide).toBeCloseTo(board.size[0], 5);
    expect(deep).toBeLessThan(board.size[1]); // the note's room is gone
    expect(tableOf(plain)).toBeNull();
  });
  test("a clear plane for the wires lies just over the face, the size of the plate, and is not drawn before its picture", () => {
    const over = buildBoard(board, null).children[3] as Mesh;
    const { width, height } = (over.geometry as PlaneGeometry).parameters;
    expect([width, height]).toEqual(board.size);
    expect(over.position.y).toBeGreaterThan(0);
    expect(over.position.y).toBeLessThan(0.1);
    expect((over.material as MeshStandardMaterial).visible).toBe(false);
  });
  test("a resistor's leg ends in the hole, at the funnel's foot, and at the face on a plain slab", () => {
    const low = (of: typeof board) => new Box3().setFromObject(buildParts(of).children.find((child) => child.userData.part === "R1")!).min.y;
    expect(low(board)).toBeCloseTo(-relief.holes.funnel, 1);
    expect(low(plain)).toBeGreaterThan(-0.05); // the round lead's end is a hair off level
  });
});

test("shiftOf: the look moves with the board that an edit moved, and a new size frames anew (P2037 PR 7a-2)", () => {
  const frame = (w: number, d: number, x: number, z: number) => ({ size: [w, d] as [number, number], corner: [x, z] as [number, number] });
  expect(shiftOf(frame(90, 60, 36, 5), frame(90, 60, 5, 7))).toEqual([-31, 2]);
  expect(shiftOf(frame(90, 60, 5, 5), frame(90, 60, 5, 5))).toEqual([0, 0]);
  expect(shiftOf(frame(90, 60, 5, 5), frame(91, 60, 5, 5))).toBeNull();
  expect(shiftOf(frame(90, 60, 5, 5), frame(90, 61, 5, 5))).toBeNull();
  expect(shiftOf(null, frame(90, 60, 5, 5))).toBeNull();
  // the frame is the body's, so an edit that changes only what hangs past it keeps the look
  const [left, top, wide, deep] = board.outline!;
  const wider = { ...board, size: [board.size[0] + 9, board.size[1]] as [number, number], outline: [left + 9, top, wide, deep] as [number, number, number, number] };
  expect(shiftOf(frameOf(board), frameOf(wider))![0]).toBeCloseTo(9, 6);
  expect(frameOf(flat)).toEqual({ size: flat.size, corner: [0, 0] });
});

describe("layerOf (P2037 PR 7a-2)", () => {
  const el = (tagName: string, attributes: Record<string, string> = {}) => {
    const made = { tagName, name: attributes.class ?? tagName, gone: false, remove: () => void (made.gone = true), getAttribute: (n: string) => attributes[n] ?? null };
    return made;
  };
  const picture = (...veil: ReturnType<typeof el>[]) => [
    el("defs"), el("rect", { width: "348.699" }), el("rect", { width: "310.299", rx: "4.3" }), { ...el("rect", { width: "310.299" }), name: "band" }, el("path"), el("line"), el("text"),
    el("text", { class: "note" }), el("g", { class: "part", "data-part": "board" }), el("text", { class: "caption", "data-part": "R1" }), el("circle", { "data-part": "R1" }), ...veil,
  ];
  const kept = (children: ReturnType<typeof el>[], layer: "board" | "under" | "raised") => {
    for (const child of children) child.remove = () => void (child.gone = true);
    layerOf({ children } as unknown as Element, layer, 310.299);
    return children.filter((child) => !child.gone).map((child) => child.name);
  };
  const veil = () => [el("g", { class: "step-veil" }), el("g", { class: "wire" }), el("g", { class: "step-rings" })];

  test("the board's layer is what is printed, with the veil and without the channel's painted band", () => {
    expect(kept(picture(), "board")).toEqual(["defs", "rect", "rect", "path", "line", "text", "note"]);
    expect(kept(picture(...veil()), "board")).toEqual(["defs", "rect", "rect", "path", "line", "text", "note", "step-veil"]);
  });
  test("the parts and the wires are the other two: under the veil, and what the step raised over it", () => {
    expect(kept(picture(), "under")).toEqual(["defs", "part", "caption", "circle"]);
    expect(kept(picture(...veil()), "under")).toEqual(["defs", "part", "caption", "circle"]);
    expect(kept(picture(...veil()), "raised")).toEqual(["defs", "wire", "step-rings"]);
    expect(kept(picture(), "raised")).toEqual(["defs"]);
  });
  test("the sheet paints exactly one such band, and it lies on the channel", () => {
    const [left, , width] = scene.surface.outline!;
    const bands = [...scene.svg!.matchAll(/<rect ([^>]*)\/>/g)].map((m) => m[1]).filter((attrs) => attrs.includes(` width="${width}"`) && !attrs.includes(" rx="));
    expect(bands.length).toBe(1);
    const number = (name: string) => Number(bands[0].match(new RegExp(`\\b${name}="([^"]+)"`))![1]);
    expect(number("x")).toBe(left);
    expect(number("y") + number("height") / 2).toBeCloseTo(scene.surface.relief!.channel.y, 3);
  });
});

describe("trimPlate (P1948)", () => {
  // a plain-object element: it answers each selector with the elements the test lists, and keeps what remove() leaves
  const el = (part?: string, cls?: string) => {
    const made = { removed: false, remove: () => void (made.removed = true), getAttribute: (n: string) => (n === "data-part" ? part ?? null : n === "class" ? cls ?? null : null) };
    return made;
  };
  const fake = () => {
    const wire = el(), ring = el(), marks = el(), shaped = el("LedRed5mm"), flat = el("board"), caption = el("LedRed5mm", "caption");
    const attributes: Record<string, string> = { style: "height:auto" };
    const root = {
      querySelectorAll: (selector: string) => ({ "[data-ring], .drag-marks": [ring, marks], "g[data-step], [data-ring], .drag-marks": [wire, ring, marks], "[data-part]": [shaped, flat, caption] })[selector] ?? [],
      setAttribute: (n: string, v: string) => void (attributes[n] = v),
      removeAttribute: (n: string) => void delete attributes[n],
    };
    return { root, wire, ring, marks, shaped, flat, caption, attributes };
  };

  test("it keeps the wires and the others, removes a pick's ring, a drag's marks and the shaped parts' pictures and pin dots but not their captions (P2095), and sets the size", () => {
    const f = fake();
    trimPlate(f.root as unknown as Element, 360, 280, ["LedRed5mm"]);
    expect([f.wire, f.ring, f.marks, f.shaped, f.flat, f.caption].map((x) => x.removed)).toEqual([false, true, true, true, false, false]);
    expect(f.attributes).toEqual({ width: "360", height: "280" });
  });
});

test("P1891: the board is one plane, so the camera stays above it (no turn shows its undrawn back)", () => {
  expect(readFileSync(join(import.meta.dir, "..", "src", "stage3d.ts"), "utf8")).toContain("this.controls.maxPolarAngle = Math.PI / 2;");
});

test("P2037: the stage caps the pixel ratio, and at 1 while a drag turns; spark lets a drag turn and pan", () => {
  const source = (file: string) => readFileSync(join(import.meta.dir, "..", "src", file), "utf8");
  expect(source("stage3d.ts")).toContain("devicePixelRatio ?? 1, this.turning ? 1 : MOST_RATIO)");
  expect(source("stage3d.ts")).toContain("const MOST_RATIO = 2;");
  expect(source("viewer_3d.ts")).toContain('this.canvas.style.touchAction = "none";');
  expect(source("viewer_3d.ts")).toContain("this.stage.controls.enablePan = true;");
});

describe("hitPart (P1953)", () => {
  // A real Raycaster straight down at a point (mm from the plate's corner), on the board and its parts: no WebGL is needed.
  const world = (of = board): Group => {
    const group = buildBoard(of, null);
    group.add(buildParts(of));
    group.updateMatrixWorld(true);
    return group;
  };
  const down = (group: Group, at: [number, number], of = board): string | null =>
    hitPart(new Raycaster(new Vector3(at[0], 100, at[1]), new Vector3(0, -1, 0)).intersectObject(group, true), of);
  const pin = (id: string) => board.parts.find((part) => part.id === id)!.pins;
  const ledMiddle = (): [number, number] => [(pin("LedRed5mm")[0][0] + pin("LedRed5mm")[1][0]) / 2, pin("LedRed5mm")[0][1]];

  test("over the LED's shape it is the LED, not a flat part (that gives null here) or the plate under it", () => {
    expect(flatPartAt(board, ledMiddle())).toBeNull();
    expect(down(world(), ledMiddle())).toBe("LedRed5mm");
  });
  test("a shape that the step has not placed (hidden) falls through to what the plate gives there", () => {
    const group = world();
    group.traverse((object) => void (object.userData.part === "LedRed5mm" && (object.visible = false)));
    expect(down(group, ledMiddle())).toBe(flatPartAt(board, ledMiddle()));
    expect(down(group, ledMiddle())).toBeNull();
  });
  test("over the XIAO it is the board, on the slab (8.3 mm) and on the flat plate (no thickness)", () => {
    expect(down(world(), [24, 35])).toBe("board");
    expect(down(world(flat), [24, 35], flat)).toBe("board");
  });
  test("on the table beside the slab (the margin) and off the board it is null", () => {
    expect(down(world(), [1, 1])).toBeNull();
    expect(down(world(), [-20, 35])).toBeNull();
  });
});
