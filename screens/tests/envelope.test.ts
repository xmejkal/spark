import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { findingWords } from "../src/envelope";
import { isCurrent, isRefusedMove } from "../src/move_envelope";

test("a could-not-run envelope gives its sentence and its fix", () => {
  const envelope = { status: "could-not-run", problems: [], unchecked: [{ sentence: "nothing is built", fix: "build again" }] };
  expect(findingWords(envelope)).toBe("nothing is built. Build again.");
});

test("every finding shows, in the envelope's own order: nothing ranks a problem over an unchecked", () => {
  const envelope = { unchecked: [{ sentence: "an unchecked", fix: "x" }], problems: [{ sentence: "a problem" }, { sentence: "another", fix: "y" }] };
  expect(findingWords(envelope)).toBe("an unchecked. X.\na problem\nanother. Y.");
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
  expect(findingWords(answer)).toBe(`${problem.sentence}. ${problem.fix[0].toUpperCase()}${problem.fix.slice(1)}.`);
  expect(findingWords(answer)!.split(problem.fix.slice(1))).toHaveLength(2); // the fix once, its first letter capital
  expect(findingWords({ problems: [{ sentence: "Ends with a stop.", fix: "do this" }] })).toBe("Ends with a stop. Do this.");
  expect(findingWords({ problems: [{ sentence: "Said", fix: "do you want this?" }] })).toBe("Said. Do you want this?"); // a fix with a stop gets no second one (P1854)
});

// P1705: the change list's fields are optional, so an older preview still fits, and a bad one is refused, never guessed.
import { previewOf } from "../src/move_envelope";
import { SceneError } from "../src/scene";
describe("the preview's change list fields", () => {
  const part = { id: "A", tag: "moved", turned: false, before_box: null, after_box: [1, 2, 3, 4], arrow: null, ghost: null };
  const join = { step: 5, tag: "moved", way_before: null, way_after: null };
  const of = (extra: object, parts: object[] = [part], joins: object[] = [join]) => () => previewOf({ op: "edit-layout", data: { preview: { words: "w", written: false, parts, joins, ...extra } } });
  test("an old preview without the new keys still fits", () => {
    expect(of({})).not.toThrow();
    expect(previewOf({ op: "edit-layout", data: { preview: { words: "w", written: false, parts: [part], joins: [join] } } })!.groups).toBeUndefined();
  });
  test("a full one fits: rank, words, because (null too), subject, parts and groups of members it holds", () => {
    const listed = { rank: 1, words: "A: pin 1 from h1 to h3.", because: null };
    expect(of({ groups: [{ words: "Moved 2", members: [{ part: "A" }, { step: 5 }] }] }, [{ ...part, ...listed }], [{ ...join, ...listed, because: "because A moves", subject: "A K to p", parts: ["A"] }])).not.toThrow();
  });
  test("a bad rank, a bad because, a bad subject, bad parts and a group naming nothing the preview holds are a SceneError", () => {
    for (const bad of [{ rank: 0 }, { rank: 6 }, { rank: 1.5 }, { rank: "1" }, { words: 3 }, { because: 3 }, { subject: 3 }]) {
      expect(of({}, [{ ...part, ...bad }])).toThrow(SceneError);
      expect(of({}, [part], [{ ...join, ...bad }])).toThrow(SceneError);
    }
    expect(of({}, [part], [{ ...join, parts: [1] }])).toThrow(SceneError);
    expect(of({ groups: [{ words: "Moved 1", members: [{ part: "Z" }] }] })).toThrow(SceneError);
    expect(of({ groups: [{ words: "Wires 1", members: [{ step: 99 }] }] })).toThrow(SceneError);
    expect(of({ groups: [{ words: 1, members: [] }] })).toThrow(SceneError);
    expect(of({ groups: "none" })).toThrow(SceneError);
  });
});

test("a fix that the sentence already ends with after a colon is said once (nothing_to_import)", () => {
  const said = "firmware/ holds nothing to import. The firmware cannot be imported without running main.py: move the code out of main.py into a module that main.py calls";
  expect(findingWords({ problems: [{ sentence: said, fix: "move the code out of main.py into a module that main.py calls" }] })).toBe(said);
});
