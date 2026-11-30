import { expect, test } from "bun:test";
import { findingWords } from "../src/envelope";

test("a could-not-run envelope gives its sentence and its fix", () => {
  const envelope = { status: "could-not-run", problems: [], unchecked: [{ sentence: "nothing is built", fix: "build again" }] };
  expect(findingWords(envelope)).toBe("nothing is built build again");
});

test("a problem comes before an unchecked", () => {
  const envelope = { problems: [{ sentence: "a problem" }], unchecked: [{ sentence: "an unchecked", fix: "x" }] };
  expect(findingWords(envelope)).toBe("a problem");
});

test("no finding, or no envelope, gives null", () => {
  expect(findingWords({ problems: [], unchecked: [] })).toBeNull();
  expect(findingWords(null)).toBeNull();
  expect(findingWords("text")).toBeNull();
});
