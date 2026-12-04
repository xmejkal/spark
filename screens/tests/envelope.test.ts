import { expect, test } from "bun:test";
import { findingWords, isCurrent, isRefusedMove } from "../src/envelope";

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

test("a refused move is an edit-layout answer that is not ok; a move that stands and any other answer are not", () => {
  expect(isRefusedMove({ op: "edit-layout", status: "problems" })).toBe(true);
  expect(isRefusedMove({ op: "edit-layout", status: "could-not-run" })).toBe(true);
  expect(isRefusedMove({ op: "edit-layout", status: "ok" })).toBe(false);
  expect(isRefusedMove({ op: "show-layout", status: "problems" })).toBe(false);
  expect(isRefusedMove(null)).toBe(false);
});

test("a current answer is show-layout, ok, with no data (P1579); a scene, a problem, another Operation and a non-answer are not", () => {
  expect(isCurrent({ op: "show-layout", status: "ok", data: null })).toBe(true);
  expect(isCurrent({ op: "show-layout", status: "ok", data: { schema: 1 } })).toBe(false);
  expect(isCurrent({ op: "show-layout", status: "problems", data: null })).toBe(false);
  expect(isCurrent({ op: "show-layout", status: "could-not-run", data: null })).toBe(false);
  expect(isCurrent({ op: "edit-layout", status: "ok", data: null })).toBe(false);
  expect(isCurrent({ op: "show-layout", status: "ok" })).toBe(false);
  expect(isCurrent(null)).toBe(false);
});
