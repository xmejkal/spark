// The step veil (P1549): on a breadboard, a light layer over the picture that leaves open what the step is about, so the eye goes to the
// hole or the part that this step puts in. The data half (`veilMarks`) is pure and writes no sentence; the DOM half (`drawVeil`) builds it
// in one group, raises the step's own part and wire groups above it (no mask and no clone, so svg_vocabulary.ts stays as it is) and takes no pointer.
import { asNode, build, type Mark } from "./preview_marks";
import { type Hole, SceneError, type Spotlight } from "./scene";
import { type Mounted, unsafeIn } from "./viewer";

// The artboard's look (ViewerBreadboardP1549): #0b0c0e at 0.25 over the board, a ring of 5 px round each open hole (the PO's "Holes only").
export const VEIL = "#0B0C0E";
export const VEIL_OPACITY = "0.25";
export const HOLE_RADIUS = 5;
export const RING = "#0F766E";

export function veilMarks(spotlight: Spotlight, holes: Hole[], viewBox: string): Mark {
  const [x, y, width, height] = viewBox.split(" ");
  const at = new Map(holes.map((hole) => [hole.name, hole.at]));
  const rings = spotlight.holes.flatMap((name): Mark[] => {
    const point = at.get(name);
    if (!point) return []; // a hole the scene does not hold is not guessed
    return [{ name: "circle", attrs: { cx: String(point[0]), cy: String(point[1]), r: String(HOLE_RADIUS), fill: "none", stroke: RING, "stroke-width": "1.5" } }];
  });
  const veil: Mark = { name: "rect", attrs: { x, y, width, height, rx: "4.3", fill: VEIL, "fill-opacity": VEIL_OPACITY } };
  return { name: "g", attrs: { class: "step-veil" }, children: [veil, ...rings] };
}

// Draw (or clear, with a null spotlight) step n's veil over the mounted picture. The old veil goes first, so Next never adds a second.
export function drawVeil(mounted: Mounted, holes: Hole[] | null, spotlight: Spotlight | null, step: number, unsafeWords: string): void {
  mounted.svg.querySelector(".step-veil")?.remove();
  if (!spotlight) return;
  const mark = veilMarks(spotlight, holes ?? [], mounted.whole);
  if (unsafeIn(asNode(mark))) throw new SceneError(unsafeWords);
  const group = build(mounted.svg.ownerDocument, mark, unsafeWords);
  group.setAttribute("aria-hidden", "true"); // set after the check, as pointer-events: neither is in the vocabulary
  (group as unknown as SVGElement).style.pointerEvents = "none";
  mounted.svg.appendChild(group);
  for (const id of spotlight.parts) for (const g of mounted.parts.get(id) ?? []) mounted.svg.appendChild(g);
  for (const g of mounted.joins.get(step) ?? []) mounted.svg.appendChild(g);
}
