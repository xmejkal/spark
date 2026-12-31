import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { Box3, BoxGeometry, Color, Group, Mesh, MeshStandardMaterial, type Object3D, PlaneGeometry, Raycaster, SphereGeometry, Vector3 } from "three";
import { board3dOf, flatPartAt, type Lengths, PX_PER_MM, step3dAt } from "../src/board_3d";
import { button, led, resistor } from "../src/part_shapes_3d";
import { sceneOf } from "../src/scene";
import { VEIL } from "../src/step_veil";
import { buildBoard, buildParts, DIM_3D, hitPart, labelOf, light, outlined, trimPlate } from "../src/viewer_3d";

const scene = sceneOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light-xiao.scene.json"), "utf8")));
const board = board3dOf(scene)!;
// The half board as it was before P1892: no record, so no thickness and no outline, and it lies flat.
const flat = board3dOf({ ...scene, surface: { ...scene.surface, thickness_mm: null, outline: null } })!;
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
    const [table, slab] = meshes(board);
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
    const [table, slab] = meshes(board);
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
