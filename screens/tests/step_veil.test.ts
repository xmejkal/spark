import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { sceneOf } from "../src/scene";
import { asNode } from "../src/preview_marks";
import { drawVeil, HOLE_RADIUS, plateOf, VEIL, VEIL_OPACITY, veilMarks } from "../src/step_veil";
import { veilAt } from "../src/player";
import { unsafeIn } from "../src/viewer";

const scene = sceneOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light.scene.json"), "utf8")));
const lit = (n: number) => veilAt(scene, n, false, 9)!;

test("the veil is one rect over the plate in the artboard's values, and the rings are a ring at each open hole", () => {
  const { veil, rings } = veilMarks(lit(5), scene.holes ?? [], ["6.8", "-6.6", "633.6", "220.8"]);
  expect(veil.children![0].name).toBe("rect");
  expect(veil.children![0].attrs).toMatchObject({ fill: VEIL, "fill-opacity": VEIL_OPACITY, x: "6.8", width: "633.6", rx: "4.3" });
  expect(rings.children!.map((r) => [r.name, r.attrs.r])).toEqual([["circle", String(HOLE_RADIUS)], ["circle", String(HOLE_RADIUS)]]);
  const at = new Map(scene.holes!.map((h) => [h.name, h.at]));
  expect(rings.children!.map((r) => [Number(r.attrs.cx), Number(r.attrs.cy)])).toEqual([at.get("14t.a"), at.get("45b.f")]);
});
test("a step's holes that the scene does not hold are left out, never guessed", () => {
  expect(veilMarks({ holes: ["nowhere"], parts: [] }, scene.holes ?? [], ["0", "0", "10", "10"]).rings.children!.length).toBe(0);
});
test("what the App builds stays inside spark's SVG vocabulary", () => {
  const { veil, rings } = veilMarks(lit(2), scene.holes ?? [], ["0", "0", "10", "10"]);
  expect([unsafeIn(asNode(veil)), unsafeIn(asNode(rings))]).toEqual([false, false]);
});

// plain objects for the DOM half: an svg with children and insertBefore, and a document that makes elements
type El = { name: string; attrs: Record<string, string>; children: El[]; style: Record<string, string>; parent: El | null; [k: string]: any };
const el = (name: string, attrs: Record<string, string> = {}): El => {
  const e: El = {
    name, localName: name, attrs, children: [], style: {}, parent: null,
    getAttribute: (k: string) => e.attrs[k] ?? null, hasAttribute: (k: string) => k in e.attrs, setAttribute: (k: string, v: string) => void (e.attrs[k] = v),
    appendChild: (c: El) => e.insertBefore(c, null),
    insertBefore: (c: El, ref: El | null) => {
      c.parent?.children.splice(c.parent.children.indexOf(c), 1);
      e.children.splice(ref ? e.children.indexOf(ref) : e.children.length, 0, c);
      c.parent = e;
      c.parentNode = e;
      return c;
    },
    remove: () => void e.parent?.children.splice(e.parent.children.indexOf(e), 1),
  };
  return e;
};
const world = () => {
  const svg = el("svg");
  svg.ownerDocument = { createElementNS: (_: string, name: string) => el(name) };
  const plate = el("rect", { x: "6.8", y: "-6.6", width: "633.6", height: "220.8", rx: "4.3" });
  const [board, wire, led, pads] = ["board", "wire", "led", "pads"].map((id) => el("g", { id }));
  const marks = el("g", { class: "preview-marks" });
  for (const c of [el("rect", { width: "1" }), plate, board, led, pads, wire]) svg.appendChild(c);
  const order = [...svg.children];
  svg.appendChild(marks);
  const mounted: any = { svg, order, whole: "-12.4 -25.8 672 268.8", parts: new Map([["led", [led]]]), joins: new Map([[5, [wire]]]) };
  return { svg, mounted, order, ids: () => svg.children.map((c) => c.attrs.id ?? c.attrs.class ?? c.name) };
};
const jump = { holes: ["14t.a"], parts: [] as string[] };
const place = { holes: ["39b.f"], parts: ["led"] };

test("the plate is the first rect with a rx, else the whole view box", () => {
  const w = world();
  expect(plateOf(w.order as any, w.mounted.whole)).toEqual(["6.8", "-6.6", "633.6", "220.8"]);
  expect(plateOf([], "0 0 2 1")).toEqual(["0", "0", "2", "1"]);
});
test("the veil, the raised groups and the rings stand before a preview's marks, the rings last", () => {
  const w = world();
  drawVeil(w.mounted, scene.holes, place, 3, "");
  expect(w.ids()).toEqual(["rect", "rect", "board", "pads", "wire", "step-veil", "led", "step-rings", "preview-marks"]);
  const veil = w.svg.children.find((c) => c.attrs.class === "step-veil")!;
  expect([veil.children[0].attrs.x, veil.attrs["aria-hidden"], veil.style.pointerEvents]).toEqual(["6.8", "true", "none"]);
});
test("Next, Back, Next leaves the order as the first Next did, and a step with no veil restores the mount's order", () => {
  const w = world();
  drawVeil(w.mounted, scene.holes, place, 3, "");
  const first = w.ids();
  drawVeil(w.mounted, scene.holes, jump, 5, "");
  drawVeil(w.mounted, scene.holes, null, 1, "");
  expect(w.ids()).toEqual(["rect", "rect", "board", "led", "pads", "wire", "preview-marks"]);
  drawVeil(w.mounted, scene.holes, place, 3, "");
  expect(w.ids()).toEqual(first);
});
test("Next replaces the old veil and rings and adds no second", () => {
  const w = world();
  drawVeil(w.mounted, scene.holes, place, 3, "");
  drawVeil(w.mounted, scene.holes, jump, 5, "");
  expect(w.ids().filter((id) => id.startsWith("step-"))).toEqual(["step-veil", "step-rings"]);
  expect(w.ids().slice(-3)).toEqual(["wire", "step-rings", "preview-marks"]);
});
test("a part box that hangs past the plate's edge widens the veil, so nothing is cut (the e-paper module)", () => {
  const w = world();
  const hanging = [6, 200, 100, 60]; // below the plate's bottom edge (-6.6 + 220.8 = 214.2)
  w.mounted.parts.get("led")![0].style.display = "";
  drawVeil(w.mounted, scene.holes, place, 3, "", (g: any) => (g.attrs.id === "led" ? (hanging as any) : null));
  const rect = w.svg.children.find((c) => c.attrs.class === "step-veil")!.children[0].attrs;
  expect([rect.x, rect.y, rect.width, rect.height]).toEqual(["6", "-6.6", "634.4", "266.6"]);
});
test("a part that is hidden at this step is not measured", () => {
  const w = world();
  w.mounted.parts.get("led")![0].style.display = "none";
  drawVeil(w.mounted, scene.holes, jump, 5, "", () => [0, 0, 5000, 5000] as any);
  const rect = w.svg.children.find((c) => c.attrs.class === "step-veil")!.children[0].attrs;
  expect(rect.width).toBe("633.6");
});
