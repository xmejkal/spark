// The scene's picture in a page: the DOM half of the viewer. What a step shows is player.ts's.
import { collectFaces, type Face } from "./faces";
import { isShown, joinsAt, partsAt } from "./player";
import { type Join, type Part, type Scene, SceneError } from "./scene";
import { parseSvg } from "./safe_svg";

export interface Mounted {
  svg: SVGSVGElement;
  parts: Map<string, SVGElement[]>;
  joins: Map<number, SVGGElement[]>;
  faces: Map<string, Face>; // a perfboard's face groups by name, each with its own box; empty when the scene has none
  whole: string; // the SVG's own viewBox as mount set it: both faces
  order: Element[]; // the svg's children as mount left them (P1549): the veil puts them back before it raises a group
  faceOrder: Map<Element, Element[]>; // the same for each face group's children (P1631): a perfboard's groups are raised inside their face
}

// Each face group's children as mount left them (P1631), by the group: the veil puts them back before it raises a group inside a face.
export function faceOrderOf(svg: ParentNode): Map<Element, Element[]> {
  return new Map([...svg.querySelectorAll<SVGGElement>("g[data-face]")].map((g) => [g, Array.from(g.children)]));
}

// Parse the scene's SVG (never innerHTML), put it in root at the root's full width, and return its groups:
// each part's by its partId (data-part), each join's by data-step. A picture that unsafeIn refuses is not drawn, and the old one goes.
export function mount(root: HTMLElement, scene: Scene, unsafeWords = "The picture holds a script and is not drawn."): Mounted {
  if (scene.svg === null) throw new SceneError("The scene has no svg: show-layout gives it with --svg.");
  const parsed = parseSvg(scene.svg);
  if (parsed === "unparsed") throw new SceneError("The scene's svg does not parse.");
  if (parsed === "unsafe") {
    root.replaceChildren();
    throw new SceneError(unsafeWords);
  }
  const svg = document.importNode(parsed, true) as unknown as SVGSVGElement;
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
  return { svg, parts, joins, faces, whole: svg.getAttribute("viewBox") ?? "", order: Array.from(svg.children), faceOrder: faceOrderOf(svg) };
}

// The record of a part by its partId or of a join by its step, as Python wrote it; null when the scene has none. A part's name is
// its id (the PO, 2026-11-30); the words of a pick, that a person reads, are the part's own `words` (P1483, the PO, 2026-12-03).
export function nameAt(scene: Scene, target: string | number): Part | Join | null {
  if (typeof target === "string") return (scene.parts ?? []).find((p) => p.id === target) ?? null;
  return (scene.joins ?? []).find((j) => j.step === target) ?? null;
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
