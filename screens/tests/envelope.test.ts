import { expect, test } from "bun:test";
import { findingWords } from "../src/envelope";

test("a could-not-run envelope gives its sentence and its fix", () => {
  const envelope = { status: "could-not-run", problems: [], unchecked: [{ sentence: "nothing is built", fix: "build again" }] };
  expect(findingWords(envelope)).toBe("nothing is built build again");
});

test("every finding shows, in the envelope's own order: nothing ranks a problem over an unchecked", () => {
  const envelope = { unchecked: [{ sentence: "an unchecked", fix: "x" }], problems: [{ sentence: "a problem" }, { sentence: "another", fix: "y" }] };
  expect(findingWords(envelope)).toBe("an unchecked x\na problem\nanother y");
});

test("no finding, or no envelope, gives null", () => {
  expect(findingWords({ problems: [], unchecked: [] })).toBeNull();
  expect(findingWords(null)).toBeNull();
  expect(findingWords("text")).toBeNull();
});
