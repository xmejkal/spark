import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { firstStep, isShown, joinsAt, lastStep, partsAt, stepFrom, wordsAt } from "../src/player";
import { sceneOf } from "../src/scene";

const scene = sceneOf(
  JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light-xiao.scene.json"), "utf8")),
);

describe("the walk of button-light-xiao's scene", () => {
  test("it opens on step 1, the board", () => {
    expect(firstStep(scene)).toBe(1);
    expect(partsAt(scene, 1)).toEqual(["board"]);
    expect(joinsAt(scene, 1)).toEqual([]);
    expect(wordsAt(scene, 1)).toBe("Put the board in the breadboard, each pin in its own row.");
  });
  test("step 4 shows three parts and no wire: R1 waits for its second leg", () => {
    expect(partsAt(scene, 4)).toEqual(["board", "TactileButton", "LedRed5mm"]);
    expect(joinsAt(scene, 4)).toEqual([]);
  });
  test("step 7 shows the wires of steps 5 to 7", () => {
    expect(joinsAt(scene, 7)).toEqual([5, 6, 7]);
  });
  test("the last step, 10, shows everything", () => {
    expect(partsAt(scene, 10)).toEqual(["board", "TactileButton", "LedRed5mm", "R1"]);
    expect(joinsAt(scene, 10)).toEqual([5, 6, 7, 8, 9]);
    expect(wordsAt(scene, 10)?.startsWith("Put R1 ")).toBe(true);
  });
  test("Back and Next stay inside steps 1 to 10", () => {
    expect(stepFrom(scene, 1, -1)).toBe(1);
    expect(stepFrom(scene, 1, 1)).toBe(2);
    expect(stepFrom(scene, 9, 1)).toBe(10);
    expect(stepFrom(scene, 10, 1)).toBe(10);
  });
  test("a step the scene does not hold has no words", () => {
    expect(wordsAt(scene, 11)).toBeNull();
  });
});

describe("what each element of R1 shows (P1464)", () => {
  test("its pin 1 dot shows from step 4, its pin 2 dot from step 10", () => {
    expect(isShown(scene, 4, "R1", "1")).toBe(true);
    expect(isShown(scene, 3, "R1", "1")).toBe(false);
    expect(isShown(scene, 9, "R1", "2")).toBe(false);
    expect(isShown(scene, 10, "R1", "2")).toBe(true);
  });
  test("its body, caption and pad labels show from step 10, with the last leg", () => {
    expect(isShown(scene, 9, "R1")).toBe(false);
    expect(isShown(scene, 10, "R1")).toBe(true);
  });
  test("a pin the scene does not hold is not shown", () => {
    expect(isShown(scene, 10, "R1", "3")).toBe(false);
    expect(isShown(scene, 10, "nobody", "1")).toBe(false);
  });
});

describe("what the walk does not fill in", () => {
  test("a pin with no step keeps its part out, and a part with no pins shows by its own step", () => {
    const pinless = scene.parts!.map((p) => (p.id === "R1" ? { ...p, pins: p.pins.map((q) => ({ ...q, step: null })) } : p));
    expect(partsAt({ ...scene, parts: pinless }, 10)).toEqual(["board", "TactileButton", "LedRed5mm"]);
    const none = scene.parts!.map((p) => (p.id === "R1" ? { ...p, pins: [] } : p));
    expect(partsAt({ ...scene, parts: none }, 4)).toEqual(["board", "TactileButton", "LedRed5mm", "R1"]);
  });
  test("a part with no step shows at no step", () => {
    const parts = scene.parts!.map((p) => (p.id === "R1" ? { ...p, step: null } : p));
    expect(partsAt({ ...scene, parts }, 10)).toEqual(["board", "TactileButton", "LedRed5mm"]);
  });
  test("a stopped plan shows no part and no wire", () => {
    const stopped = { ...scene, parts: null, joins: null };
    expect(partsAt(stopped, 10)).toEqual([]);
    expect(joinsAt(stopped, 10)).toEqual([]);
  });
  test("the last step is the highest number, whatever the order of the steps", () => {
    expect(lastStep({ ...scene, steps: [...scene.steps].reverse() })).toBe(Math.max(...scene.steps.map((s) => s.number)));
    expect(lastStep({ ...scene, steps: [] })).toBeNull();
  });
  test("a scene with no steps has no first step", () => {
    expect(firstStep({ ...scene, steps: [] })).toBeNull();
  });
});
