import { expect, test } from "bun:test";
import { shown, stepLine } from "../src/player";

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
