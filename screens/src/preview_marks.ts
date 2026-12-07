// The marks of a move on the finished board (P1504, the PO's A and "on the finished board"; the neutral ink look of P1705): the new place
// of the part in an ink outline (dashed for a part moved to fit) with corner ticks and an arrow from the old place, a changed jumper in its own color on a soft halo with a ring
// in that color on each end that moved, the old place and the old way faint, a small word by each. Each change's marks are one group, `change change-<i>`, by Python's `groups`. Their slow motion is the viewer page's CSS (shells/viewer.css),
// by the marks' classes: the marks carry no style and no animation. The data half (`marksOf`) is pure: it turns Python's `preview` into
// plain marks, each with spark's own SVG vocabulary (svg_vocabulary.ts) and no sentence of its own; the tags are Python's. The DOM half
// (`drawMarks`) builds them in one group over the picture and refuses the whole group when anything in it is outside the vocabulary.
import type { Box, JoinMark, PartMark, Preview, Way } from "./envelope";
import { SceneError } from "./scene";
import { SVG_NAMESPACE } from "./svg_vocabulary";
import { type Node_, unsafeIn } from "./safe_svg";

// A mark: an SVG element's name and attributes, its text, the markup of a ghost (a part's own group, parsed by the DOM half) and its children.
export interface Mark {
  name: string;
  attrs: Record<string, string>;
  text?: string;
  markup?: string;
  children?: Mark[];
}

// The PO's look (the artboard ViewerBreadboardP1705): the new place in ink, the old place at 30%, a changed jumper in its own color (`INK` when
// Python names none) over one halo stroke of that color, 8.8 wide at 25%, and its old way dashed 3 3 in that color at 35%. No teal on the board: a trail's casing is ink too.
export const INK = "#2B2B2B";
export const TAG_INK = INK;
export const PAPER = "#FBFAF7";
export const PAPER_EDGE = "#C9C3B6";
const PILL_PAD = 3;
export const WHITE = "#FFFFFF";
export const GHOST_OPACITY = "0.30";
export const OUTLINE = { off: 4, width: "1.5", dash: "4 3" }; // 4 off the body; the dash is a part moved to fit
export const RANK_OWN = 1; // Python's rank of the part or join the person moved (move_preview.OWN: a contract test pins both)
export const RANK_FITTED = 4; // Python's rank of a part spark moves to fit (move_preview.FITTED)
export const HALO = { width: "8.8", opacity: "0.25" };
export const WIRE_CASING_WIDTH = 4;
export const WIRE_WIDTH = 2.2;
export const END_DOT = { r: "3", ring: "0.8" };
export const OLD_WAY = { width: "1.1", opacity: "0.35", dash: "3 3" };
export const RING = { r: "6.5", width: "1.4" };
export const ARROW = { casing: "3.4", line: "1.2", head: 6, spread: 0.5, gap: 4 }; // the shaft stops `gap` before the tip; the head's two sides are `head` long, `spread` radians off the line
export const TICK = 5;
// A trail of a perfboard's back face (P1642, the PO's ViewerPerfboardGrab): the new way has an ink casing 0.98 pitch wide, so about 0.18 pitch shows on each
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

// The size of a tag's letters when an older preview names none: what Python writes today.
export const DEFAULT_TAG_SIZE = 7.2;
const tagSize = (preview: Preview): number => preview.tag_size ?? DEFAULT_TAG_SIZE;
const num = (n: number): string => String(Math.round(n * 10) / 10);
// The new place's outline stands OUTLINE.off from the part's box on each side.
const outline = (b: Box): Box => [b[0] - OUTLINE.off, b[1] - OUTLINE.off, b[2] + 2 * OUTLINE.off, b[3] + 2 * OUTLINE.off];
const pathOf = (way: Way): string => way.map(([x, y], i) => `${i === 0 ? "M" : "L"}${num(x)} ${num(y)}`).join(" ");

// A word by a mark, white-edged so it reads over the picture. Its place is Python's (tag_at, clear of the parts, labels, ways and other tags) and its size is Python's.
// ink on a paper pill, which fades in once (the page's CSS, by the class).
// The pill's size is Python's (`tag_extent`, the size of the words); a tag with none (an older preview) is the word alone.
const tag = (text: string, at: [number, number], size: number, box?: [number, number]): Mark => {
  const word: Mark = { name: "text", text, attrs: { x: num(at[0]), y: num(at[1]), "font-size": String(size), "font-weight": "600", fill: TAG_INK, "text-anchor": "start" } };
  if (!box) return { name: "g", attrs: { class: "tag" }, children: [word] };
  const [x, y, width, height] = [at[0] - PILL_PAD, at[1] - 0.75 * size - PILL_PAD / 2, box[0] + 2 * PILL_PAD, box[1] + PILL_PAD];
  return {
    name: "g",
    attrs: { class: "tag" },
    children: [{ name: "rect", attrs: { x: num(x), y: num(y), width: num(width), height: num(height), rx: num(height / 2), fill: PAPER, stroke: PAPER_EDGE, "stroke-width": "0.6" } }, word],
  };
};

const line = (way: Way, attrs: Record<string, string>): Mark => ({
  name: "path",
  attrs: { d: pathOf(way), fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round", ...attrs },
});

// The box of the part's own drawing, measured by the DOM half: the new place from the live part. A box that is not measured is Python's, round the
// part's holes, which is the fallback.
export type Measured = Map<string, { after?: Box }>;

// The arrow of a move (P1697): a white casing under an ink line that draws in once, and a head; the shaft stops before the tip so the head is not on it.
function arrowMarks(from: [number, number], tip: [number, number]): Mark[] {
  const angle = Math.atan2(tip[1] - from[1], tip[0] - from[0]);
  const back = (length: number, turn: number): [number, number] => [tip[0] - length * Math.cos(angle + turn), tip[1] - length * Math.sin(angle + turn)];
  const end = back(ARROW.gap, 0);
  const shaft = (stroke: string, width: string): Mark => ({
    name: "line",
    attrs: { x1: num(from[0]), y1: num(from[1]), x2: num(end[0]), y2: num(end[1]), stroke, "stroke-width": width, "stroke-linecap": "round", pathLength: "1", "stroke-dasharray": "1", class: "draw" },
  });
  const points = [tip, back(ARROW.head, -ARROW.spread), back(ARROW.head, ARROW.spread)].map(([x, y]) => `${num(x)},${num(y)}`).join(" ");
  return [{
    name: "g",
    attrs: { class: "move-arrow" },
    children: [
      shaft(WHITE, ARROW.casing),
      shaft(INK, ARROW.line),
      { name: "polygon", attrs: { points, class: "head", fill: WHITE, stroke: WHITE, "stroke-width": "2", "stroke-linejoin": "round" } },
      { name: "polygon", attrs: { points, class: "head", fill: INK } },
    ],
  }];
}

// The four corner ticks of the new place, each TICK long, on its outline.
const cornerTicks = (b: Box): string =>
  [[b[0], b[1], 1, 1], [b[0] + b[2], b[1], -1, 1], [b[0], b[1] + b[3], 1, -1], [b[0] + b[2], b[1] + b[3], -1, -1]]
    .map(([x, y, sx, sy]) => `M${num(x + TICK * sx)} ${num(y)} L${num(x)} ${num(y)} L${num(x)} ${num(y + TICK * sy)}`).join(" ");

function partMarks(part: PartMark, size: number, measured?: { after?: Box }): Mark[] {
  const out: Mark[] = [];
  const after = measured?.after ?? part.after_box;
  // the ghost sits in an animated group of its own, so the pulse multiplies its 30% and does not replace it
  if (part.before_box && part.ghost) out.push({ name: "g", attrs: { class: "before" }, children: [{ name: "g", attrs: { class: "ghost", opacity: GHOST_OPACITY }, markup: part.ghost }] });
  else if (part.before_box) { // a part too wide for a ghost (Python's null): its old place is an outline only
    const [x, y, width, height] = outline(part.before_box);
    out.push({ name: "rect", attrs: { x: num(x), y: num(y), width: num(width), height: num(height), rx: "5", class: "before old-box", fill: "none", stroke: INK, "stroke-opacity": GHOST_OPACITY, "stroke-width": OUTLINE.width, "stroke-dasharray": OLD_WAY.dash } });
  }
  if (part.arrow) out.push(...arrowMarks(part.arrow[0], part.arrow[1]));
  if (after) {
    const [x, y, width, height] = outline(after);
    out.push({ name: "rect", attrs: { x: num(x), y: num(y), width: num(width), height: num(height), rx: "5", class: "new-place now", fill: "none", stroke: INK, "stroke-width": OUTLINE.width, ...(part.rank === RANK_FITTED ? { "stroke-dasharray": OUTLINE.dash } : {}) } });
    out.push({ name: "path", attrs: { d: cornerTicks(outline(after)), class: "corners", fill: "none", stroke: INK, "stroke-width": "1.6", "stroke-linecap": "round", "stroke-linejoin": "round" } });
    if (part.tag_at) out.push(tag(part.subject ?? part.tag, part.tag_at, size, part.tag_extent));
  }
  return out;
}

// A trail has its own look, drawn at the pitch the preview names; a jumper (or a join that names no kind) is drawn in its wire's own color.
function joinMarks(join: JoinMark, size: number, pitch?: number, wire?: string): Mark[] {
  const trail = join.kind !== undefined && join.kind !== "jumper" && pitch !== undefined;
  const wide = (share: number): string => String(Math.round(share * (pitch ?? 0) * 100) / 100);
  const color = join.color ?? INK;
  const out: Mark[] = [];
  if (join.way_before && join.way_before.length > 1) {
    out.push(line(join.way_before, trail
      ? { class: "old-way", stroke: TRAIL_OLD, "stroke-width": wide(TRAIL_OLD_PITCHES), "stroke-linecap": "butt", "stroke-dasharray": "4 3", opacity: TRAIL_OLD_OPACITY }
      : { class: "old-way before", stroke: color, "stroke-width": OLD_WAY.width, "stroke-dasharray": OLD_WAY.dash, "stroke-opacity": OLD_WAY.opacity }));
  }
  if (join.way_after && join.way_after.length > 1) {
    if (trail) {
      out.push(line(join.way_after, { class: "casing", stroke: INK, "stroke-width": wide(TRAIL_CASING_PITCHES) }));
      out.push(line(join.way_after, { class: "edge", stroke: TRAIL_EDGE, "stroke-width": wide(TRAIL_EDGE_PITCHES) }));
      out.push(line(join.way_after, { class: "new-way", stroke: TRAIL_BODY, "stroke-width": wide(TRAIL_BODY_PITCHES) }));
      const bridge = join.kind === "bridge";
      const light = bridge ? BRIDGE_LIGHT : WIRE_LIGHT;
      const [dx, dy] = bridge ? BRIDGE_LIGHT.offset.map((share) => share * pitch!) : [0, 0];
      out.push(line(join.way_after.map(([x, y]) => [x + dx, y + dy] as [number, number]), { class: "light", stroke: SOLDER_LIGHT, "stroke-width": wide(light.pitches), opacity: light.opacity }));
      for (const [x, y] of join.way_after) out.push({ name: "circle", attrs: { cx: num(x), cy: num(y), r: wide(BEAD_PITCHES), fill: BEAD_FILL } });
    } else {
      out.push(line(join.way_after, { class: "halo", stroke: color, "stroke-width": HALO.width, "stroke-opacity": HALO.opacity }));
      const ends = [join.way_after[0], join.way_after[join.way_after.length - 1]];
      if (wire !== undefined) {
        out.push({ name: "g", attrs: { class: "wire-again" }, markup: wire }); // the picture's own wire group, its pill too, drawn again over the halo
      } else {
        out.push(line(join.way_after, { class: "casing", stroke: WHITE, "stroke-width": String(WIRE_CASING_WIDTH) }));
        out.push(line(join.way_after, { class: "new-way", stroke: color, "stroke-width": String(WIRE_WIDTH) }));
        for (const [x, y] of ends) out.push({ name: "circle", attrs: { cx: num(x), cy: num(y), r: END_DOT.r, fill: color, stroke: WHITE, "stroke-width": END_DOT.ring } });
      }
      ends.forEach(([x, y], at) => {
        if (join.moved?.[at]) out.push({ name: "circle", attrs: { cx: num(x), cy: num(y), r: RING.r, class: "changed-end", fill: "none", stroke: color, "stroke-width": RING.width } });
      });
    }
    if (join.tag_at) out.push(tag(join.subject ?? join.tag, join.tag_at, size, join.tag_extent));
  }
  return out;
}

// Every mark of a preview, bottom to top: the parts' old places and new places with their words, then the jumpers.
// `wires` is the markup of the picture's own wire group by step (the DOM half's), which a jumper is drawn again with; a jumper with none is drawn from its color.
// Each change's marks are one group `change change-<i>`, <i> its place in Python's `groups` (the change list's order); a preview with no `groups` has no wrappers.
export function marksOf(preview: Preview, measured: Measured = new Map(), wires: Map<number, string> = new Map()): Mark[] {
  const place = new Map<string, number>();
  (preview.groups ?? []).flatMap((g) => g.members).forEach((m, i) => place.set("part" in m ? m.part : `#${m.step}`, i));
  const wrap = (key: string, marks: Mark[]): Mark[] => (place.has(key) && marks.length > 0 ? [{ name: "g", attrs: { class: `change change-${place.get(key)}` }, children: marks }] : marks);
  return [
    ...preview.parts.flatMap((part) => wrap(part.id, partMarks(part, tagSize(preview), measured.get(part.id)))),
    ...preview.joins.flatMap((join) => wrap(`#${join.step}`, joinMarks(join, tagSize(preview), preview.pitch, wires.get(join.step)))),
  ];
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

// The measured box of each changed part's new place: the live part's own group (`parts`, the mounted picture's groups by part id). The old place
// is drawn as the part's own ghost, with no box of its own, and its arrow is Python's (P1697).
function measure(preview: Preview, svg: SVGSVGElement, parts: Map<string, SVGElement[]>): Measured {
  const out: Measured = new Map();
  for (const part of preview.parts) {
    const live = (parts.get(part.id) ?? []).find((g) => g.classList.contains("part"));
    const after = live ? boxOfElement(svg, live as unknown as SVGGraphicsElement) : null;
    out.set(part.id, after ? { after } : {});
  }
  return out;
}

// A copy of an element of the picture that is no part, pin, step or picked thing to anything that looks for one (the picker, the veil), and no stop for the keys.
// The one clone-and-strip of a held part's faint old place (`oldPlace`) and of a changed wire drawn again (`wiresOf`).
export function strippedCopy(el: Element): SVGElement {
  const copy = el.cloneNode(true) as SVGElement;
  for (const name of ["data-part", "data-pin", "data-step", "role", "tabindex", "aria-label", "aria-checked", "id"]) copy.removeAttribute(name);
  return copy;
}

// The picture's own wire group of each changed join (`g.wire` with its `data-step`, its pill too) as markup of a stripped copy, so no step reaches it; a join the
// picture holds no group of has none, and its marks draw it from its color.
export function wiresOf(svg: SVGSVGElement, preview: Preview, serialize: (el: Element) => string = (el) => new XMLSerializer().serializeToString(el)): Map<number, string> {
  const out = new Map<number, string>();
  for (const join of preview.joins) {
    const own = svg.querySelector(`g.wire[data-step="${join.step}"]`);
    if (own) out.set(join.step, serialize(strippedCopy(own)));
  }
  return out;
}

// The marks built once into one group, and the built elements checked (a ghost's or a wire's markup too), as the picture is: a mark outside spark's
// vocabulary refuses the whole group with `unsafeWords`. The one build of `drawMarks` and of the drag's overlay.
export function safeGroup(doc: Document, marks: Mark[], unsafeWords: string): SVGGElement {
  const group = doc.createElementNS(SVG_NAMESPACE, "g") as SVGGElement;
  for (const mark of marks) group.appendChild(build(doc, mark, unsafeWords));
  if (unsafeIn(group as unknown as Node_)) throw new SceneError(unsafeWords);
  return group;
}

// Draw a preview's marks in one group over `svg` and return the group (it goes with the picture: a new picture mounts a new svg). The boxes
// are the parts' own drawings, measured (`parts` are the mounted picture's groups by part id), and Python's holes boxes where one cannot be.
// The group takes no pointer. A mark outside spark's SVG vocabulary refuses the whole group.
export function drawMarks(svg: SVGSVGElement, preview: Preview, unsafeWords: string, parts: Map<string, SVGElement[]> = new Map()): SVGGElement {
  const group = safeGroup(svg.ownerDocument, marksOf(preview, measure(preview, svg, parts), wiresOf(svg, preview)), unsafeWords);
  group.setAttribute("class", "preview-marks");
  group.style.pointerEvents = "none"; // not an attribute of the vocabulary, so the style (set after the check, which refuses a `style`) carries it
  svg.appendChild(group);
  return group;
}
