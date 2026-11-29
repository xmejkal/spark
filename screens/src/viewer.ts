// The scene's picture in a page: the DOM half of the viewer. What a step shows is player.ts's.
import { joinsAt, partsAt } from "./player";
import { type Scene, SceneError } from "./scene";

export interface Mounted {
  svg: SVGSVGElement;
  parts: Map<string, SVGGElement>;
  joins: Map<number, SVGGElement[]>;
}

// Parse the scene's SVG (never innerHTML), put it in root at the root's full width, and return its groups:
// each part's by data-part, each join's by data-step.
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
  const parts = new Map<string, SVGGElement>();
  const joins = new Map<number, SVGGElement[]>();
  for (const g of svg.querySelectorAll<SVGGElement>("g[data-part]")) parts.set(g.dataset.part as string, g);
  for (const g of svg.querySelectorAll<SVGGElement>("g[data-step]")) {
    const n = Number(g.dataset.step);
    joins.set(n, [...(joins.get(n) ?? []), g]);
  }
  return { svg, parts, joins };
}

// Show what step n shows, and hide the rest.
export function show(mounted: Mounted, scene: Scene, n: number): void {
  const parts = new Set(partsAt(scene, n));
  const joins = new Set(joinsAt(scene, n));
  for (const [id, g] of mounted.parts) g.style.display = parts.has(id) ? "" : "none";
  for (const [step, groups] of mounted.joins) {
    for (const g of groups) g.style.display = joins.has(step) ? "" : "none";
  }
}
