// story: story-wire-from-the-sheet
import { expect, test } from "bun:test";
import { shown, stepLine, veilAt } from "../src/player";
import type { Scene } from "../src/scene";

test("steps that do not start at 1", () => {
  expect(shown([5, 6, 7, 8, 9], 7)).toEqual([5, 6, 7]);
});
test("before the first step nothing shows", () => {
  expect(shown([5, 6], 4)).toEqual([]);
});
test("the last step shows all", () => {
  expect(shown([5, 6, 9], 9)).toEqual([5, 6, 9]);
});
test("empty", () => {
  expect(shown([], 3)).toEqual([]);
});

test("the step line reads Step N of M", () => {
  expect(stepLine(7, 10)).toBe("Step 7 of 10");
});

// P1549: which step draws a veil. Only the Chrome look check proves the drawing; this pins the decision.
const lit = { holes: ["a1"], parts: ["R1"] };
const veiled = { steps: [{ number: 1, words: "", spotlight: lit }, { number: 2, words: "", spotlight: lit }, { number: 3, words: "" }, { number: 4, words: "", spotlight: lit }] } as unknown as Scene;
test("the veil: a step's spotlight, never on the first step", () => {
  expect(veilAt(veiled, 1, false, 4)).toBeNull();
  expect(veilAt(veiled, 2, false, 4)).toEqual(lit);
});
test("the veil: a step that opens nothing has none", () => {
  expect(veilAt(veiled, 3, false, 4)).toBeNull();
  expect(veilAt(veiled, 9, false, 4)).toBeNull();
});
test("the veil: a preview's last step, where the marks show, has none, and its earlier steps keep theirs", () => {
  expect(veilAt(veiled, 4, true, 4)).toBeNull();
  expect(veilAt(veiled, 4, false, 4)).toEqual(lit);
  expect(veilAt(veiled, 2, true, 4)).toEqual(lit);
});
