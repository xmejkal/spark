import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { bandsOf, board3dOf, lookOf, PX_PER_MM, step3dAt } from "../src/board_3d";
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

describe("the parts' looks (P1889 step 6)", () => {
  test("the LED, the button and the resistor have a shape from their family; the XIAO stays flat", () => {
    const looks = Object.fromEntries(board3dOf(xiao)!.parts.map((part) => [part.id, part.look]));
    expect(looks.LedRed5mm).toEqual({ kind: "led", lens: "#e0161a" });
    expect(looks.TactileButton).toEqual({ kind: "button" });
    expect(looks.R1).toEqual({ kind: "resistor", bands: bandsOf("330")! });
    expect(looks.board).toBeNull();
  });

  test("each part is named as the sheet names it: its caption, the record's name or its id, entities read", () => {
    const names = Object.fromEntries(board3dOf(xiao)!.parts.map((part) => [part.id, part.name]));
    expect(names).toEqual({ board: "Seeed Studio XIAO ESP32-C6", TactileButton: "6x6 mm tactile push button", LedRed5mm: "Kingbright L-7113ID 5 mm red LED", R1: "R1" });
    const svg = xiao.svg!.replace(">6x6 mm tactile push button<", ">A &amp; B button<").replace(/<text [^>]*data-part="R1"[^>]*>R1<\/text>/, "");
    const renamed = Object.fromEntries(board3dOf({ ...xiao, svg })!.parts.map((part) => [part.id, part.name]));
    expect([renamed.TactileButton, renamed.R1]).toEqual(["A & B button", "R1"]);
  });

  test("only the value resistor's family is assumed", () => {
    expect(board3dOf(xiao)!.parts.filter((part) => part.assumed).map((part) => part.id)).toEqual(["R1"]);
  });

  test("a value's bands are the colour code, its tolerance band gold", () => {
    const [black, brown, red, orange, yellow, violet, gold] = ["#000000", "#993300", "#ff0000", "#ff6600", "#ffff00", "#cc99ff", "#ffcc99"];
    expect(bandsOf("330")).toEqual([orange, orange, brown, gold]);
    expect(bandsOf("4.7k")).toEqual([yellow, violet, red, gold]);
    expect(bandsOf("10k")).toEqual([brown, black, orange, gold]);
    expect(bandsOf("4.7")).toEqual([yellow, violet, gold, gold]);
    for (const no of ["", "abc", "0", "330 ohm", 330, null]) expect(bandsOf(no)).toBeNull();
  });

  test("a family that 3D has no shape for, or a colour it does not know, stays flat", () => {
    expect(lookOf({ id: "xiao-esp32c6", parameters: {} })).toBeNull();
    expect(lookOf({ id: "led-round-5mm", parameters: { lens_color: "ultraviolet" } })).toBeNull();
    expect(lookOf(undefined)).toBeNull();
  });
});

describe("step3dAt (P1948)", () => {
  const at = (n: number, preview = false) => step3dAt(xiao, n, preview, 9);

  test("step 1 shows the board only, with nothing lit", () => {
    expect(at(1)).toEqual({ parts: ["board"], wires: [], spotlight: null });
  });

  test("step 3 shows the parts placed by then and lights the LED, no wire", () => {
    expect(at(3)).toEqual({ parts: ["board", "TactileButton", "LedRed5mm"], wires: [], spotlight: { parts: ["LedRed5mm"], wires: [] } });
  });

  test("step 6 shows jumpers 5 and 6, lights jumper 6 and no part", () => {
    expect(at(6)).toEqual({ parts: ["board", "TactileButton", "LedRed5mm", "R1"], wires: [5, 6], spotlight: { parts: [], wires: [6] } });
  });

  test("the last step shows everything, and a preview's last step lights nothing", () => {
    expect(at(9).wires).toEqual([5, 6, 7, 8, 9]);
    expect(at(9).spotlight).toEqual({ parts: [], wires: [9] });
    expect(at(9, true).spotlight).toBeNull();
  });
});
