import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { BoxGeometry, type Mesh, type QuadraticBezierCurve3, TubeGeometry } from "three";
import { board3dOf, BOARD_THICKNESS_MM, WIRE_RISE_MM } from "../src/board_3d";
import { sceneOf } from "../src/scene";
import { buildBoard, buildParts } from "../src/viewer_3d";

const scene = sceneOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light-xiao.scene.json"), "utf8")));
const board = board3dOf(scene)!;
const meshes = (): Mesh[] => buildBoard(board, null).children as Mesh[];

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
