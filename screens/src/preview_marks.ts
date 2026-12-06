// The marks of a move on the finished board (P1504, the PO's A and "on the finished board"): the old place faint and boxed, the new place
// tinted, a changed jumper in amber on a white casing, a word by each. The data half (`marksOf`) is pure: it turns Python's `preview` into
// plain marks, each with spark's own SVG vocabulary (svg_vocabulary.ts) and no sentence of its own; the tags are Python's. The DOM half
// (`drawMarks`) builds them in one group over the picture and refuses the whole group when anything in it is outside the vocabulary.
import type { Box, JoinMark, PartMark, Preview, Way } from "./envelope";
import { SceneError } from "./scene";
import { SVG_NAMESPACE } from "./svg_vocabulary";
import { type Node_, unsafeIn } from "./viewer";

// A mark: an SVG element's name and attributes, its text, the markup of a ghost (a part's own group, parsed by the DOM half) and its children.
export interface Mark {
  name: string;
  attrs: Record<string, string>;
  text?: string;
  markup?: string;
  children?: Mark[];
}

// The PO's look (the artboard ViewerBreadboardP1504): the old place #5B6270 at 35% and dashed, the new place teal #0F766E at 15%, a changed
// jumper #B45309 4 wide on a white casing (4.6 to 1 on white).
export const OLD = "#5B6270";
export const NEW = "#0F766E";
export const JUMPER = "#B45309";
export const INK = "#15181D";
export const GHOST_OPACITY = "0.35";
export const TINT = "0.15";
export const JUMPER_WIDTH = 4;
export const CASING_WIDTH = 7;
export const OLD_WAY_WIDTH = 1.5; // the old way is a trace of where the jumper was, as thin as the old part's dashed box
// A trail of a perfboard's back face (P1642, the PO's ViewerPerfboardGrab): the new way has a teal casing 0.98 pitch wide, so about 0.18 pitch shows on each
// side of the solder. The marks lie over the picture, so the solder is drawn again over the casing: its edge 0.625 pitch and its body 0.525 pitch, the
// colours of the back face's own solder (svg_perfboard.py). The old way is grey, dashed and at half.
export const TRAIL_CASING_PITCHES = 0.98;
export const TRAIL_EDGE = "#8E969E";
export const TRAIL_EDGE_PITCHES = 0.625;
export const TRAIL_BODY = "#C7CDD3";
export const TRAIL_BODY_PITCHES = 0.525;
export const TRAIL_OLD = "#8E969E";
export const TRAIL_OLD_PITCHES = 0.2; // as thin as the artboard's old way, which is dashed with butt ends so that its gaps stay open
// The sheet's own solder look (svg_perfboard.py): the light line over the body (a bridge's highlight moved up and left, a tinned wire's line), and a bead on each pad.
export const SOLDER_LIGHT = "#F4F6F8";
export const BRIDGE_LIGHT = { pitches: 0.15, opacity: "0.55", offset: [-0.06, -0.09] };
export const WIRE_LIGHT = { pitches: 0.12, opacity: "0.9" };
export const BEAD_PITCHES = 0.33;
export const BEAD_FILL = "url(#solder)"; // the radial gradient of the picture's own <defs>: a fragment of the same document
export const TRAIL_OLD_OPACITY = "0.5";

const num = (n: number): string => String(Math.round(n * 10) / 10);
const boxAttrs = (b: Box): Record<string, string> => ({ x: num(b[0]), y: num(b[1]), width: num(b[2]), height: num(b[3]), rx: "2" });
const pathOf = (way: Way): string => way.map(([x, y], i) => `${i === 0 ? "M" : "L"}${num(x)} ${num(y)}`).join(" ");

// A word by a mark, white-edged so it reads over the picture. Python's place (tag_at) when it gives one, else the mark's own; its size is Python's.
const tag = (text: string, at: [number, number] | undefined, own: [number, number], size: number): Mark => ({
  name: "text",
  text,
  attrs: { x: num((at ?? own)[0]), y: num((at ?? own)[1]), "font-size": String(size), "font-weight": "700", fill: INK, stroke: "#FFFFFF", "stroke-width": "3", "paint-order": "stroke", "text-anchor": "start" },
});

const line = (way: Way, attrs: Record<string, string>): Mark => ({
  name: "path",
  attrs: { d: pathOf(way), fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round", ...attrs },
});

// The boxes of the part's own drawing, measured by the DOM half: the old place from the ghost, the new place from the live part. A box that
// is not measured is Python's, round the part's holes, which is the fallback.
export type Measured = Map<string, { before?: Box; after?: Box }>;

function partMarks(part: PartMark, size: number, measured?: { before?: Box; after?: Box }): Mark[] {
  const out: Mark[] = [];
  const before = measured?.before ?? part.before_box;
  const after = measured?.after ?? part.after_box;
  if (before) {
    const old: Mark[] = [{ name: "rect", attrs: { ...boxAttrs(before), fill: "none", stroke: OLD, "stroke-width": "1.5", "stroke-dasharray": "4 3" } }];
    if (part.ghost) old.push({ name: "g", attrs: { class: "ghost", opacity: GHOST_OPACITY }, markup: part.ghost });
    out.push({ name: "g", attrs: { class: "old-place" }, children: old });
  }
  if (after) {
    out.push({ name: "rect", attrs: { ...boxAttrs(after), class: "new-place", fill: NEW, "fill-opacity": TINT, stroke: NEW, "stroke-width": "1.5" } });
    out.push(tag(part.tag, part.tag_at, [after[0], after[1] - 3], size));
  }
  return out;
}

// The point halfway along the middle of a way: where a jumper's tag stands.
function middle(way: Way): [number, number] {
  const i = Math.floor(way.length / 2);
  const [a, b] = way.length === 1 ? [way[0], way[0]] : [way[i - 1], way[i]];
  return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
}

// A trail has its own look, drawn at the pitch the preview names; a jumper (or a join that names no kind) keeps the amber one.
function joinMarks(join: JoinMark, size: number, pitch?: number): Mark[] {
  const trail = join.kind !== undefined && join.kind !== "jumper" && pitch !== undefined;
  const wide = (share: number): string => String(Math.round(share * (pitch ?? 0) * 100) / 100);
  const out: Mark[] = [];
  if (join.way_before && join.way_before.length > 1) {
    out.push(line(join.way_before, trail
      ? { class: "old-way", stroke: TRAIL_OLD, "stroke-width": wide(TRAIL_OLD_PITCHES), "stroke-linecap": "butt", "stroke-dasharray": "4 3", opacity: TRAIL_OLD_OPACITY }
      : { class: "old-way", stroke: OLD, "stroke-width": String(OLD_WAY_WIDTH), "stroke-dasharray": "4 3", opacity: GHOST_OPACITY }));
  }
  if (join.way_after && join.way_after.length > 1) {
    if (trail) {
      out.push(line(join.way_after, { class: "casing", stroke: NEW, "stroke-width": wide(TRAIL_CASING_PITCHES) }));
      out.push(line(join.way_after, { class: "edge", stroke: TRAIL_EDGE, "stroke-width": wide(TRAIL_EDGE_PITCHES) }));
      out.push(line(join.way_after, { class: "new-way", stroke: TRAIL_BODY, "stroke-width": wide(TRAIL_BODY_PITCHES) }));
      const bridge = join.kind === "bridge";
      const light = bridge ? BRIDGE_LIGHT : WIRE_LIGHT;
      const [dx, dy] = bridge ? BRIDGE_LIGHT.offset.map((share) => share * pitch!) : [0, 0];
      out.push(line(join.way_after.map(([x, y]) => [x + dx, y + dy] as [number, number]), { class: "light", stroke: SOLDER_LIGHT, "stroke-width": wide(light.pitches), opacity: light.opacity }));
      for (const [x, y] of join.way_after) out.push({ name: "circle", attrs: { cx: num(x), cy: num(y), r: wide(BEAD_PITCHES), fill: BEAD_FILL } });
    } else {
      out.push(line(join.way_after, { class: "casing", stroke: "#FFFFFF", "stroke-width": String(CASING_WIDTH) }));
      out.push(line(join.way_after, { class: "new-way", stroke: JUMPER, "stroke-width": String(JUMPER_WIDTH) }));
    }
    const [x, y] = middle(join.way_after);
    out.push(tag(join.tag, join.tag_at, [x + 4, y - 4], size));
  }
  return out;
}

// Every mark of a preview, bottom to top: the parts' old places and new places with their words, then the jumpers.
export function marksOf(preview: Preview, measured: Measured = new Map()): Mark[] {
  return [...preview.parts.flatMap((part) => partMarks(part, preview.tag_size, measured.get(part.id))), ...preview.joins.flatMap((join) => joinMarks(join, preview.tag_size, preview.pitch))];
}

// A mark as the plain node `unsafeIn` reads (a ghost's markup is the DOM half's to parse).
export function asNode(mark: Mark): Node_ {
  return {
    localName: mark.name,
    namespaceURI: SVG_NAMESPACE,
    attributes: Object.entries(mark.attrs).map(([name, value]) => ({ name, value })),
    children: (mark.children ?? []).map(asNode),
  };
}

export function build(doc: Document, mark: Mark, unsafeWords: string): Element {
  const el = doc.createElementNS(SVG_NAMESPACE, mark.name);
  for (const [name, value] of Object.entries(mark.attrs)) el.setAttribute(name, value);
  if (mark.text !== undefined) el.textContent = mark.text;
  if (mark.markup !== undefined) {
    const parsed = new DOMParser().parseFromString(`<svg xmlns="${SVG_NAMESPACE}">${mark.markup}</svg>`, "image/svg+xml");
    if (parsed.getElementsByTagName("parsererror").length > 0) throw new SceneError(unsafeWords);
    for (const child of Array.from(parsed.documentElement.children)) el.appendChild(doc.importNode(child, true));
  }
  for (const child of mark.children ?? []) el.appendChild(build(doc, child, unsafeWords));
  return el;
}

// The box of an element in the picture's own units, round its drawing (getBBox, taken through the element's own transform), padded a little
// so the box does not touch the drawing; null where the browser cannot measure it (not drawn, or no DOM).
export const BOX_PAD = 2;
export function boxOfElement(svg: SVGSVGElement, el: SVGGraphicsElement): Box | null {
  try {
    const own = el.getBBox();
    const to = svg.getScreenCTM();
    const from = el.getScreenCTM();
    if (!to || !from || (own.width === 0 && own.height === 0)) return null;
    const m = to.inverse().multiply(from);
    const corners = [[own.x, own.y], [own.x + own.width, own.y], [own.x, own.y + own.height], [own.x + own.width, own.y + own.height]]
      .map(([x, y]) => new DOMPoint(x, y).matrixTransform(m));
    const xs = corners.map((p) => p.x);
    const ys = corners.map((p) => p.y);
    const x = Math.min(...xs) - BOX_PAD;
    const y = Math.min(...ys) - BOX_PAD;
    return [x, y, Math.max(...xs) + BOX_PAD - x, Math.max(...ys) + BOX_PAD - y];
  } catch {
    return null;
  }
}

// The measured boxes of each changed part: the old place from its ghost (the ghost's markup is checked against the vocabulary before it is
// put in the page to be measured), the new place from the live part's own group (`parts`, the mounted picture's groups by part id).
function measure(svg: SVGSVGElement, preview: Preview, parts: Map<string, SVGElement[]>, unsafeWords: string): Measured {
  const doc = svg.ownerDocument;
  const out: Measured = new Map();
  for (const part of preview.parts) {
    const found: { before?: Box; after?: Box } = {};
    const live = (parts.get(part.id) ?? []).find((g) => g.classList.contains("part"));
    const after = live ? boxOfElement(svg, live as unknown as SVGGraphicsElement) : null;
    if (after) found.after = after;
    if (part.ghost) {
      const parsed = new DOMParser().parseFromString(`<svg xmlns="${SVG_NAMESPACE}">${part.ghost}</svg>`, "image/svg+xml");
      if (parsed.getElementsByTagName("parsererror").length > 0 || unsafeIn(parsed.documentElement as unknown as Node_)) throw new SceneError(unsafeWords);
      const probe = doc.createElementNS(SVG_NAMESPACE, "g") as SVGGElement;
      for (const child of Array.from(parsed.documentElement.children)) probe.appendChild(doc.importNode(child, true));
      svg.appendChild(probe);
      const before = boxOfElement(svg, probe);
      probe.remove();
      if (before) found.before = before;
    }
    out.set(part.id, found);
  }
  return out;
}

// Draw a preview's marks in one group over `svg` and return the group (it goes with the picture: a new picture mounts a new svg). The boxes
// are the parts' own drawings, measured (`parts` are the mounted picture's groups by part id), and Python's holes boxes where one cannot be.
// The group takes no pointer. A mark outside spark's SVG vocabulary refuses the whole group.
export function drawMarks(svg: SVGSVGElement, preview: Preview, unsafeWords: string, parts: Map<string, SVGElement[]> = new Map()): SVGGElement {
  const doc = svg.ownerDocument;
  const group = doc.createElementNS(SVG_NAMESPACE, "g") as SVGGElement;
  group.setAttribute("class", "preview-marks");
  for (const mark of marksOf(preview, measure(svg, preview, parts, unsafeWords))) group.appendChild(build(doc, mark, unsafeWords));
  if (unsafeIn(group as unknown as Node_)) throw new SceneError(unsafeWords);
  group.style.pointerEvents = "none"; // not an attribute of the vocabulary, so the style (set after the check, which refuses a `style`) carries it
  svg.appendChild(group);
  return group;
}
