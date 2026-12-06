import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { previewOf } from "../src/envelope";
import { dragMarks, INK, lift, mouseReach, oldPlace, REST_OPACITY, RING_RED, TEAL, withoutOwn } from "../src/drag_view";
import { asNode, INK as PREVIEW_INK, marksOf, type Mark } from "../src/preview_marks";
import { unsafeIn } from "../src/viewer";

const base = { pitch: 9.6, halo: null, band: null, ring: null, faint: null };

describe("dragMarks", () => {
  test("a rest draws nothing", () => {
    expect(dragMarks(base)).toEqual([]);
  });
  test("a trail under the pointer gets a teal halo", () => {
    const [halo] = dragMarks({ ...base, halo: [[0, 0], [9.6, 0]] });
    expect(halo.name).toBe("polyline");
    expect(halo.attrs.stroke).toBe(TEAL);
    expect(halo.attrs.points).toBe("0,0 9.6,0");
  });
  test("a held trail's two ends run to the pointer as two dashed teal lines", () => {
    const lines = dragMarks({ ...base, band: { from: [[0, 0], [50, 0]], to: [20, 30] } });
    expect(lines.map((l) => [l.attrs.x1, l.attrs.y1, l.attrs.x2, l.attrs.y2])).toEqual([["0", "0", "20", "30"], ["50", "0", "20", "30"]]);
    expect(lines.every((l) => l.attrs.stroke === TEAL && l.attrs["stroke-dasharray"] !== undefined)).toBe(true);
  });
  test("the ring is 1.5 pitches across: ink while waiting, teal when allowed, red and crossed when refused", () => {
    const ring = (verdict: "checking" | "ok" | "refused" | null) => dragMarks({ ...base, ring: { at: [10, 10], verdict } });
    expect(ring("checking")).toHaveLength(1);
    expect(ring("checking")[0].attrs).toMatchObject({ r: String(9.6 * 0.75), stroke: INK });
    expect(ring("ok")[0].attrs.stroke).toBe(TEAL);
    const refused = ring("refused");
    expect(refused).toHaveLength(3);
    expect(refused.every((m) => m.attrs.stroke === RING_RED)).toBe(true);
  });
  test("the refused ring is #F87171, 3:1 against the black board (WCAG 1.4.11)", () => {
    expect(RING_RED).toBe("#F87171");
  });
  test("every mark is in spark's SVG vocabulary", () => {
    const all = dragMarks({ pitch: 9.6, halo: [[0, 0], [1, 1]], band: { from: [[0, 0]], to: [5, 5] }, ring: { at: [1, 1], verdict: "refused" }, faint: [[0, 0], [2, 2]] });
    expect(all.length).toBeGreaterThan(4);
    for (const m of all) expect(unsafeIn(asNode(m))).toBe(false);
  });
});

test("P1637: a held part's translate goes in front of its own transform, and a part with none gets the translate alone", () => {
  expect(lift("translate(126 90.4) rotate(90 14 13)", 3, -4)).toBe("translate(3 -4) translate(126 90.4) rotate(90 14 13)");
  expect(lift(null, 3, -4)).toBe("translate(3 -4)");
});

test("P1637: the mouse reaches 12 px: 8.5 units on a board drawn at 1.414 px a unit, and a drop takes the hole within it where half a pitch is 4.8", () => {
  expect(mouseReach(1.4137)).toBeCloseTo(8.49, 1);
  expect(mouseReach(0)).toBe(12);
});

// P1652: the faint copy at a held part's old place has no caption.
test("a held part's caption leaves no copy at the old place", () => {
  const caption = { getAttribute: (name: string) => (name === "class" ? "caption" : null) } as unknown as Element;
  expect(oldPlace(caption)).toBeNull();
});

// P1665: a held part's label moves with it (it is one of the part's elements) and, like the caption, leaves no copy at the old place; its leader neither.
test("a held part's label and leader leave no copy at the old place", () => {
  for (const cls of ["label", "leader"]) {
    const el = { getAttribute: (name: string) => (name === "class" ? cls : null) } as unknown as Element;
    expect(oldPlace(el)).toBeNull();
  }
});

describe("the rest preview's marks (P1706)", () => {
  const preview = previewOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light.move-led-a.answer.json"), "utf8")))!; // LedRed5mm rank 1, R1 rank 4, joins 5 and 8 of ranks 3 and 2
  const flat = (marks: Mark[]): Mark[] => marks.flatMap((m) => [m, ...flat(m.children ?? [])]);
  test("the held part (rank 1) and its tag are left out, the fitted part and the joins stay", () => {
    const shown = withoutOwn(preview);
    expect(shown.parts.map((p) => p.id)).toEqual(["R1"]);
    expect(shown.joins.map((j) => j.step)).toEqual([5, 8]);
    expect(flat(marksOf(shown)).filter((m) => m.name === "text").map((m) => m.text)).not.toContain("moved");
  });
  test("a rank 1 join (a jumper's end moved) is left out too, by rank and not by kind", () => {
    const mine = { ...preview, parts: [], joins: [{ ...preview.joins[0], rank: 1 }, { ...preview.joins[1], rank: 3 }] };
    expect(withoutOwn(mine).joins.map((j) => j.rank)).toEqual([3]);
  });
  test("the rest marks are one group at 70%, under the halo, and teal faint is the view's to leave out", () => {
    const rest = marksOf(withoutOwn(preview));
    const [group] = dragMarks({ ...base, rest, halo: [[0, 0], [9, 9]] });
    expect([group.attrs.class, group.attrs.opacity, group.children]).toEqual(["rest", REST_OPACITY, rest]);
    expect(REST_OPACITY).toBe("0.7");
    expect(dragMarks({ ...base, rest: [] })).toEqual([]);
  });
  test("the waiting dot is a small ink circle at the pointer", () => {
    const [dot] = dragMarks({ ...base, dot: [12, 34] });
    expect([dot.attrs.class, dot.attrs.cx, dot.attrs.cy, dot.attrs.r, dot.attrs.fill]).toEqual(["wait-dot", "12", "34", "4", PREVIEW_INK]);
  });
  test("a refused hole is a dashed ink outline round the held part's box, 4 off it", () => {
    const [box] = dragMarks({ ...base, refused: [10, 20, 30, 40] });
    expect([box.attrs.class, box.attrs.x, box.attrs.y, box.attrs.width, box.attrs.height, box.attrs.stroke, box.attrs["stroke-dasharray"]]).toEqual(["refused-box", "6", "16", "38", "48", PREVIEW_INK, "4 3"]);
  });
  test("every one is in spark's SVG vocabulary", () => {
    const all = dragMarks({ ...base, rest: marksOf(withoutOwn(preview)), dot: [1, 1], refused: [0, 0, 5, 5] });
    for (const m of all) expect(unsafeIn(asNode(m))).toBe(false);
  });
});
