// P1668: the move preview's word tags keep clear of every part's picture and of the board's own letters, numbers and rail signs, on the breadboard (the perfboard's answer places one tag: each fixture has its own least, R4).
// Python places each tag (`tag_at`); this reads the picture of the same answer (no DOM): a part's box from its group's transform, a mark from its `<text>` of one or two characters.
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { previewOf } from "../src/move_envelope";

type B = [number, number, number, number]; // left, top, right, bottom
const answer = (name: string): any => JSON.parse(readFileSync(join(import.meta.dir, "fixtures", name), "utf8"));
const meets = (a: B, b: B): boolean => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];

// A part group `translate(x y) rotate(a cx cy)`: its box is 2cx by 2cy about the centre (x+cx, y+cy), turned a quarter when a is 90 or 270.
const partBoxes = (svg: string): Map<string, B> =>
  new Map([...svg.matchAll(/<g transform="translate\(([-\d.]+) ([-\d.]+)\) rotate\(([-\d.]+) ([-\d.]+) ([-\d.]+)\)" class="part" data-part="([^"]+)"/g)].map((m) => {
    const [x, y, a, cx, cy] = m.slice(1, 6).map(Number);
    const [w, h] = Math.abs(a) % 180 === 90 ? [cy, cx] : [cx, cy];
    return [m[6], [x + cx - w, y + cy - h, x + cx + w, y + cy + h] as B];
  }));
// A mark: a letter, a number or a sign (the part labels and captions are longer, or carry a class, and a pad label of a part carries a transform: pad labels are not this card), at its font size (6 on the perfboard, whose group holds it).
const markBoxes = (svg: string): B[] =>
  [...svg.matchAll(/<text x="([-\d.]+)" y="([-\d.]+)"([^>]*)>([^<]{1,2})<\/text>/g)].filter((m) => !m[3].includes("class=") && !m[3].includes("transform=")).map((m) => {
    const size = Number(/font-size="([\d.]+)"/.exec(m[3])?.[1] ?? 6);
    const x = Number(m[1]), y = Number(m[2]), wide = 0.3 * size * m[4].length;
    return [x - wide, y - 0.75 * size, x + wide, y + 0.25 * size] as B;
  });
// Python's tag box: its size and width as PreviewTags measures them (0.62 of the size a character, 3 px of halo; the letters reach 0.75 above the baseline and 0.25 below).
const tagBoxes = (data: any): [string, B][] => {
  const p = previewOf({ op: "edit-layout", data })!;
  const size = p.tag_size!;
  return [...p.parts, ...p.joins].filter((m) => m.tag_at).map((m) => [m.subject!, [m.tag_at![0], m.tag_at![1] - 0.75 * size, m.tag_at![0] + 0.62 * size * m.subject!.length + 3, m.tag_at![1] + 0.25 * size] as B]);
};

// Each fixture with the least number of tags it must hold and the parts its picture must hold: a fixture is never dropped for having few (R4: the perfboard places one tag, the breadboard's moves two or more).
const FIXTURES: [string, number, string[]][] = [
  ["button-light.move-led-a-20b.answer.json", 2, ["LedRed5mm", "R1"]],
  ["button-light.move-led-a.answer.json", 2, ["LedRed5mm", "R1"]],
  ["button-light.perfboard.through-e9.answer.json", 1, []],
];

describe("the preview's tags keep clear of the pictures and the board's marks", () => {
  for (const [name, least, held] of FIXTURES) {
    test(`${name}: at least ${least} tag(s), none meets a part's picture or a letter, a number or a sign`, () => {
      const data = answer(name).data;
      const boxes = partBoxes(data.scene.svg);
      const marks = markBoxes(data.scene.svg);
      const tags = tagBoxes(data);
      expect(tags.length).toBeGreaterThanOrEqual(least);
      for (const part of held) expect(boxes.has(part)).toBe(true);
      for (const [word, tag] of tags) {
        for (const [id, box] of boxes) expect([word, id, meets(tag, box)]).toEqual([word, id, false]);
        expect([word, marks.filter((m) => meets(tag, m))]).toEqual([word, []]);
      }
    });
  }
});
