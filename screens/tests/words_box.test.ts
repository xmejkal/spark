import { expect, test } from "bun:test";
import { WordsBox, tallest } from "../src/words_box";

test("the largest measured height wins", () => {
  expect(tallest([24, 96, 48])).toBe(96);
  expect(tallest([])).toBe(0);
});

test("a width change measures every text again, the same width does not", () => {
  const calls: Array<[string, number]> = [];
  const box = new WordsBox(["a", "bbbb"], (t, w) => {
    calls.push([t, w]);
    return Math.ceil((t.length * 10) / w) * 24;
  });
  expect(box.heightAt(20)).toBe(48);
  expect(calls.length).toBe(2);
  expect(box.heightAt(20)).toBeNull();
  expect(calls.length).toBe(2);
  expect(box.heightAt(100)).toBe(24);
  expect(calls.length).toBe(4);
});
