import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { previewOf, type Box, type Preview } from "../src/envelope";
import { firstStep, lastStep, marksShown, openingStep, stepFrom, stepLine } from "../src/player";
import { asNode, CASING_WIDTH, DEFAULT_TAG_SIZE, JUMPER, JUMPER_WIDTH, marksOf, NEW, OLD, OLD_WAY_WIDTH, type Mark } from "../src/preview_marks";
import { showPreview } from "../src/screen";
import { sceneOf, SceneError } from "../src/scene";
import { unsafeIn } from "../src/viewer";

const answer = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "edit-layout-move-preview.answer.json"), "utf8"));
const preview = previewOf(answer) as Preview;
const scene = sceneOf(answer);

const flat = (marks: Mark[]): Mark[] => marks.flatMap((m) => [m, ...flat(m.children ?? [])]);

describe("previewOf: a typed, validated read of data.preview", () => {
  test("the TactileButton move gives its three parts and four joins, with Python's strip and tags", () => {
    expect(preview.words.startsWith("Preview: nothing is kept yet. TactileButton, pin 1.l, moves to 50t.e.")).toBe(true);
    expect(preview.written).toBe(false);
    expect(preview.parts.map((p) => [p.id, p.tag])).toEqual([
      ["TactileButton", "moved"],
      ["LedRed5mm", "moved to fit"],
      ["R1", "moved to fit"],
    ]);
    expect(preview.joins.map((j) => j.step)).toEqual([5, 6, 8, 9]);
  });
  test("an answer with no preview, a show-layout answer and a refused move give null", () => {
    expect(previewOf({ ...answer, data: { ...answer.data, preview: null } })).toBeNull();
    expect(previewOf({ ...answer, op: "show-layout" })).toBeNull(); // even with a preview key: only edit-layout's is read
    expect(previewOf({ op: "show-layout", data: {} })).toBeNull();
    expect(previewOf({ op: "edit-layout", status: "problems", data: { scene: {}, preview: null } })).toBeNull();
    expect(previewOf(null)).toBeNull();
  });
  test("a malformed box, way, tag or words is a SceneError, never guessed", () => {
    const bad = (preview: unknown) => () => previewOf({ op: "edit-layout", data: { preview } });
    const part = { id: "A", tag: "moved", turned: false, before_box: null, after_box: [1, 2, 3, 4], ghost: null };
    const ok = { words: "w", written: false, tag_size: 9, parts: [part], joins: [] };
    expect(() => bad(ok)()).not.toThrow();
    expect(bad({ ...ok, parts: [{ ...part, after_box: [1, 2, 3] }] })).toThrow(SceneError);
    expect(bad({ ...ok, parts: [{ ...part, tag: 5 }] })).toThrow(SceneError);
    expect(bad({ ...ok, joins: [{ step: 1, tag: "t", way_before: null, way_after: [[1, 2], [3]] }] })).toThrow(SceneError);
    expect(bad({ ...ok, words: 7 })).toThrow(SceneError);
    expect(bad({ ...ok, written: "no" })).toThrow(SceneError);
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
    expect(gone[0].attrs["stroke-width"]).toBe(String(OLD_WAY_WIDTH));
    expect(OLD_WAY_WIDTH).toBe(1.5);
    expect(ways[0].attrs.d.startsWith("M")).toBe(true);
  });
  test("a measured box of the part's own drawing wins over Python's holes box, for each side, and Python's box stays the fallback", () => {
    const first = preview.parts[0].id;
    const measured = new Map([[first, { before: [10, 20, 30, 40] as [number, number, number, number], after: [100, 200, 30, 40] as [number, number, number, number] }]]);
    const all2 = flat(marksOf(preview, measured));
    const old = all2.filter((m) => m.attrs.class === "old-place");
    const fresh = all2.filter((m) => m.attrs.class === "new-place");
    expect([old[0].children![0].attrs.x, old[0].children![0].attrs.height]).toEqual(["10", "40"]);
    expect([fresh[0].attrs.x, fresh[0].attrs.y]).toEqual(["100", "200"]);
    expect(fresh[1].attrs.x).toBe(String(preview.parts[1].after_box![0])); // not measured: Python's box
    const tag = all2.find((m) => m.text === "moved")!;
    expect([tag.attrs.x, tag.attrs.y]).toEqual(preview.parts[0].tag_at!.map(String)); // the tag is where Python put it, whatever the measured box
  });
  test("every tag is Python's word, put by its mark, and the strip's words are not a mark", () => {
    const words = all.filter((m) => m.name === "text").map((m) => m.text);
    expect(words).toEqual(["moved", "moved to fit", "moved to fit", "rewired", "rewired", "rewired", "rewired"]);
    expect(words).not.toContain(preview.words);
  });
  test("a tag stands at Python's tag_at in Python's tag_size, and a mark with no tag_at has no tag (P1591)", () => {
    const part = { id: "A", tag: "moved", turned: false, before_box: null, after_box: [10, 20, 30, 40] as Box, ghost: null };
    const join = { step: 1, tag: "rewired", way_before: null, way_after: [[0, 0], [10, 0]] as [number, number][] };
    const tags = (p: Preview) => flat(marksOf(p)).filter((m) => m.name === "text");
    const at = tags({ words: "w", written: false, tag_size: 11, parts: [{ ...part, tag_at: [5, 6] }], joins: [{ ...join, tag_at: [7, 8] }] });
    expect(at.map((m) => [m.attrs.x, m.attrs.y, m.attrs["font-size"]])).toEqual([["5", "6", "11"], ["7", "8", "11"]]);
    expect(tags({ words: "w", written: false, tag_size: 11, parts: [part], joins: [join] })).toEqual([]); // the App places nothing
  });
  test("a preview written before tag_size has none, and its tags are drawn at the default size, not refused (P1591)", () => {
    const old = { op: "edit-layout", data: { preview: { words: "w", written: false, parts: [{ id: "A", tag: "moved", tag_at: [5, 6], turned: false, before_box: null, after_box: [10, 20, 30, 40], ghost: null }], joins: [] } } };
    const read = previewOf(old) as Preview;
    expect(read.tag_size).toBeUndefined();
    expect(flat(marksOf(read)).filter((m) => m.name === "text").map((m) => m.attrs["font-size"])).toEqual([String(DEFAULT_TAG_SIZE)]);
  });
  test("a tag_at that is no pair and a bad tag_size are a SceneError (P1591)", () => {
    const bad = (preview: unknown) => () => previewOf({ op: "edit-layout", data: { preview } });
    const part = { id: "A", tag: "moved", turned: false, before_box: null, after_box: null, ghost: null };
    const ok = { words: "w", written: false, tag_size: 9, parts: [part], joins: [] };
    expect(() => bad({ ...ok, parts: [{ ...part, tag_at: [1, 2] }] })()).not.toThrow();
    expect(bad({ ...ok, parts: [{ ...part, tag_at: [1] }] })).toThrow(SceneError);
    expect(bad({ ...ok, joins: [{ step: 1, tag: "t", tag_at: "here", way_before: null, way_after: null }] })).toThrow(SceneError);
    expect(bad({ ...ok, tag_size: "big" })).toThrow(SceneError);
    expect(bad({ ...ok, tag_size: 0 })).toThrow(SceneError);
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
      written: false,
      tag_size: 9,
      parts: [{ id: "A", tag: "moved", turned: false, before_box: null, after_box: null, ghost: null }],
      joins: [{ step: 1, tag: "rewired", way_before: null, way_after: null }],
    };
    expect(marksOf(none)).toEqual([]);
  });
});

describe("the strip of Python's words in each shell", () => {
  for (const name of ["app.html", "page.html"]) {
    const html = readFileSync(join(import.meta.dir, "..", "shells", name), "utf8") + "\n" + readFileSync(join(import.meta.dir, "..", "shells", "viewer.css"), "utf8"); // the stylesheet moved (P1460)
    test(`${name}: a hidden status element above the words, in the #FFFBEB look, holding no sentence of its own`, () => {
      expect(html).toMatch(/<p id="strip" role="status" hidden><\/p>/);
      expect(html.indexOf('id="strip"')).toBeLessThan(html.indexOf('id="words"'));
      expect(html).toMatch(/#strip \{[^}]*background: #FFFBEB;/);
      expect(html).not.toMatch(/nothing is kept/);
    });
  }
});

describe("what a step shows of a preview (Back)", () => {
  const fake = () => {
    const strip = { hidden: true };
    const step = { textContent: "" };
    const doc = { getElementById: (id: string) => (id === "strip" ? strip : id === "step" ? step : null) };
    const marks = { style: { display: "" } };
    return { doc: doc as unknown as Document, strip, step, marks };
  };
  test("a preview on its last step shows the marks and the strip and says Preview", () => {
    const f = fake();
    showPreview(f.doc, f.marks, preview, 9, 9);
    expect([f.marks.style.display, f.strip.hidden, f.step.textContent]).toEqual(["", false, "Preview · step 9 of 9"]);
  });
  test("Back to step 8 hides the marks only, the strip stays and the line says Preview; Next shows the marks again (P1594)", () => {
    const f = fake();
    showPreview(f.doc, f.marks, preview, 8, 9);
    expect([f.marks.style.display, f.strip.hidden, f.step.textContent]).toEqual(["none", false, "Preview · step 8 of 9"]);
    showPreview(f.doc, f.marks, preview, 9, 9);
    expect([f.marks.style.display, f.strip.hidden, f.step.textContent]).toEqual(["", false, "Preview · step 9 of 9"]);
  });
  test("Back and Next as the walk takes them (stepFrom): every step says Preview and keeps the strip, the marks only on 9 (P1594)", () => {
    const f = fake();
    const seen: string[] = [];
    let n = openingStep(scene, true) as number;
    for (const d of [0, -1, -1, 1, 1, 1]) {
      n = stepFrom(scene, n, d);
      showPreview(f.doc, f.marks, preview, n, lastStep(scene) as number);
      seen.push(`${f.step.textContent}|${f.strip.hidden ? "no strip" : "strip"}|${f.marks.style.display === "" ? "marks" : "no marks"}`);
    }
    expect(seen).toEqual([
      "Preview · step 9 of 9|strip|marks",
      "Preview · step 8 of 9|strip|no marks",
      "Preview · step 7 of 9|strip|no marks",
      "Preview · step 8 of 9|strip|no marks",
      "Preview · step 9 of 9|strip|marks",
      "Preview · step 9 of 9|strip|marks",
    ]);
  });
  test("after a kept write, Back says a plain Step N of 9 with no strip, and the strip is Python's word for an unkept move", () => {
    const f = fake();
    showPreview(f.doc, f.marks, { ...preview, written: true }, 8, 9);
    expect([f.strip.hidden, f.step.textContent]).toEqual([true, "Step 8 of 9"]);
  });
  test("a kept move shows its marks and strip on the last step, but its line is plain: nothing is only a preview", () => {
    const f = fake();
    showPreview(f.doc, f.marks, { ...preview, written: true }, 9, 9);
    expect([f.marks.style.display, f.strip.hidden, f.step.textContent]).toEqual(["", false, "Step 9 of 9"]);
  });
  test("a scene with no preview has no marks and no strip, and a plain line", () => {
    const f = fake();
    showPreview(f.doc, null, null, 9, 9);
    expect([f.strip.hidden, f.step.textContent]).toEqual([true, "Step 9 of 9"]);
    expect(stepLine(3, 9)).toBe("Step 3 of 9");
    expect(stepLine(9, 9, true)).toBe("Preview · step 9 of 9");
  });
});

describe("a trail on a perfboard's back face (P1642): a teal new way and a grey dashed old way, by the join's own kind", () => {
  const through = previewOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light.perfboard.through-e9.answer.json"), "utf8"))) as Preview;
  const trail = flat(marksOf(through));

  test("the dry run's joins are trails with a way before, a way after and the pitch", () => {
    expect(through.joins.length).toBeGreaterThan(0);
    for (const j of through.joins) expect([["bridge", "bare-wire"].includes(j.kind!), j.way_before!.length > 1, j.way_after!.length > 1]).toEqual([true, true, true]);
    expect(through.pitch).toBe(9.6);
  });
  test("a trail's new way is a teal casing 0.98 pitch wide with the solder drawn over it, no amber, and its old way is grey, dashed and at half", () => {
    const fresh = trail.filter((m) => m.attrs.class === "new-way");
    const gone = trail.filter((m) => m.attrs.class === "old-way");
    expect([fresh.length, gone.length]).toEqual([through.joins.length, through.joins.length]);
    const casings = trail.filter((m) => m.attrs.class === "casing");
    expect([casings.length, casings[0].attrs.stroke, casings[0].attrs["stroke-width"]]).toEqual([through.joins.length, NEW, "9.41"]); // ViewerPerfboardGrab: about 9.4 at 9.6
    expect([fresh[0].attrs.stroke, fresh[0].attrs["stroke-width"]]).toEqual(["#C7CDD3", "5.04"]); // the solder body, 0.525 pitch, over its 0.625 edge
    expect(trail.filter((m) => m.attrs.class === "edge")[0].attrs["stroke-width"]).toBe("6");
    expect(trail.indexOf(casings[0])).toBeLessThan(trail.indexOf(trail.filter((m) => m.attrs.class === "edge")[0]));
    expect([gone[0].attrs.stroke, gone[0].attrs["stroke-dasharray"], gone[0].attrs.opacity]).toEqual(["#8E969E", "4 3", "0.5"]);
    expect(trail.some((m) => m.attrs.stroke === JUMPER)).toBe(false);
  });
  test("the redrawn trail has its light centre line and a bead of 0.33 pitch at each point, as the sheet's solder has", () => {
    const wire = through.joins.find((j) => j.kind === "bare-wire")!;
    const marks = flat(marksOf({ ...through, joins: [wire] }));
    const light = marks.find((m) => m.attrs.class === "light")!;
    expect([light.attrs.stroke, light.attrs["stroke-width"], light.attrs.opacity]).toEqual(["#F4F6F8", "1.15", "0.9"]); // the tinned wire's line: 0.12 pitch at 0.9
    const beads = marks.filter((m) => m.name === "circle");
    expect(beads.length).toBe(wire.way_after!.length);
    expect([beads[0].attrs.r, beads[0].attrs.fill]).toEqual(["3.17", "url(#solder)"]);
    expect([beads[0].attrs.cx, beads[0].attrs.cy]).toEqual([String(Math.round(wire.way_after![0][0] * 10) / 10), String(Math.round(wire.way_after![0][1] * 10) / 10)]);
    expect(marks.indexOf(light)).toBeGreaterThan(marks.findIndex((m) => m.attrs.class === "new-way"));
  });
  test("the old way is a dashed line 0.2 pitch wide with butt ends, so its gaps stay open", () => {
    const gone = trail.filter((m) => m.attrs.class === "old-way")[0];
    expect([gone.attrs["stroke-width"], gone.attrs["stroke-linecap"]]).toEqual(["1.92", "butt"]);
  });
  test("a jumper join keeps the amber look and a join with no kind is drawn as before", () => {
    const way = { step: 1, tag: "moved", way_before: [[0, 0], [9.6, 0]] as [number, number][], way_after: [[0, 0], [9.6, 9.6]] as [number, number][] };
    const kinds = (kind?: string) => flat(marksOf({ words: "w", written: false, tag_size: 9, pitch: 9.6, parts: [], joins: [{ ...way, kind }] })).filter((m) => m.attrs.class === "new-way").map((m) => m.attrs.stroke);
    expect([kinds("jumper"), kinds(undefined), kinds("bridge")]).toEqual([[JUMPER], [JUMPER], ["#C7CDD3"]]);
  });
  test("a kind that is no text is a SceneError, never guessed", () => {
    const bad = () => previewOf({ op: "edit-layout", data: { preview: { words: "w", written: false, tag_size: 9, parts: [], joins: [{ step: 1, tag: "t", kind: 5, way_before: null, way_after: null }] } } });
    expect(bad).toThrow(SceneError);
  });
});
