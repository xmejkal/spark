import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { firstStep, isShown, joinsAt, lastStep, openingStep, partsAt, stepFrom, wordsAt, navAt, walkWords } from "../src/player";
import { sceneOf } from "../src/scene";
import { type Mounted, show } from "../src/viewer";

const scene = sceneOf(
  JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light-xiao.scene.json"), "utf8")),
);

describe("the walk of button-light-xiao's scene", () => {
  test("it opens on step 1, the board", () => {
    expect(firstStep(scene)).toBe(1);
    expect(partsAt(scene, 1)).toEqual(["board"]);
    expect(joinsAt(scene, 1)).toEqual([]);
    expect(wordsAt(scene, 1)).toBe("Put the board in the breadboard, each pin in its own row. Holes: e3 to e9, i3 to i9.");
  });
  test("step 4 shows R1 whole and no wire: a resistor's legs go in together (P1503)", () => {
    expect(partsAt(scene, 4)).toEqual(["board", "TactileButton", "LedRed5mm", "R1"]);
    expect(joinsAt(scene, 4)).toEqual([]);
  });
  test("step 7 shows the wires of steps 5 to 7", () => {
    expect(joinsAt(scene, 7)).toEqual([5, 6, 7]);
  });
  test("the last step, 9, shows everything", () => {
    expect(partsAt(scene, 9)).toEqual(["board", "TactileButton", "LedRed5mm", "R1"]);
    expect(joinsAt(scene, 9)).toEqual([5, 6, 7, 8, 9]);
    expect(wordsAt(scene, 4)?.startsWith("Put R1 ")).toBe(true);
  });
  test("Back and Next stay inside steps 1 to 9", () => {
    expect(stepFrom(scene, 1, -1)).toBe(1);
    expect(stepFrom(scene, 1, 1)).toBe(2);
    expect(stepFrom(scene, 8, 1)).toBe(9);
    expect(stepFrom(scene, 9, 1)).toBe(9);
  });
  test("a step the scene does not hold has no words", () => {
    expect(wordsAt(scene, 10)).toBeNull();
  });
});

describe("what each element of R1 shows (P1464)", () => {
  test("both its pin dots show from step 4, where both legs go in (P1503)", () => {
    expect(isShown(scene, 4, "R1", "1")).toBe(true);
    expect(isShown(scene, 3, "R1", "1")).toBe(false);
    expect(isShown(scene, 3, "R1", "2")).toBe(false);
    expect(isShown(scene, 4, "R1", "2")).toBe(true);
  });
  test("its body, caption and pad labels show from step 4, with the legs", () => {
    expect(isShown(scene, 3, "R1")).toBe(false);
    expect(isShown(scene, 4, "R1")).toBe(true);
  });
  test("a pin the scene does not hold is not shown", () => {
    expect(isShown(scene, 9, "R1", "3")).toBe(false);
    expect(isShown(scene, 9, "nobody", "1")).toBe(false);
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

// P1464: the real show() over the fixture's SVG elements; plain objects stand in for the DOM elements, because
// show only reads their dataset and sets their style.
describe("what show() shows of R1 at each step", () => {
  type Fake = { dataset: { part?: string; pin?: string; step?: string }; style: { display: string } };
  const tags = (scene.svg ?? "").match(/<[a-z]+ [^>]*data-(?:part|step)="[^"]*"[^>]*>/g) ?? [];
  const fakes: Fake[] = tags.map((tag) => {
    const get = (key: string) => tag.match(new RegExp(` data-${key}="([^"]*)"`))?.[1];
    return { dataset: { part: get("part"), pin: get("pin"), step: tag.startsWith("<g") ? get("step") : undefined }, style: { display: "" } };
  });
  const mounted = { parts: new Map<string, Fake[]>(), joins: new Map<number, Fake[]>() };
  for (const f of fakes) {
    if (f.dataset.part) mounted.parts.set(f.dataset.part, [...(mounted.parts.get(f.dataset.part) ?? []), f]);
    if (f.dataset.step) mounted.joins.set(Number(f.dataset.step), [...(mounted.joins.get(Number(f.dataset.step)) ?? []), f]);
  }
  const r1 = mounted.parts.get("R1")!;
  const at = (n: number) => {
    show(mounted as unknown as Mounted, scene, n);
    return r1.map((f) => (f.style.display === "" ? "shown" : "hidden"));
  };
  test("the fixture has R1's body, caption, pad labels and two pin dots", () => {
    expect(r1.filter((f) => f.dataset.pin !== undefined).map((f) => f.dataset.pin).sort()).toEqual(["1", "2"]);
    expect(r1.length).toBeGreaterThan(2);
  });
  test("step 3 hides all of R1", () => {
    expect(new Set(at(3))).toEqual(new Set(["hidden"]));
  });
  test("steps 4 and 9 show everything of R1: both legs go in at 4", () => {
    for (const n of [4, 9]) expect(new Set(at(n))).toEqual(new Set(["shown"]));
  });
});

describe("where a walk opens (P1504, P1579)", () => {
  test("on the last step, the finished board, plain or with a move's preview (P1768)", () => {
    expect(openingStep(scene, false)).toBe(9);
    expect(openingStep(scene, true)).toBe(9);
  });
  test("a redraw stays on the step the person is at, when the new scene still has it", () => {
    expect(openingStep(scene, false, 5)).toBe(5);
  });
  test("a redraw opens on the last step when the new scene has no such step, and a preview ignores the step to stay on", () => {
    expect(openingStep(scene, false, 42)).toBe(9);
    expect(openingStep(scene, true, 5)).toBe(9);
  });
});

describe("P1768: the walk's buttons", () => {
  test("Wire it step by step shows past step 1 and is never left disabled by a refusal", () => {
    expect(navAt(9, 1, 9)).toEqual({ back: { disabled: false }, next: { disabled: true }, steps: { hidden: false, disabled: false } });
    expect(navAt(1, 1, 9)).toEqual({ back: { disabled: true }, next: { disabled: false }, steps: { hidden: true, disabled: false } });
    expect(navAt(1, 1, 1).steps.hidden).toBe(true); // a one-step scene has no walk to offer
  });
});

describe("what the words say on a board that was opened (P1854)", () => {
  const done = { ...scene, finished_words: "The board is complete." };
  test("opened, on the last step, it says the board is complete", () => {
    expect(walkWords(done, 9, true)).toBe("The board is complete.");
  });
  test("walked to the last step, or on another step, it says the step's own words", () => {
    expect(walkWords(done, 9, false)).toBe(wordsAt(done, 9));
    expect(walkWords(done, 8, true)).toBe(wordsAt(done, 8));
  });
  test("a scene with no sentence says the last step's words", () => {
    expect(walkWords({ ...done, finished_words: null }, 9, true)).toBe(wordsAt(done, 9));
  });
  // open() needs a DOM that bun has not, so what counts as walked is read from its source, as Escape's order is
  test("a move's preview is never a finished board, and Back, Next, the arrows and Wire it step by step all walk", () => {
    const source = readFileSync(join(import.meta.dir, "..", "src", "screen.ts"), "utf8");
    expect(source).toContain("walkWords(scene, n, preview === null && !walked)");
    expect(source.match(/walked = true/g)?.length).toBe(2); // go() and the steps button
    expect(source).toContain("if (to === n) return;"); // an arrow at the end of a board that was opened walks nothing
    expect(source).toContain("let walked = walkedBefore;"); // a redraw keeps what the person did
  });
});
