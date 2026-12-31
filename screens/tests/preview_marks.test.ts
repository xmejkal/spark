import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { previewOf, type Box, type Preview } from "../src/move_envelope";
import { firstStep, lastStep, marksShown, openingStep, stepFrom, stepLine } from "../src/player";
import { DEFAULT_TAG_SIZE, INK, marksOf, wiresOf } from "../src/preview_marks";
import { asNode, build, type Mark, strippedCopy } from "../src/svg_marks";
import { showPreview } from "../src/screen";
import { sceneOf, SceneError } from "../src/scene";
import { unsafeIn, UnsafeSvg } from "../src/safe_svg";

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
    const part = { id: "A", tag: "moved", turned: false, before_box: null, after_box: [1, 2, 3, 4], arrow: null, ghost: null };
    const ok = { words: "w", written: false, tag_size: 9, parts: [part], joins: [] };
    expect(() => bad(ok)()).not.toThrow();
    expect(bad({ ...ok, parts: [{ ...part, after_box: [1, 2, 3] }] })).toThrow(SceneError);
    expect(bad({ ...ok, parts: [{ ...part, tag: 5 }] })).toThrow(SceneError);
    expect(bad({ ...ok, parts: [{ ...part, arrow: [[1, 2], [3]] }] })).toThrow(SceneError);
    expect(bad({ ...ok, parts: [{ ...part, arrow: [[1, 2], [3, 4]] }] })).not.toThrow();
    expect(bad({ ...ok, joins: [{ step: 1, tag: "t", color: 5, way_before: null, way_after: null }] })).toThrow(SceneError);
    expect(bad({ ...ok, joins: [{ step: 1, tag: "t", moved: [true], way_before: null, way_after: null }] })).toThrow(SceneError);
    expect(bad({ ...ok, joins: [{ step: 1, tag: "t", color: "#aabbcc", moved: [true, false], way_before: null, way_after: null }] })).not.toThrow();
    expect(bad({ ...ok, joins: [{ step: 1, tag: "t", way_before: null, way_after: [[1, 2], [3]] }] })).toThrow(SceneError);
    expect(bad({ ...ok, words: 7 })).toThrow(SceneError);
    expect(bad({ ...ok, written: "no" })).toThrow(SceneError);
    expect(bad({ ...ok, parts: "none" })).toThrow(SceneError);
    expect(bad("text")).toThrow(SceneError);
  });
});

describe("the walk opens on the finished board, plain or preview", () => {
  test("a preview and a plain scene both open on the last step (9)", () => {
    expect(openingStep(scene, true)).toBe(lastStep(scene));
    expect(openingStep(scene, true)).toBe(9);
    expect(openingStep(scene, false)).toBe(lastStep(scene));
    expect(openingStep(scene, false)).toBe(9);
  });
  test("the marks show on the last step only, so Back shows none", () => {
    expect([1, 5, 8, 9].map((n) => marksShown(n, 9))).toEqual([false, false, false, true]);
  });
});

describe("the marks' data", () => {
  const marks = marksOf(preview);
  const all = flat(marks);

  test("each part has its own ghost at 30% in a group of its own, no dashed box, and an ink outline 4 off the body with no tint (P1705)", () => {
    const old = all.filter((m) => m.attrs.class === "before" && m.name === "g");
    const fresh = all.filter((m) => m.attrs.class === "new-place now");
    expect([old.length, fresh.length]).toEqual([3, 3]);
    const ghost = old[0].children![0];
    expect([ghost.attrs.opacity, ghost.attrs.class, ghost.markup]).toEqual(["0.30", "ghost", preview.parts[0].ghost!]);
    expect(all.some((m) => m.attrs["stroke-dasharray"] === "4 3" && m.name === "rect")).toBe(false);
    const box = preview.parts[0].after_box!;
    expect([fresh[0].attrs.x, fresh[0].attrs.y, fresh[0].attrs.width, fresh[0].attrs.height, fresh[0].attrs.rx]).toEqual([
      String(box[0] - 4), String(box[1] - 4), String(box[2] + 8), String(box[3] + 8), "5"]);
    expect([fresh[0].attrs.fill, fresh[0].attrs.stroke, fresh[0].attrs["stroke-width"], fresh[0].attrs["stroke-dasharray"]]).toEqual(["none", INK, "1.5", undefined]);
    expect(all.some((m) => /#0F766E/i.test(JSON.stringify(m.attrs)))).toBe(false); // no teal on the board, a trail's casing too (C1)
  });
  test("four corner ticks of 5 on the outline, and the new place is drawn after the ghost and the arrow", () => {
    const ticks = all.filter((m) => m.attrs.class === "corners");
    expect(ticks.length).toBe(3);
    const box = preview.parts[0].after_box!;
    const [x, y] = [box[0] - 4, box[1] - 4];
    expect(ticks[0].attrs.d.startsWith(`M${x + 5} ${y} L${x} ${y} L${x} ${y + 5} `)).toBe(true);
    expect(ticks[0].attrs.d.match(/M/g)!.length).toBe(4);
    expect([ticks[0].attrs.fill, ticks[0].attrs.stroke, ticks[0].attrs["stroke-width"]]).toEqual(["none", INK, "1.6"]);
    const at = (cls: string) => marks.findIndex((m) => flat([m]).some((n) => n.attrs.class === cls));
    expect([at("before"), at("move-arrow"), at("new-place now"), at("corners")]).toEqual([0, 1, 2, 3]);
  });
  test("the arrow is Python's two ends: a white casing 3.4 under an ink line 1.2, both drawn in by pathLength, and a two-polygon head, the shaft 4 short of the tip", () => {
    const arrow = all.filter((m) => m.attrs.class === "move-arrow");
    expect(arrow.length).toBe(3);
    const [start, tip] = preview.parts[0].arrow!;
    const [casing, line, white, teal] = arrow[0].children!;
    expect([casing.attrs.stroke, casing.attrs["stroke-width"], line.attrs.stroke, line.attrs["stroke-width"]]).toEqual(["#FFFFFF", "3.4", INK, "1.2"]);
    for (const m of [casing, line]) expect([m.attrs.pathLength, m.attrs["stroke-dasharray"], m.attrs.class, m.attrs["stroke-linecap"], m.attrs.x1, m.attrs.y1]).toEqual(["1", "1", "draw", "round", String(start[0]), String(start[1])]);
    const gap = Math.hypot(Number(line.attrs.x2) - tip[0], Number(line.attrs.y2) - tip[1]);
    expect(Math.abs(gap - 4)).toBeLessThan(0.2);
    expect([white.name, white.attrs.class, white.attrs.fill, white.attrs.stroke, white.attrs["stroke-width"]]).toEqual(["polygon", "head", "#FFFFFF", "#FFFFFF", "2"]);
    expect([teal.attrs.class, teal.attrs.fill, teal.attrs.stroke, teal.attrs.points]).toEqual(["head", INK, undefined, white.attrs.points]);
    expect(white.attrs.points.startsWith(`${tip[0]},${tip[1]} `)).toBe(true);
  });
  test("a part with no arrow from Python (a move under 8 units, a box missing) is drawn with none, the tint and outline staying", () => {
    const part = { id: "A", tag: "moved", turned: false, before_box: [0, 0, 10, 10] as Box, after_box: [3, 0, 10, 10] as Box, arrow: null, ghost: "<g/>" };
    const out = flat(marksOf({ words: "w", written: false, tag_size: 7.2, parts: [part], joins: [] }));
    expect(out.some((m) => m.attrs.class === "move-arrow")).toBe(false);
    expect(out.some((m) => m.attrs.class === "new-place now")).toBe(true);
    expect(flat(marksOf({ words: "w", written: false, tag_size: 7.2, parts: [{ ...part, arrow: undefined }], joins: [] })).some((m) => m.attrs.class === "move-arrow")).toBe(false);
  });
  test("each changed jumper has its own color over one halo stroke (8.8 at 25%) then a white casing 4 and a body 2.2, its old way dashed 3 3 at 35% in that color", () => {
    const halos = all.filter((m) => m.attrs.class === "halo");
    const casings = all.filter((m) => m.attrs.class === "casing");
    const ways = all.filter((m) => m.attrs.class === "new-way");
    expect([halos.length, casings.length, ways.length]).toEqual([4, 4, 4]);
    const first = preview.joins[0];
    expect(first.color).toMatch(/^#[0-9a-f]{6}$/);
    expect(halos.slice(0, 1).map((m) => [m.attrs.stroke, m.attrs["stroke-width"], m.attrs["stroke-opacity"], m.attrs["stroke-linecap"], m.attrs.d])).toEqual([
      [first.color, "8.8", "0.25", "round", ways[0].attrs.d]]);
    expect([casings[0].attrs["stroke-width"], casings[0].attrs.stroke, ways[0].attrs["stroke-width"], ways[0].attrs.stroke]).toEqual(["4", "#FFFFFF", "2.2", first.color]);
    expect(all.indexOf(halos[0])).toBeLessThan(all.indexOf(casings[0]));
    expect(all.indexOf(casings[0])).toBeLessThan(all.indexOf(ways[0]));
    expect(all.some((m) => m.attrs.stroke === "#B45309")).toBe(false); // no amber
    const gone = all.filter((m) => m.attrs.class === "old-way before");
    expect(gone.length).toBe(4);
    expect([gone[0].attrs.stroke, gone[0].attrs["stroke-dasharray"], gone[0].attrs["stroke-opacity"], gone[0].attrs["stroke-width"], gone[0].attrs.opacity]).toEqual([first.color, "3 3", "0.35", "1.1", undefined]);
    expect(ways[0].attrs.d.startsWith("M")).toBe(true);
    const dots = all.filter((m) => m.name === "circle" && m.attrs.class === undefined);
    expect([dots.length, dots[0].attrs.r, dots[0].attrs.fill, dots[0].attrs.stroke, dots[0].attrs["stroke-width"]]).toEqual([8, "3", first.color, "#FFFFFF", "0.8"]);
  });
  test("a jumper whose own wire group the picture holds is drawn again with that group, its pill too, over the halos and instead of a casing and a body of marks", () => {
    const wires = new Map([[preview.joins[0].step, '<g class="wire"><path d="M0 0"/></g>']]);
    const out = flat(marksOf(preview, new Map(), wires));
    const again = out.filter((m) => m.attrs.class === "wire-again");
    expect([again.length, again[0].markup, out.filter((m) => m.attrs.class === "casing").length]).toEqual([1, '<g class="wire"><path d="M0 0"/></g>', 3]);
    expect(out.indexOf(again[0])).toBeGreaterThan(out.findIndex((m) => m.attrs.class === "halo" && m.attrs["stroke-width"] === "6"));
    expect(preview.joins[0].moved).toEqual([false, true]);
    expect(out.filter((m) => m.attrs.class === "changed-end").length).toBe(6); // the rings stay
  });
  // A fake picture: a wire group with its step, a pill, and the attributes a clone must lose.
  const fakeWire = (kept: string[]) => {
    const attrs = new Map<string, string>([["class", "wire"], ["data-step", "5"], ["id", "w5"], ["role", "img"]]);
    const own = {
      cloneNode: () => ({ attrs: new Map(attrs), children: ["pill"], removeAttribute(n: string) { this.attrs.delete(n); } }),
    };
    return { querySelector: (sel: string) => (kept.some((step) => sel === `g.wire[data-step="${step}"]`) ? own : null) } as unknown as SVGSVGElement;
  };
  const show = (el: unknown): string => { const c = el as { attrs: Map<string, string>; children: string[] }; return `${[...c.attrs.keys()].join(",")}|${c.children.join(",")}`; };
  test("strippedCopy takes every marker attribute off its copy and leaves the original as it was (P1697 lens)", () => {
    const names = ["data-part", "data-pin", "data-step", "role", "tabindex", "aria-label", "aria-checked", "id"];
    const original = new Map<string, string>([["class", "part"], ...names.map((n) => [n, "x"] as [string, string])]);
    const el = { cloneNode: () => ({ attrs: new Map(original), removeAttribute(n: string) { this.attrs.delete(n); } }) } as unknown as Element;
    const copy = strippedCopy(el) as unknown as { attrs: Map<string, string> };
    expect([...copy.attrs.keys()]).toEqual(["class"]);
    expect(original.size).toBe(names.length + 1);
  });
  test("the copied wire group keeps its pill and carries no data-step, and a wire the picture holds no group of is drawn from its color", () => {
    const found = wiresOf(fakeWire(["5"]), preview, show);
    expect([...found.keys()]).toEqual([5]); // only the join of step 5; the others have no group in this picture
    expect(found.get(5)).toBe("class|pill"); // the pill stays; data-step, id and role went with the strip
    const none = wiresOf(fakeWire([]), preview, show);
    expect(none.size).toBe(0);
    const drawn = flat(marksOf(preview, new Map(), none));
    expect(drawn.some((m) => m.attrs.class === "wire-again")).toBe(false);
    const body = drawn.find((m) => m.attrs.class === "new-way")!;
    expect([body.attrs.stroke, body.attrs["stroke-width"]]).toEqual([preview.joins[0].color, "2.2"]);
  });
  test("a ring of 6.5 in the wire's color stands only on an end Python says moved, and a jumper with no old way has a ring on both ends", () => {
    const rings = (joins: Preview["joins"]) => flat(marksOf({ words: "w", written: false, tag_size: 7.2, parts: [], joins })).filter((m) => m.attrs.class === "changed-end");
    const way = { step: 1, tag: "rewired", color: "#d0202a", way_before: [[0, 0], [0, 10]] as [number, number][], way_after: [[0, 0], [20, 10]] as [number, number][] };
    const one = rings([{ ...way, moved: [false, true] }]);
    expect(one.map((m) => [m.attrs.cx, m.attrs.cy])).toEqual([["20", "10"]]);
    expect([one[0].attrs.r, one[0].attrs.fill, one[0].attrs.stroke, one[0].attrs["stroke-width"]]).toEqual(["6.5", "none", "#d0202a", "1.4"]);
    expect(rings([{ ...way, moved: [false, false] }])).toEqual([]);
    expect(rings([{ ...way, moved: [true, true], way_before: null }]).length).toBe(2);
    expect(rings([way])).toEqual([]); // an older preview names none
    expect(preview.joins.map((j) => j.moved)).toEqual([[false, true], [false, true], [true, true], [true, true]]);
    expect(all.filter((m) => m.attrs.class === "changed-end").length).toBe(6);
  });
  test("a jumper that names no color is drawn in ink, never amber", () => {
    const j = { step: 1, tag: "rewired", way_before: null, way_after: [[0, 0], [9, 9]] as [number, number][] };
    expect(flat(marksOf({ words: "w", written: false, parts: [], joins: [j] })).find((m) => m.attrs.class === "new-way")!.attrs.stroke).toBe(INK);
  });
  test("a measured box of the part's own drawing wins over Python's holes box for the new place, and Python's box stays the fallback", () => {
    const first = preview.parts[0].id;
    const measured = new Map([[first, { after: [100, 200, 30, 40] as [number, number, number, number] }]]);
    const all2 = flat(marksOf(preview, measured));
    const fresh = all2.filter((m) => m.attrs.class === "new-place now");
    expect([fresh[0].attrs.x, fresh[0].attrs.y, fresh[0].attrs.width]).toEqual(["96", "196", "38"]);
    expect(fresh[1].attrs.x).toBe(String(preview.parts[1].after_box![0] - 4)); // not measured: Python's box
    const tag = all2.find((m) => m.text === "moved")!;
    expect([tag.attrs.x, tag.attrs.y]).toEqual(preview.parts[0].tag_at!.map(String)); // the tag is where Python put it, whatever the measured box
  });
  test("a tag is ink, 7.2 at weight 600, on a paper pill that fades in (the group's class)", () => {
    const group = all.find((m) => m.attrs.class === "tag")!;
    const [pill, text] = group.children!;
    expect([text.attrs["font-size"], text.attrs["font-weight"], text.attrs.fill]).toEqual(["7.2", "600", INK]);
    expect([pill.name, pill.attrs.fill]).toEqual(["rect", "#FBFAF7"]);
    expect(Number(pill.attrs.x)).toBeLessThan(Number(text.attrs.x)); // the pill reaches round the word
  });
  test("the pill's width is Python's tag_extent plus the padding, and a tag with no tag_extent is the word alone (P1705)", () => {
    const part = { id: "A", tag: "moved", tag_at: [5, 6] as [number, number], turned: false, before_box: null, after_box: [10, 20, 30, 40] as Box, ghost: null };
    const pill = (box?: [number, number]) => flat(marksOf({ words: "w", written: false, parts: [{ ...part, tag_extent: box }], joins: [] })).filter((m) => m.name === "rect" && m.attrs.fill === "#FBFAF7");
    expect(pill([50, 7.2])[0].attrs.width).toBe("56"); // 50 + 2 * 3
    expect(pill([90, 7.2])[0].attrs.width).toBe("96"); // nothing in the viewer says how wide a letter is
    expect(pill(undefined)).toEqual([]);
  });
  test("C6: the word drawn is Python's subject (the list button's name), the tag when an older preview has none", () => {
    const part = { id: "A", tag: "moved", subject: "A", tag_at: [5, 6] as [number, number], turned: false, before_box: null, after_box: [10, 20, 30, 40] as Box, ghost: null };
    const words = (p: typeof part) => flat(marksOf({ words: "w", written: false, parts: [p], joins: [] })).filter((m) => m.name === "text").map((m) => m.text);
    expect([words(part), words({ ...part, subject: undefined as unknown as string })]).toEqual([["A"], ["moved"]]);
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
    expect(bad({ ...ok, parts: [{ ...part, tag_extent: [1] }] })).toThrow(SceneError);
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

describe("the slow hints are the page's CSS, under no-preference, and the marks carry only classes (P1697)", () => {
  const css = readFileSync(join(import.meta.dir, "..", "shells", "viewer.css"), "utf8");
  const motion = css.slice(css.indexOf("@media (prefers-reduced-motion: no-preference)"));
  test("every animation is inside the media query, so reduced motion leaves each mark at its own steady value", () => {
    expect(css).toContain("@media (prefers-reduced-motion: no-preference) {");
    expect(css.slice(0, css.indexOf("@media (prefers-reduced-motion: no-preference)")).match(/animation:/g)).toBeNull(); // none before the query
    expect(motion.match(/animation:/g)!.length).toBe(9); // P1706 added the rest's fade and the waiting dot's pulse, P1690 the build bar's slide, P1691 the line card's ticks
  });
  test("each class a mark carries has its beat: the halo breathes 6 s and the ring 4.5 s, the arrow draws once in 600 ms, a tag fades in once in 300 ms, and nothing else moves", () => {
    const beat = (cls: string) => motion.match(new RegExp(`\\.preview-marks \\.${cls}\\s*\\{ animation: \\w+\\s+([\\d.]+m?s)`))?.[1];
    expect(["halo", "changed-end", "draw", "head", "tag", "before", "now", "corners"].map(beat)).toEqual(["6s", "4.5s", "600ms", "600ms", "300ms", undefined, undefined, undefined]);
  });
  test("P1706: the rest marks fade in over 150 ms to 70%, the waiting dot pulses over 1.2 s", () => {
    expect(motion).toMatch(/\.drag-marks \.rest\s*\{ animation: restin\s+150ms/);
    expect(motion).toMatch(/\.drag-marks \.wait-dot\s*\{ animation: waiting\s+1\.2s/);
    expect(css).toMatch(/@keyframes restin\s*\{ from \{ opacity: 0 \} to \{ opacity: \.7 \} \}/);
  });
  test("the dim: the other changes at 25% in 200 ms while one is looked at, none of it under reduced motion", () => {
    expect(css).toMatch(/\.preview-marks\[data-looking\] \.change:not\(\.looked\) \{ opacity: \.25; \}/);
    expect(css).toMatch(/\.preview-marks \.change \{ transition: opacity 200ms ease; \}/);
    expect(css).toMatch(/prefers-reduced-motion: reduce\) \{ \.preview-marks \.change \{ transition: none; \}/);
  });
  test("the classes the CSS animates are the classes the marks carry", () => {
    const classes = new Set(flat(marksOf(preview)).flatMap((m) => (m.attrs.class ?? "").split(" ")));
    for (const cls of ["halo", "changed-end", "draw", "head", "tag"]) expect(classes.has(cls)).toBe(true);
  });
  test("no mark carries a style or an animation, and pathLength is in the vocabulary", () => {
    const names = new Set(flat(marksOf(preview)).flatMap((m) => [m.name, ...Object.keys(m.attrs)]));
    expect(["style", "animate", "animatetransform"].some((n) => names.has(n))).toBe(false);
    expect(unsafeIn(asNode({ name: "line", attrs: { pathLength: "1" } }))).toBe(false);
  });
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
  test("a trail's new way is an ink casing 0.98 pitch wide with the solder drawn over it, no amber, and its old way is grey, dashed and at half", () => {
    const fresh = trail.filter((m) => m.attrs.class === "new-way");
    const gone = trail.filter((m) => m.attrs.class === "old-way");
    expect([fresh.length, gone.length]).toEqual([through.joins.length, through.joins.length]);
    const casings = trail.filter((m) => m.attrs.class === "casing");
    expect([casings.length, casings[0].attrs.stroke, casings[0].attrs["stroke-width"]]).toEqual([through.joins.length, INK, "9.41"]); // ViewerPerfboardGrab: about 9.4 at 9.6
    expect([fresh[0].attrs.stroke, fresh[0].attrs["stroke-width"]]).toEqual(["#C7CDD3", "5.04"]); // the solder body, 0.525 pitch, over its 0.625 edge
    expect(trail.filter((m) => m.attrs.class === "edge")[0].attrs["stroke-width"]).toBe("6");
    expect(trail.indexOf(casings[0])).toBeLessThan(trail.indexOf(trail.filter((m) => m.attrs.class === "edge")[0]));
    expect([gone[0].attrs.stroke, gone[0].attrs["stroke-dasharray"], gone[0].attrs.opacity]).toEqual(["#8E969E", "4 3", "0.5"]);
    expect(trail.some((m) => m.attrs.stroke === "#B45309" || m.attrs.class === "halo")).toBe(false);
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
  test("a jumper join and a join with no kind are drawn in the wire's color (ink when it names none), and a bridge is a trail", () => {
    const way = { step: 1, tag: "moved", way_before: [[0, 0], [9.6, 0]] as [number, number][], way_after: [[0, 0], [9.6, 9.6]] as [number, number][] };
    const kinds = (kind?: string) => flat(marksOf({ words: "w", written: false, tag_size: 9, pitch: 9.6, parts: [], joins: [{ ...way, kind }] })).filter((m) => m.attrs.class === "new-way").map((m) => m.attrs.stroke);
    expect([kinds("jumper"), kinds(undefined), kinds("bridge")]).toEqual([[INK], [INK], ["#C7CDD3"]]); // no color: ink
    const colored = (kind?: string) => flat(marksOf({ words: "w", written: false, tag_size: 9, pitch: 9.6, parts: [], joins: [{ ...way, kind, color: "#d0202a" }] })).filter((m) => m.attrs.class === "new-way").map((m) => m.attrs.stroke);
    expect([colored("jumper"), colored(undefined), colored("bridge")]).toEqual([["#d0202a"], ["#d0202a"], ["#C7CDD3"]]); // a named color wins for a jumper; a trail keeps its solder
  });
  test("a kind that is no text is a SceneError, never guessed", () => {
    const bad = () => previewOf({ op: "edit-layout", data: { preview: { words: "w", written: false, tag_size: 9, parts: [], joins: [{ step: 1, tag: "t", kind: 5, way_before: null, way_after: null }] } } });
    expect(bad).toThrow(SceneError);
  });
});

// P1705: the change groups and the outline-only old place. A real answer (the fixture is edit-layout's dry run for LedRed5mm to 20b.f) carries Python's `groups`.
describe("each change's marks are one group, by Python's groups (P1705)", () => {
  const led = previewOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light.move-led-a-20b.answer.json"), "utf8"))) as Preview;
  const members = led.groups!.flatMap((g) => g.members);
  const wrappers = marksOf(led).filter((m) => m.name === "g" && (m.attrs.class ?? "").startsWith("change "));

  test("the wrappers carry change-<i>, <i> the place among Python's members, in Python's order (Moved, Moved to fit, Jumpers)", () => {
    expect(led.groups!.map((g) => g.words)).toEqual(["Moved 2", "Moved to fit 3", "Jumpers 4"]); // Python's words, the surface's own noun
    expect(wrappers.map((m) => m.attrs.class).sort()).toEqual(members.map((_, i) => `change change-${i}`).sort());
    const part = (id: string) => wrappers.find((m) => m.attrs.class === `change change-${members.findIndex((x) => "part" in x && x.part === id)}`)!;
    expect(flat([part("LedRed5mm")]).some((m) => m.attrs.class === "new-place now")).toBe(true); // the first member is the part moved
    expect(members.findIndex((x) => "part" in x && x.part === "LedRed5mm")).toBe(0);
    expect(members.findIndex((x) => "part" in x && x.part === "R1")).toBeLessThan(members.findIndex((x) => "step" in x && x.step === 5)); // Fitted before Wires
  });
  test("a preview with no groups has no wrappers", () => {
    expect(marksOf({ ...led, groups: undefined }).some((m) => (m.attrs.class ?? "").startsWith("change "))).toBe(false);
  });
  test("a part moved to fit has a dashed outline and the moved part a solid one", () => {
    const outlines = flat(marksOf(led)).filter((m) => m.attrs.class === "new-place now");
    expect(outlines.length).toBe(led.parts.length); // one outline per part, in the parts' order
    expect(outlines.map((m, i) => [led.parts[i].rank, m.attrs["stroke-dasharray"]])).toEqual(led.parts.map((p) => [p.rank, p.rank === 4 ? "4 3" : undefined]));
  });
  test("a wide part (Python's ghost is null) draws its old place as an outline only, never a ghost", () => {
    const wide = led.parts.find((p) => p.ghost === null && p.before_box !== null)!;
    expect(wide.id).toBe("board");
    const out = flat(marksOf({ ...led, parts: [wide], joins: [], groups: undefined }));
    const box = out.find((m) => m.attrs.class === "before old-box")!;
    expect([box.name, box.attrs.fill, box.attrs.stroke, box.attrs["stroke-opacity"]]).toEqual(["rect", "none", INK, "0.30"]);
    expect(out.some((m) => m.attrs.class === "ghost")).toBe(false);
    expect(out.some((m) => m.attrs.class === "move-arrow")).toBe(false); // a fitted part has no arrow
  });
});

describe("build: a ghost is checked before anything is imported (P1819)", () => {
  const svgNs = "http://www.w3.org/2000/svg";
  const element = (localName: string, attrs: Array<[string, string]> = [], children: unknown[] = []) =>
    ({ localName, namespaceURI: svgNs, attributes: attrs.map(([name, value]) => ({ name, value })), children });
  const imported: unknown[] = [];
  const doc = {
    createElementNS: () => ({ setAttribute() {}, appendChild() {}, textContent: "" }),
    importNode: (node: unknown) => { imported.push(node); return node; },
  } as unknown as Document;
  // bun has no DOMParser: a fake one answers a given svg, and the old one is put back (requirements_view.test.ts sets its own at module level)
  const parsing = (svg: unknown, run: () => void) => {
    const g = globalThis as unknown as { DOMParser: unknown };
    const saved = g.DOMParser;
    g.DOMParser = class { parseFromString() { return { getElementsByTagName: () => [], documentElement: svg }; } };
    imported.length = 0;
    try { run(); } finally { g.DOMParser = saved; }
  };
  test("a ghost outside the vocabulary is refused before anything is imported", () => {
    parsing(element("svg", [], [element("rect", [["onload", "x()"]])]), () => {
      expect(() => build(doc, { name: "g", attrs: {}, markup: '<rect onload="x()"/>' }, "unsafe")).toThrow(UnsafeSvg);
      expect(imported.length).toBe(0);
    });
  });
  test("a safe ghost is imported once", () => {
    parsing(element("svg", [], [element("rect", [["width", "1"]])]), () => {
      build(doc, { name: "g", attrs: {}, markup: '<rect width="1"/>' }, "unsafe");
      expect(imported.length).toBe(1);
    });
  });
});
