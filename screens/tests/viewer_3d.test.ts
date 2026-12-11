import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { BoxGeometry, Color, Group, Mesh, MeshStandardMaterial, type QuadraticBezierCurve3, SphereGeometry, TubeGeometry } from "three";
import { board3dOf, BOARD_THICKNESS_MM, step3dAt, WIRE_RISE_MM } from "../src/board_3d";
import { sceneOf } from "../src/scene";
import { VEIL } from "../src/step_veil";
import { buildBoard, buildParts, DIM_3D, labelOf, light, outlined, trimPlate } from "../src/viewer_3d";

const scene = sceneOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light-xiao.scene.json"), "utf8")));
const board = board3dOf(scene)!;
const meshes = (): Mesh[] => buildBoard(board, null).children as Mesh[];
const colourOf = (mesh: Mesh): string => ((mesh.material as MeshStandardMaterial).color).getHexString();

describe("buildBoard", () => {
  test("one slab and one tube for each wire", () => {
    const all = meshes();
    expect(all.length).toBe(1 + 5);
    expect(all.filter((mesh) => mesh.geometry instanceof TubeGeometry).length).toBe(5);
  });

  test("the slab is the board's size and its thickness, its top at y 0", () => {
    const slab = meshes().find((mesh) => mesh.geometry instanceof BoxGeometry)!;
    const { width, height, depth } = (slab.geometry as BoxGeometry).parameters;
    expect([width, height, depth]).toEqual([board.size[0], BOARD_THICKNESS_MM, board.size[1]]);
    expect(slab.position.y + height / 2).toBeCloseTo(0, 9);
  });

  test("each tube runs from its wire's one hole to its other on the slab's top, and arches up between", () => {
    const tubes = meshes().filter((mesh) => mesh.geometry instanceof TubeGeometry);
    board.wires.forEach((wire, i) => {
      const curve = (tubes[i].geometry as TubeGeometry).parameters.path as QuadraticBezierCurve3;
      expect(curve.getPoint(0).toArray()).toEqual([wire.from[0], 0, wire.from[1]]);
      expect(curve.getPoint(1).toArray()).toEqual([wire.to[0], 0, wire.to[1]]);
      expect(curve.getPoint(0.5).y).toBeCloseTo(WIRE_RISE_MM, 9);
    });
  });

  test("the 3D sources fetch nothing and hold no loader (the PO's two conditions for three)", () => {
    for (const name of ["board_3d.ts", "viewer_3d.ts"]) {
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

  test("the part shapes fetch nothing and hold no loader", () => {
    const source = readFileSync(join(import.meta.dir, "..", "src", "part_shapes_3d.ts"), "utf8");
    expect(source).not.toContain("fetch(");
    expect(source).not.toContain("Loader");
  });
});

describe("light (P1948)", () => {
  const made = () => {
    const world = buildBoard(board, null);
    world.add(buildParts(board));
    return world;
  };
  const tubes = (world: Group) => world.children.filter((c): c is Mesh => c instanceof Mesh && c.geometry instanceof TubeGeometry);
  const shapes = (world: Group) => world.children.find((c) => c instanceof Group)!.children;

  test("each tube carries its wire's step and each shape its part", () => {
    const world = made();
    expect(tubes(world).map((t) => t.userData.step)).toEqual(board.wires.map((w) => w.step));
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
  const el = (part?: string) => {
    const made = { removed: false, remove: () => void (made.removed = true), getAttribute: (n: string) => (n === "data-part" ? part ?? null : null) };
    return made;
  };
  const fake = () => {
    const wire = el(), ring = el(), marks = el(), shaped = el("LedRed5mm"), flat = el("board");
    const attributes: Record<string, string> = { style: "height:auto" };
    const root = {
      querySelectorAll: (selector: string) => ({ "g[data-step], [data-ring], .drag-marks": [wire, ring, marks], "[data-part]": [shaped, flat] })[selector] ?? [],
      setAttribute: (n: string, v: string) => void (attributes[n] = v),
      removeAttribute: (n: string) => void delete attributes[n],
    };
    return { root, wire, ring, marks, shaped, flat, attributes };
  };

  test("it removes the wires, a pick's ring, a drag's marks and the shaped parts, keeps the others, and sets the size", () => {
    const f = fake();
    trimPlate(f.root as unknown as Element, 360, 280, ["LedRed5mm"]);
    expect([f.wire, f.ring, f.marks, f.shaped, f.flat].map((x) => x.removed)).toEqual([true, true, true, true, false]);
    expect(f.attributes).toEqual({ width: "360", height: "280" });
  });
});
