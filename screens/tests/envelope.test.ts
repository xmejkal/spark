import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { findingWords, isCurrent, isRefusedMove } from "../src/envelope";

test("a could-not-run envelope gives its sentence and its fix", () => {
  const envelope = { status: "could-not-run", problems: [], unchecked: [{ sentence: "nothing is built", fix: "build again" }] };
  expect(findingWords(envelope)).toBe("nothing is built. Build again");
});

test("every finding shows, in the envelope's own order: nothing ranks a problem over an unchecked", () => {
  const envelope = { unchecked: [{ sentence: "an unchecked", fix: "x" }], problems: [{ sentence: "a problem" }, { sentence: "another", fix: "y" }] };
  expect(findingWords(envelope)).toBe("an unchecked. X\na problem\nanother. Y");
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

// P1656: a real refusal (the fixture is edit-layout's answer for R1) reads as two sentences: the sentence, a full stop, then the fix once.
test("a real refusal's sentence and fix are two sentences, the fix once", () => {
  const answer = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light.move-r1.answer.json"), "utf8"));
  const problem = answer.problems[0];
  expect(findingWords(answer)).toBe(`${problem.sentence}. ${problem.fix[0].toUpperCase()}${problem.fix.slice(1)}`);
  expect(findingWords(answer)!.split(problem.fix.slice(1))).toHaveLength(2); // the fix once, its first letter capital
  expect(findingWords({ problems: [{ sentence: "Ends with a stop.", fix: "do this" }] })).toBe("Ends with a stop. Do this");
});
