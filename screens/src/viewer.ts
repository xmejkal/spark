// The scene's picture in a page: the DOM half of the viewer. What a step shows is player.ts's.
import { collectFaces, type Face } from "./faces";
import { isShown, joinsAt, partsAt } from "./player";
import { type Join, type Part, type Scene, SceneError } from "./scene";

export interface Mounted {
  svg: SVGSVGElement;
  parts: Map<string, SVGElement[]>;
  joins: Map<number, SVGGElement[]>;
  faces: Map<string, Face>; // a perfboard's face groups by name, each with its own box; empty when the scene has none
  whole: string; // the SVG's own viewBox as mount set it: both faces
}

// Parse the scene's SVG (never innerHTML), put it in root at the root's full width, and return its groups:
// each part's by its partId (data-part), each join's by data-step.
export function mount(root: HTMLElement, scene: Scene): Mounted {
  if (scene.svg === null) throw new SceneError("The scene has no svg: show-layout gives it with --svg.");
  const doc = new DOMParser().parseFromString(scene.svg, "image/svg+xml");
  if (doc.getElementsByTagName("parsererror").length > 0) throw new SceneError("The scene's svg does not parse.");
  const svg = document.importNode(doc.documentElement, true) as unknown as SVGSVGElement;
  if (!svg.hasAttribute("viewBox") && scene.view_box !== null) svg.setAttribute("viewBox", scene.view_box.join(" "));
  svg.setAttribute("width", "100%");
  svg.removeAttribute("height");
  svg.style.height = "auto";
  svg.style.display = "block";
  root.replaceChildren(svg);
  const parts = new Map<string, SVGElement[]>();
  const joins = new Map<number, SVGGElement[]>();
  for (const g of svg.querySelectorAll<SVGElement>("[data-part]")) {
    const id = g.dataset.part as string;
    parts.set(id, [...(parts.get(id) ?? []), g]);
  }
  for (const g of svg.querySelectorAll<SVGGElement>("g[data-step]")) {
    const n = Number(g.dataset.step);
    joins.set(n, [...(joins.get(n) ?? []), g]);
  }
  const faces = collectFaces(svg.querySelectorAll<SVGGElement>("g[data-face]"));
  return { svg, parts, joins, faces, whole: svg.getAttribute("viewBox") ?? "" };
}

// The record under the pointer, as Python wrote it: a part's by its partId, a join's by its step. The scene needs no human name (the PO,
// 2026-11-30): a part's name is its id, and its caption shows the human name. Null when the scene has none.
export function nameAt(scene: Scene, target: string | number): Part | Join | null {
  if (typeof target === "string") return (scene.parts ?? []).find((p) => p.id === target) ?? null;
  return (scene.joins ?? []).find((j) => j.step === target) ?? null;
}

// Call `named` with the record under the pointer, or null once it is over nothing. One listener, on the SVG; no
// keyboard focus in A1 (A3, the first host, adds it).
export function watch(mounted: Mounted, scene: Scene, named: (record: Part | Join | null) => void): void {
  mounted.svg.addEventListener("pointerover", (e) => {
    const from = e.target as Element;
    const part = from.closest<SVGElement>("[data-part]");
    const join = from.closest<SVGElement>("[data-step]");
    named(part ? nameAt(scene, part.dataset.part as string) : join ? nameAt(scene, Number(join.dataset.step)) : null);
  });
}

// Show what step n shows, and hide the rest: a pin dot by its pin's step, every other element of a part by the part's.
export function show(mounted: Mounted, scene: Scene, n: number): void {
  const parts = new Set(partsAt(scene, n));
  const joins = new Set(joinsAt(scene, n));
  for (const [id, groups] of mounted.parts) {
    for (const g of groups) g.style.display = isShown(scene, n, id, g.dataset.pin, parts) ? "" : "none";
  }
  for (const [step, groups] of mounted.joins) {
    for (const g of groups) g.style.display = joins.has(step) ? "" : "none";
  }
}
