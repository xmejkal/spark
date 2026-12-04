import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { sceneOf } from "../src/scene";
import { asNode } from "../src/preview_marks";
import { veilMarks, VEIL, VEIL_OPACITY, HOLE_RADIUS } from "../src/step_veil";
import { veilAt } from "../src/player";
import { unsafeIn } from "../src/viewer";

const scene = sceneOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light.scene.json"), "utf8")));
const marks = (n: number) => veilMarks(veilAt(scene, n, false, 9)!, scene.holes ?? [], scene.view_box!.join(" "));

test("the veil is one rect over the whole view box in the artboard's values and a ring at each open hole", () => {
  const [veil, ...rings] = marks(5).children!;
  expect(veil.name).toBe("rect");
  expect(veil.attrs).toMatchObject({ fill: VEIL, "fill-opacity": VEIL_OPACITY, width: String(scene.view_box![2]) });
  expect(rings.map((r) => [r.name, r.attrs.r])).toEqual([["circle", String(HOLE_RADIUS)], ["circle", String(HOLE_RADIUS)]]);
  const at = new Map(scene.holes!.map((h) => [h.name, h.at]));
  expect(rings.map((r) => [Number(r.attrs.cx), Number(r.attrs.cy)])).toEqual([at.get("14t.a"), at.get("45b.f")]);
});
test("a step's holes that the scene does not hold are left out, never guessed", () => {
  const group = veilMarks({ holes: ["nowhere"], parts: [] }, scene.holes ?? [], "0 0 10 10");
  expect(group.children!.length).toBe(1);
});
test("what the App builds stays inside spark's SVG vocabulary", () => {
  expect(unsafeIn(asNode(marks(2)))).toBe(false);
});
