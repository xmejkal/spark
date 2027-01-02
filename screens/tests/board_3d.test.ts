// story: story-turn-the-board-in-3d
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { BAND_COLOURS, board3dOf, type Board3d, flatPartAt, lookOf, PX_PER_MM, step3dAt } from "../src/board_3d";
import { type Scene, SceneError, sceneOf } from "../src/scene";

const fixture = (name: string): Scene =>
  sceneOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", name + ".scene.json"), "utf8")));
const xiao = fixture("button-light-xiao");
// The half board as it was before P1892: no record, so no thickness and no outline, and the board lies flat.
const flat: Scene = { ...xiao, surface: { ...xiao.surface, thickness_mm: null, outline: null } };
const mm = (px: number) => px / PX_PER_MM;

describe("board3dOf", () => {
  test("the board's size is the scene's view_box, in mm", () => {
    const board = board3dOf(xiao)!;
    // P2029: was 356.75 x 257.915 at [-17.2, -15.557] (P1892; 360 x 280 at [-17.2, -26.1] before the record's body), before the wires went inside the body
    expect(board.size[0]).toBeCloseTo(mm(348.699), 6);
    expect(board.size[1]).toBeCloseTo(mm(267.515), 6); // P2039: was 324.867, with pill 7 below the board
    expect(board.origin).toEqual([-9.15, -15.557]);
  });

  test("a part's pins are in mm from the board's corner", () => {
    const pin = xiao.parts!.find((part) => part.id === "LedRed5mm")!.pins[0];
    const [x, y] = xiao.holes!.find((hole) => hole.name === pin.hole)!.at;
    const [mmX, mmY] = board3dOf(xiao)!.parts.find((part) => part.id === "LedRed5mm")!.pins[0];
    expect(mmX).toBeCloseTo(mm(x + 9.15), 6);
    expect(mmY).toBeCloseTo(mm(y + 15.557), 6); // P1892: was y + 26.1
  });

  test("the board's thickness is the scene's: null with no record, a number when the scene says one (P1891)", () => {
    expect(board3dOf(flat)!.thickness).toBeNull();
    expect(board3dOf(xiao)!.thickness).toBe(8.3); // P1892: the fixture itself says 8.3
    expect(board3dOf({ ...xiao, surface: { ...xiao.surface, thickness_mm: 2.5 } })!.thickness).toBe(2.5);
  });

  test("the outline is the body in mm from the plate's corner, null with none (P1892)", () => {
    const [ox, oy, ow, oh] = board3dOf(xiao)!.outline!;
    expect(ox).toBeCloseTo(5.08, 2);
    expect(oy).toBeCloseTo(5.08, 2);
    expect(ow).toBeCloseTo(82.1, 2);
    expect(oh).toBeCloseTo(53.0, 2);
    expect(board3dOf(flat)!.outline).toBeNull();
  });

  test("a perfboard and a scene with no view_box give null: 3D draws a breadboard only", () => {
    expect(board3dOf(fixture("button-light.perfboard"))).toBeNull();
    expect(board3dOf({ ...xiao, view_box: null })).toBeNull();
    expect(board3dOf({ ...xiao, svg: null })).toBeNull();
  });

  test("a part's pin hole that the scene does not hold throws, never a quiet drop", () => {
    const broken = { ...xiao, parts: xiao.parts!.map((part, i) => (i === 0 ? { ...part, pins: [{ ...part.pins[0], hole: "99x.z" }, ...part.pins.slice(1)] } : part)) };
    expect(() => board3dOf(broken)).toThrow(SceneError);
  });
});

describe("the parts' looks (P1889 step 6)", () => {
  test("the LED, the button and the resistor have a shape from their family; the XIAO stays flat", () => {
    const looks = Object.fromEntries(board3dOf(xiao)!.parts.map((part) => [part.id, part.look]));
    // P1893: each look carries its lengths, its family's sizes and conventions merged: the mm its shape is built from
    expect(looks.LedRed5mm).toEqual({ kind: "led", lens: "#e0161a", lengths: {
      lens_diameter_mm: 5, flange_diameter_mm: 5.9, lead_spacing_mm: 2.54, lead_size_mm: 0.5, height_mm: 8.6, flange_thickness_mm: 1,
      flat_from_center_mm: 2.5 } });
    expect(looks.TactileButton).toEqual({ kind: "button", lengths: {
      body_mm: 6, plunger_diameter_mm: 3.5, hole_pattern_across_mm: 6.5, hole_pattern_along_mm: 4.5, terminal_width_mm: 0.7, terminal_span_mm: 7.7,
      height_mm: 4.3, body_height_mm: 3.4, corner_dimple_from_center_mm: 2.2, corner_dimple_radius_mm: 0.45, face_inset_mm: 0.25,
      highlight_radius_mm: 0.45 } });
    expect(looks.R1).toEqual({ kind: "resistor", bands: ["#ff6600", "#ff6600", "#993300", "#ffcc99"], lengths: {
      body_length_mm: 6.3, body_diameter_mm: 2.4, lead_diameter_mm: 0.55, lead_spacing_mm: 15.24, band_centers_mm: [-2.5, -1.4, -0.5, 2.175],
      band_width_mm: 0.5, band_outline_mm: 0.05 } });
    expect(looks.board).toBeNull();
  });

  test("P2037 PR 2b-2: a part whose body is stored has the model's look, from the part and not its family: the sha256 and the seat", () => {
    const model = fixture("button-light-model");
    const part = model.parts!.find((one) => one.id === "board")!;
    const { sha256, part_id } = part.body!.model!;
    expect(part_id).not.toBe(part.id); // the scene's part id ("board") is no record
    expect(part.family).toBeUndefined(); // no family: the family maker's look would be null
    expect(lookOf(part)).toEqual({ kind: "stored", partId: part_id, sha256, seat: { turn_deg: 270, lift_mm: 0 } });
    expect(board3dOf(model)!.parts.find((one) => one.id === "board")!.look).toEqual(lookOf(part));
    expect(lookOf({ ...part, body: { made_by: "stored", declines: [] } })).toBeNull(); // a stored body without its model or seat lies flat, never a throw
  });

  test("P2037: a part whose body the core gave no maker lies flat, even with a full family; the core's sizes rules are test_part_bodies'", () => {
    const flat = { made_by: null, declines: [{ maker: "family", reason: "its family gives no verified height_mm", missing: ["height_mm"] }] };
    for (const id of ["LedRed5mm", "R1", "TactileButton"]) {
      const part = xiao.parts!.find((one) => one.id === id)!;
      expect(lookOf({ ...part, body: flat })).toBeNull();
      expect(lookOf({ ...part, body: undefined })).toBeNull(); // a part with no body key (a perfboard's) lies flat too
      expect(lookOf(part)).not.toBeNull();
    }
    expect(lookOf({ ...xiao.parts![0], body: { made_by: "family", declines: [] }, family: undefined })).toBeNull(); // never a throw
  });

  test("P1893 (review A2): a size wins over a convention of the same name; a convention never hides a cited size", () => {
    const led = xiao.parts!.find((part) => part.id === "LedRed5mm")!.family!;
    const part = xiao.parts!.find((one) => one.id === "LedRed5mm")!;
    expect(lookOf({ ...part, family: { ...led, conventions: { ...led.conventions, height_mm: 99 } } })!.lengths.height_mm).toBe(8.6);
  });

  test("P1893 (A7): the LED lists its anode first, so its last pin is the cathode, where the flat is drawn", () => {
    expect(xiao.parts!.find((part) => part.id === "LedRed5mm")!.pins.map((pin) => pin.pin)).toEqual(["A", "K"]);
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

  test("P2037: the resistor's look has the hexes of the core's band names", () => {
    const part = xiao.parts!.find((one) => one.id === "R1")!;
    const look = lookOf({ ...part, family: { ...part.family!, bands: ["yellow", "violet", "red", "gold"] } })!;
    expect(look.kind === "resistor" && look.bands).toEqual(["#ffff00", "#cc99ff", "#ff0000", "#ffcc99"]);
    expect(BAND_COLOURS.gold).toBe("#ffcc99");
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

describe("flatPartAt (P1953)", () => {
  const board = board3dOf(xiao)!;
  const led = board.parts.find((part) => part.id === "LedRed5mm")!.pins[0];
  test("a point between the XIAO's pin rows is the board; 1.0 mm outside its pins still is", () => {
    expect(flatPartAt(board, [24, 35])).toBe("board");
    expect(flatPartAt(board, [15.5, 35])).toBe("board"); // the pins' box starts at x 16.51
  });
  test("a point at the LED's pins is null, because the LED has a shape; the white margin is null too", () => {
    expect(flatPartAt(board, led)).toBeNull();
    expect(flatPartAt(board, [1, 1])).toBeNull();
  });
  test("a small box inside a large one wins", () => {
    const part = (id: string, pins: [number, number][]) => ({ id, name: id, pins, look: null, assumed: false, made: false });
    const made: Board3d = { ...board, parts: [part("big", [[0, 0], [20, 20]]), part("small", [[9, 9], [11, 11]])] };
    expect(flatPartAt(made, [10, 10])).toBe("small");
    expect(flatPartAt(made, [2, 2])).toBe("big");
  });
});
