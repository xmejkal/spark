// P1949: with `dim` false (the Whole board view) the veil group holds no rect: the rings, the raise and the order stay.
// The step veil (P1549): on a breadboard, a light layer over the picture that leaves open what the step is about, so the eye goes to the
// hole or the part that this step puts in. The data half (`veilMarks`) is pure and writes no sentence; the DOM half (`drawVeil`) builds it,
// raises the step's own part and wire groups above the veil (no mask, no clone, so svg_vocabulary.ts stays as it is), draws the hole rings
// above those, and takes no pointer. Each draw first puts the svg's children back in the order mount left them, so a raise never lasts.
import { asNode, build, type Mark } from "./preview_marks";
import { padsIn } from "./faces";
import { type Hole, SceneError, type Spotlight } from "./scene";
import type { Mounted } from "./viewer";
import { unsafeIn } from "./safe_svg";

// The artboard's look (ViewerBreadboardP1549): #0b0c0e at 0.25 over the picture, a ring of 5 px round each open hole (the PO's "Holes only").
export const VEIL = "#0B0C0E";
export const VEIL_OPACITY = "0.25";
export const HOLE_RADIUS = 5;
export const RING = "#0F766E";

export function veilMarks(spotlight: Spotlight, holes: Hole[], viewBox: string[], dim = true): { veil: Mark; rings: Mark } {
  const [x, y, width, height] = viewBox;
  const at = new Map(holes.map((hole) => [hole.name, hole.at]));
  const rings = spotlight.holes.flatMap((name): Mark[] => {
    const point = at.get(name);
    if (!point) return []; // a hole the scene does not hold is not guessed
    return [{ name: "circle", attrs: { cx: String(point[0]), cy: String(point[1]), r: String(HOLE_RADIUS), fill: "none", stroke: RING, "stroke-width": "1.5" } }];
  });
  const rect: Mark = { name: "rect", attrs: { x, y, width, height, rx: "4.3", fill: VEIL, "fill-opacity": VEIL_OPACITY } };
  return { veil: { name: "g", attrs: { class: "step-veil" }, children: dim ? [rect] : [] }, rings: { name: "g", attrs: { class: "step-rings" }, children: rings } };
}

// Draw (or clear, with a null spotlight) step n's veil over the mounted picture. The old veil and rings go first and the mount's order comes back,
// so Next and Back add no second veil and leave no raised group behind. A preview's marks group stays on top of all of it. The veil covers the whole
// view box: a veil sized to the plate cut a module that hangs past it (look checks 2 and 3). A perfboard has a place for each face (P1631): its veil is
// the face's own box, inside the face group, its raised groups stay in their face, and a ring stands where that face draws the pad (the back face is
// mirrored, so it names each pad; the front face's pad is the scene's point).
interface Place {
  root: Element;
  box: string[];
  order: Element[];
}

const STALE = ["step-veil", "step-rings"];

function placesOf(mounted: Mounted): Place[] {
  if (mounted.faces.size === 0) return [{ root: mounted.svg, box: mounted.whole.split(" "), order: mounted.order }];
  return [...mounted.faces.values()].map((face) => {
    const root = face.el as unknown as Element;
    return { root, box: face.box.split(" "), order: mounted.faceOrder.get(root) ?? [] };
  });
}

// The holes of the scene at the points that `root` draws them: its own named pads where it has any, else the scene's point.
function holesIn(root: Element, holes: Hole[]): Hole[] {
  const pads = padsIn(root);
  if (pads.length === 0) return holes;
  const at = new Map(pads.map((pad) => [pad.name, pad.at]));
  return holes.flatMap((hole) => (at.has(hole.name) ? [{ ...hole, at: at.get(hole.name)! }] : []));
}

export function drawVeil(mounted: Mounted, holes: Hole[] | null, spotlight: Spotlight | null, step: number, unsafeWords: string, dim = true): void {
  const svg = mounted.svg;
  const marks = Array.from(svg.children).find((c) => c.getAttribute("class") === "preview-marks") ?? null;
  const raised = spotlight ? [...spotlight.parts.flatMap((id) => mounted.parts.get(id) ?? []), ...(mounted.joins.get(step) ?? [])] : [];
  for (const place of placesOf(mounted)) {
    for (const old of Array.from(place.root.children)) if (STALE.includes(old.getAttribute("class") ?? "")) old.remove();
    const top: Element[] = [];
    if (spotlight) {
      const { veil, rings } = veilMarks(spotlight, mounted.faces.size > 0 ? holesIn(place.root, holes ?? []) : holes ?? [], place.box, dim);
      const made = [veil, rings].map((mark) => {
        if (unsafeIn(asNode(mark))) throw new SceneError(unsafeWords);
        const group = build(svg.ownerDocument, mark, unsafeWords);
        group.setAttribute("aria-hidden", "true"); // set after the check, as pointer-events: neither is in the vocabulary
        (group as unknown as SVGElement).style.pointerEvents = "none";
        return group;
      });
      top.push(made[0], ...raised.filter((g) => g.parentNode === place.root), made[1]);
    }
    for (const child of [...place.order, ...top]) place.root.insertBefore(child, place.root === svg ? marks : null);
  }
}
