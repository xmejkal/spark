import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { board3dOf, PX_PER_MM } from "../src/board_3d";
import { type Scene, SceneError, sceneOf } from "../src/scene";

const fixture = (name: string): Scene =>
  sceneOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", name + ".scene.json"), "utf8")));
const xiao = fixture("button-light-xiao");
const mm = (px: number) => px / PX_PER_MM;

describe("board3dOf", () => {
  test("the board's size is the scene's view_box, in mm", () => {
    const board = board3dOf(xiao)!;
    expect(board.size[0]).toBeCloseTo(mm(360), 6);
    expect(board.size[1]).toBeCloseTo(mm(280), 6);
    expect(board.origin).toEqual([-17.2, -26.1]);
  });

  test("each jumper is a wire from hole to hole, in mm from the board's corner", () => {
    const board = board3dOf(xiao)!;
    expect(board.wires.length).toBe(5);
    const at = (name: string) => xiao.holes!.find((hole) => hole.name === name)!.at;
    const five = board.wires.find((wire) => wire.step === 5)!;
    const [from, to] = [at("4b.j"), at("24b.f")];
    expect(five.from[0]).toBeCloseTo(mm(from[0] + 17.2), 6);
    expect(five.from[1]).toBeCloseTo(mm(from[1] + 26.1), 6);
    expect(five.to[0]).toBeCloseTo(mm(to[0] + 17.2), 6);
    expect(five.to[1]).toBeCloseTo(mm(to[1] + 26.1), 6);
  });

  test("shortcut: a wire's colour is its end dot's fill on the sheet", () => {
    expect(board3dOf(xiao)!.wires.find((wire) => wire.step === 5)!.colour).toBe("#0b7a43");
  });

  test("a perfboard and a scene with no view_box give null: 3D draws a breadboard only", () => {
    expect(board3dOf(fixture("button-light.perfboard"))).toBeNull();
    expect(board3dOf({ ...xiao, view_box: null })).toBeNull();
    expect(board3dOf({ ...xiao, svg: null })).toBeNull();
  });

  test("a join's hole that the scene does not hold throws, never a quiet drop", () => {
    const broken = { ...xiao, joins: xiao.joins!.map((join, i) => (i === 0 ? { ...join, holes: ["99x.z", join.holes[1]] } : join)) };
    expect(() => board3dOf(broken)).toThrow(SceneError);
  });
});
