import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { sceneOf } from "../src/scene";
import { asNode } from "../src/preview_marks";
import { padsIn } from "../src/faces";
import { drawVeil, HOLE_RADIUS, VEIL, VEIL_OPACITY, veilMarks } from "../src/step_veil";
import { veilAt } from "../src/player";
import { unsafeIn } from "../src/safe_svg";

const scene = sceneOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light.scene.json"), "utf8")));
const lit = (n: number) => veilAt(scene, n, false, 9)!;

test("the veil is one rect over the whole view box in the artboard's values, and the rings are a ring at each open hole", () => {
  const { veil, rings } = veilMarks(lit(5), scene.holes ?? [], ["-12.4", "-25.8", "672", "268.8"]);
  expect(veil.children![0].name).toBe("rect");
  expect(veil.children![0].attrs).toMatchObject({ fill: VEIL, "fill-opacity": VEIL_OPACITY, x: "-12.4", width: "672", rx: "4.3" });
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

test("P1949: with dim false the veil group holds no rect and the rings are the same", () => {
  const dimmed = veilMarks(lit(5), scene.holes ?? [], ["0", "0", "10", "10"]);
  const whole = veilMarks(lit(5), scene.holes ?? [], ["0", "0", "10", "10"], false);
  expect(whole.veil.children).toEqual([]);
  expect(whole.rings).toEqual(dimmed.rings);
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
  const mounted: any = { svg, order, faces: new Map(), faceOrder: new Map(), whole: "-12.4 -25.8 672 268.8", parts: new Map([["led", [led]]]), joins: new Map([[5, [wire]]]) };
  return { svg, mounted, order, ids: () => svg.children.map((c) => c.attrs.id ?? c.attrs.class ?? c.name) };
};
const jump = { holes: ["14t.a"], parts: [] as string[] };
const place = { holes: ["39b.f"], parts: ["led"] };

test("the veil, the raised groups and the rings stand before a preview's marks, the rings last", () => {
  const w = world();
  drawVeil(w.mounted, scene.holes, place, 3, "");
  expect(w.ids()).toEqual(["rect", "rect", "board", "pads", "wire", "step-veil", "led", "step-rings", "preview-marks"]);
  const veil = w.svg.children.find((c) => c.attrs.class === "step-veil")!;
  expect([veil.children[0].attrs.x, veil.attrs["aria-hidden"], veil.style.pointerEvents]).toEqual(["-12.4", "true", "none"]);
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

test("P1949: drawVeil with dim false draws no rect, keeps the rings and the raise, and a later dim draw brings the rect back", () => {
  const w = world();
  drawVeil(w.mounted, scene.holes, place, 3, "", false);
  const veil = w.svg.children.find((c) => c.attrs.class === "step-veil")!;
  expect(veil.children).toEqual([]);
  expect(w.ids()).toEqual(["rect", "rect", "board", "pads", "wire", "step-veil", "led", "step-rings", "preview-marks"]);
  expect(w.svg.children.find((c) => c.attrs.class === "step-rings")!.children.length).toBe(1);
  drawVeil(w.mounted, scene.holes, place, 3, "");
  expect(w.svg.children.find((c) => c.attrs.class === "step-veil")!.children.length).toBe(1);
});

// A perfboard: two face groups in the svg, each holding its body, its holes and its part and trail groups; the back face draws each pad where it
// is mirrored, and names it by `data-hole`. The scene's `at` is the front face's point only.
const faced = () => {
  const svg = el("svg");
  svg.ownerDocument = { createElementNS: (_: string, name: string) => el(name) };
  const group = (face: string, box: string, kids: El[]) => {
    const g = el("g", { "data-face": face, "data-box": box });
    g.dataset = { face, box };
    for (const k of [el("rect", { id: face + "-body" }), ...kids]) g.appendChild(k);
    svg.appendChild(g);
    return g;
  };
  const pad = (hole: string, cx: string) => Object.assign(el("circle", { "data-hole": hole, cx, cy: "7" }), { dataset: { hole } });
  const frontPart = el("g", { id: "front-led" }), frontTrail = el("g", { id: "front-trail" }), backTrail = el("g", { id: "back-trail" });
  const front = group("front", "-14 -24 100 90", [frontTrail, frontPart]);
  const back = group("back", "100 -24 100 90", [pad("a1", "190"), backTrail]);
  const select = (root: El, out: El[] = []): El[] => {
    for (const c of root.children) {
      if (c.name === "circle" && "data-hole" in c.attrs) out.push(c);
      select(c, out);
    }
    return out;
  };
  for (const g of [front, back]) (g as any).querySelectorAll = () => select(g);
  const marks = el("g", { class: "preview-marks" });
  svg.appendChild(marks);
  const faces = new Map([["front", { el: front, box: "-14 -24 100 90" }], ["back", { el: back, box: "100 -24 100 90" }]]);
  const mounted: any = {
    svg, order: [front, back], faces, whole: "-14 -24 214 90", faceOrder: new Map([[front, [...front.children]], [back, [...back.children]]]),
    parts: new Map([["led", [frontPart]]]), joins: new Map([[7, [frontTrail, backTrail]]]),
  };
  return { svg, front, back, mounted, ids: (g: El) => g.children.map((c) => c.attrs.id ?? c.attrs.class ?? c.name) };
};
const atBoth = [{ name: "a1", group: "a1", at: [5, 7] as [number, number], taken_by: null }];

test("padsIn reads each back-face circle's hole name and its own point", () => {
  const w = faced();
  expect(padsIn(w.back as any)).toEqual([{ name: "a1", at: [190, 7] }]);
});
test("a perfboard's step veils each face by its own box, raises the trail inside its own face and rings the pad where the back face draws it", () => {
  const w = faced();
  drawVeil(w.mounted, atBoth, { holes: ["a1"], parts: [] }, 7, "");
  expect(w.ids(w.front)).toEqual(["front-body", "front-led", "step-veil", "front-trail", "step-rings"]);
  expect(w.ids(w.back)).toEqual(["back-body", "circle", "step-veil", "back-trail", "step-rings"]);
  const rect = (g: El) => g.children.find((c) => c.attrs.class === "step-veil")!.children[0].attrs;
  expect([rect(w.front).x, rect(w.back).x, rect(w.back).width]).toEqual(["-14", "100", "100"]);
  const ring = (g: El) => g.children.find((c) => c.attrs.class === "step-rings")!.children[0].attrs;
  expect([[ring(w.front).cx, ring(w.front).cy], [ring(w.back).cx, ring(w.back).cy]]).toEqual([["5", "7"], ["190", "7"]]);
  expect(w.svg.children.map((c) => c.attrs.class ?? c.attrs["data-face"])).toEqual(["front", "back", "preview-marks"]);
});
test("on a perfboard Next then Back leaves each face's own order as the mount made it, and a second step adds no second veil", () => {
  const w = faced();
  drawVeil(w.mounted, atBoth, { holes: ["a1"], parts: [] }, 7, "");
  drawVeil(w.mounted, atBoth, { holes: ["a1"], parts: ["led"] }, 3, "");
  expect(w.ids(w.front)).toEqual(["front-body", "front-trail", "step-veil", "front-led", "step-rings"]);
  drawVeil(w.mounted, atBoth, null, 1, "");
  expect([w.ids(w.front), w.ids(w.back)]).toEqual([["front-body", "front-trail", "front-led"], ["back-body", "circle", "back-trail"]]);
});
test("P1949: a perfboard with dim false has no rect in either face and keeps its rings", () => {
  const w = faced();
  drawVeil(w.mounted, atBoth, { holes: ["a1"], parts: [] }, 7, "", false);
  for (const g of [w.front, w.back]) {
    expect(g.children.find((c) => c.attrs.class === "step-veil")!.children).toEqual([]);
    expect(g.children.find((c) => c.attrs.class === "step-rings")!.children.length).toBe(1);
  }
});
