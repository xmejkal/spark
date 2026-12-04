import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { previewOf, type Preview } from "../src/envelope";
import { firstStep, lastStep, marksShown, openingStep } from "../src/player";
import { asNode, CASING_WIDTH, JUMPER, JUMPER_WIDTH, marksOf, NEW, OLD, type Mark } from "../src/preview_marks";
import { sceneOf, SceneError } from "../src/scene";
import { unsafeIn } from "../src/viewer";

const answer = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "edit-layout-move-preview.answer.json"), "utf8"));
const preview = previewOf(answer) as Preview;
const scene = sceneOf(answer);

const flat = (marks: Mark[]): Mark[] => marks.flatMap((m) => [m, ...flat(m.children ?? [])]);

describe("previewOf: a typed, validated read of data.preview", () => {
  test("the TactileButton move gives its three parts and four joins, with Python's strip and tags", () => {
    expect(preview.words).toBe("Preview: nothing is kept yet.");
    expect(preview.parts.map((p) => [p.id, p.tag])).toEqual([
      ["TactileButton", "moved"],
      ["LedRed5mm", "moved to fit"],
      ["R1", "moved to fit"],
    ]);
    expect(preview.joins.map((j) => j.step)).toEqual([5, 6, 8, 9]);
  });
  test("an answer with no preview, a show-layout answer and a refused move give null", () => {
    expect(previewOf({ ...answer, data: { ...answer.data, preview: null } })).toBeNull();
    expect(previewOf({ op: "show-layout", data: {} })).toBeNull();
    expect(previewOf({ op: "edit-layout", status: "problems", data: { scene: {}, preview: null } })).toBeNull();
    expect(previewOf(null)).toBeNull();
  });
  test("a malformed box, way, tag or words is a SceneError, never guessed", () => {
    const bad = (preview: unknown) => () => previewOf({ op: "edit-layout", data: { preview } });
    const part = { id: "A", tag: "moved", turned: false, before_box: null, after_box: [1, 2, 3, 4], ghost: null };
    const ok = { words: "w", parts: [part], joins: [] };
    expect(() => bad(ok)()).not.toThrow();
    expect(bad({ ...ok, parts: [{ ...part, after_box: [1, 2, 3] }] })).toThrow(SceneError);
    expect(bad({ ...ok, parts: [{ ...part, tag: 5 }] })).toThrow(SceneError);
    expect(bad({ ...ok, joins: [{ step: 1, tag: "t", way_before: null, way_after: [[1, 2], [3]] }] })).toThrow(SceneError);
    expect(bad({ ...ok, words: 7 })).toThrow(SceneError);
    expect(bad({ ...ok, parts: "none" })).toThrow(SceneError);
    expect(bad("text")).toThrow(SceneError);
  });
});

describe("the walk opens on the finished board for a preview and on step 1 otherwise", () => {
  test("a preview opens on the last step (9) and a plain scene on the first (1)", () => {
    expect(openingStep(scene, true)).toBe(lastStep(scene));
    expect(openingStep(scene, true)).toBe(9);
    expect(openingStep(scene, false)).toBe(firstStep(scene));
    expect(openingStep(scene, false)).toBe(1);
  });
  test("the marks show on the last step only, so Back shows none", () => {
    expect([1, 5, 8, 9].map((n) => marksShown(n, 9))).toEqual([false, false, false, true]);
  });
});

describe("the marks' data", () => {
  const marks = marksOf(preview);
  const all = flat(marks);

  test("each part has a dashed grey box of its old place with its ghost at 35%, and a teal 15% box of its new place", () => {
    const old = all.filter((m) => m.attrs.class === "old-place");
    const fresh = all.filter((m) => m.attrs.class === "new-place");
    expect([old.length, fresh.length]).toEqual([3, 3]);
    const box = old[0].children![0];
    expect([box.attrs.stroke, box.attrs["stroke-dasharray"], box.attrs.fill]).toEqual([OLD, "4 3", "none"]);
    const ghost = old[0].children![1];
    expect([ghost.attrs.opacity, ghost.attrs.class]).toEqual(["0.35", "ghost"]);
    expect(ghost.markup).toBe(preview.parts[0].ghost!);
    expect([fresh[0].attrs.fill, fresh[0].attrs["fill-opacity"]]).toEqual([NEW, "0.15"]);
  });
  test("the old box is round the old holes and the new box round the new ones, never swapped", () => {
    const [old, fresh] = [all.find((m) => m.attrs.class === "old-place")!.children![0], all.find((m) => m.attrs.class === "new-place")!];
    expect([Number(old.attrs.x), Number(fresh.attrs.x)]).toEqual([preview.parts[0].before_box![0], preview.parts[0].after_box![0]]);
    expect(Number(old.attrs.x)).toBeLessThan(Number(fresh.attrs.x));
  });
  test("each changed jumper is a 4 wide amber path on a 7 wide white casing drawn under it, with its old way dashed and faint", () => {
    const casings = all.filter((m) => m.attrs.class === "casing");
    const ways = all.filter((m) => m.attrs.class === "new-way");
    expect([casings.length, ways.length]).toEqual([4, 4]);
    expect([casings[0].attrs["stroke-width"], casings[0].attrs.stroke]).toEqual([String(CASING_WIDTH), "#FFFFFF"]);
    expect([ways[0].attrs["stroke-width"], ways[0].attrs.stroke]).toEqual([String(JUMPER_WIDTH), JUMPER]);
    expect(all.indexOf(casings[0])).toBeLessThan(all.indexOf(ways[0]));
    const gone = all.filter((m) => m.attrs.class === "old-way");
    expect([gone.length, gone[0].attrs["stroke-dasharray"], gone[0].attrs.opacity]).toEqual([4, "4 3", "0.35"]);
    expect(ways[0].attrs.d.startsWith("M")).toBe(true);
  });
  test("every tag is Python's word, put by its mark, and the strip's words are not a mark", () => {
    const words = all.filter((m) => m.name === "text").map((m) => m.text);
    expect(words).toEqual(["moved", "moved to fit", "moved to fit", "rewired", "rewired", "rewired", "rewired"]);
    expect(words).not.toContain(preview.words);
  });
  test("every element and attribute of every mark is in spark's own SVG vocabulary", () => {
    for (const mark of marks) expect(unsafeIn(asNode(mark))).toBe(false);
  });
  test("a ghost holds no data-part, data-pin or data-step, so no pick or step reaches it", () => {
    for (const p of preview.parts) expect(p.ghost).not.toMatch(/data-(part|pin|step)=/);
  });
  test("a mark outside the vocabulary is refused: the check is on the marks", () => {
    const bad: Mark = { name: "rect", attrs: { x: "0", onclick: "run()" } };
    expect(unsafeIn(asNode(bad))).toBe(true);
    expect(unsafeIn(asNode({ name: "foreignObject", attrs: {} }))).toBe(true);
  });
  test("no box and no way, no mark: a part with no boxes and a join with no ways draw nothing", () => {
    const none: Preview = {
      words: "w",
      parts: [{ id: "A", tag: "moved", turned: false, before_box: null, after_box: null, ghost: null }],
      joins: [{ step: 1, tag: "rewired", way_before: null, way_after: null }],
    };
    expect(marksOf(none)).toEqual([]);
  });
});

describe("the strip of Python's words in each shell", () => {
  for (const name of ["app.html", "page.html"]) {
    const html = readFileSync(join(import.meta.dir, "..", "shells", name), "utf8");
    test(`${name}: a hidden status element above the words, in the #FFFBEB look, holding no sentence of its own`, () => {
      expect(html).toMatch(/<p id="strip" role="status" hidden><\/p>/);
      expect(html.indexOf('id="strip"')).toBeLessThan(html.indexOf('id="words"'));
      expect(html).toMatch(/#strip \{[^}]*background: #FFFBEB;/);
      expect(html).not.toMatch(/nothing is kept/);
    });
  }
});
