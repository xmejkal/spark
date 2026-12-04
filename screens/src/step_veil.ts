// The step veil (P1549): on a breadboard, a light layer over the picture that leaves open what the step is about, so the eye goes to the
// hole or the part that this step puts in. The data half (`veilMarks`) is pure and writes no sentence; the DOM half (`drawVeil`) builds it,
// raises the step's own part and wire groups above the veil (no mask, no clone, so svg_vocabulary.ts stays as it is), draws the hole rings
// above those, and takes no pointer. Each draw first puts the svg's children back in the order mount left them, so a raise never lasts.
import type { Box } from "./envelope";
import { asNode, boxOfElement, build, type Mark } from "./preview_marks";
import { type Hole, SceneError, type Spotlight } from "./scene";
import { type Mounted, unsafeIn } from "./viewer";

// The artboard's look (ViewerBreadboardP1549): #0b0c0e at 0.25 over the plate, a ring of 5 px round each open hole (the PO's "Holes only").
export const VEIL = "#0B0C0E";
export const VEIL_OPACITY = "0.25";
export const HOLE_RADIUS = 5;
export const RING = "#0F766E";

// The board's plate, [x, y, width, height]: the picture's first rect with a rounded corner (the white ground has none), else the whole view box.
export function plateOf(order: ArrayLike<{ localName: string; getAttribute(name: string): string | null }>, whole: string): string[] {
  const plate = Array.from(order).find((e) => e.localName === "rect" && e.getAttribute("rx") !== null);
  return plate ? ["x", "y", "width", "height"].map((k) => plate.getAttribute(k) ?? "0") : whole.split(" ");
}

// The plate widened to take in `boxes`, the boxes of the parts shown (a module can hang past the plate's edge, and a veil that stops at the edge cuts it).
export function unionBox(plate: string[], boxes: Box[]): string[] {
  const [x, y, w, h] = plate.map(Number);
  const left = Math.min(x, ...boxes.map((b) => b[0]));
  const top = Math.min(y, ...boxes.map((b) => b[1]));
  const right = Math.max(x + w, ...boxes.map((b) => b[0] + b[2]));
  const bottom = Math.max(y + h, ...boxes.map((b) => b[1] + b[3]));
  return [left, top, right - left, bottom - top].map((n) => String(Math.round(n * 10) / 10));
}

export function veilMarks(spotlight: Spotlight, holes: Hole[], plate: string[]): { veil: Mark; rings: Mark } {
  const [x, y, width, height] = plate;
  const at = new Map(holes.map((hole) => [hole.name, hole.at]));
  const rings = spotlight.holes.flatMap((name): Mark[] => {
    const point = at.get(name);
    if (!point) return []; // a hole the scene does not hold is not guessed
    return [{ name: "circle", attrs: { cx: String(point[0]), cy: String(point[1]), r: String(HOLE_RADIUS), fill: "none", stroke: RING, "stroke-width": "1.5" } }];
  });
  const rect: Mark = { name: "rect", attrs: { x, y, width, height, rx: "4.3", fill: VEIL, "fill-opacity": VEIL_OPACITY } };
  return { veil: { name: "g", attrs: { class: "step-veil" }, children: [rect] }, rings: { name: "g", attrs: { class: "step-rings" }, children: rings } };
}

// Draw (or clear, with a null spotlight) step n's veil over the mounted picture. The old veil and rings go first and the mount's order comes back,
// so Next and Back add no second veil and leave no raised group behind. A preview's marks group stays on top of all of it. The veil covers the
// plate and the boxes of the parts shown, measured, so a part that hangs past the plate is not cut.
export function drawVeil(
  mounted: Mounted,
  holes: Hole[] | null,
  spotlight: Spotlight | null,
  step: number,
  unsafeWords: string,
  measure: (el: SVGElement) => Box | null = (el) => boxOfElement(mounted.svg, el as unknown as SVGGraphicsElement),
): void {
  const svg = mounted.svg;
  const kids = Array.from(svg.children);
  for (const old of kids) if (["step-veil", "step-rings"].includes(old.getAttribute("class") ?? "")) old.remove();
  const marks = kids.find((c) => c.getAttribute("class") === "preview-marks") ?? null;
  const top: Element[] = [];
  if (spotlight) {
    const shown = [...mounted.parts.values()].flat().filter((g) => g.style.display !== "none");
    const boxes = shown.map(measure).filter((b): b is Box => b !== null);
    const { veil, rings } = veilMarks(spotlight, holes ?? [], unionBox(plateOf(mounted.order, mounted.whole), boxes));
    const made = [veil, rings].map((mark) => {
      if (unsafeIn(asNode(mark))) throw new SceneError(unsafeWords);
      const group = build(svg.ownerDocument, mark, unsafeWords);
      group.setAttribute("aria-hidden", "true"); // set after the check, as pointer-events: neither is in the vocabulary
      (group as unknown as SVGElement).style.pointerEvents = "none";
      return group;
    });
    const raised = [...spotlight.parts.flatMap((id) => mounted.parts.get(id) ?? []), ...(mounted.joins.get(step) ?? [])].filter((g) => g.parentNode === svg);
    top.push(made[0], ...raised, made[1]);
  }
  for (const child of [...mounted.order, ...top]) svg.insertBefore(child, marks);
}
