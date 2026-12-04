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
export const OLD_WAY_WIDTH = 2.5; // the old way is a trace of where the jumper was, thinner than the one that stands

const num = (n: number): string => String(Math.round(n * 10) / 10);
const boxAttrs = (b: Box): Record<string, string> => ({ x: num(b[0]), y: num(b[1]), width: num(b[2]), height: num(b[3]), rx: "2" });
const pathOf = (way: Way): string => way.map(([x, y], i) => `${i === 0 ? "M" : "L"}${num(x)} ${num(y)}`).join(" ");

// A word by a mark, white-edged so it reads over the picture.
const tag = (text: string, x: number, y: number): Mark => ({
  name: "text",
  text,
  attrs: { x: num(x), y: num(y), "font-size": "9", "font-weight": "700", fill: INK, stroke: "#FFFFFF", "stroke-width": "3", "paint-order": "stroke", "text-anchor": "start" },
});

const line = (way: Way, attrs: Record<string, string>): Mark => ({
  name: "path",
  attrs: { d: pathOf(way), fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round", ...attrs },
});

function partMarks(part: PartMark): Mark[] {
  const out: Mark[] = [];
  if (part.before_box) {
    const old: Mark[] = [{ name: "rect", attrs: { ...boxAttrs(part.before_box), fill: "none", stroke: OLD, "stroke-width": "1.5", "stroke-dasharray": "4 3" } }];
    if (part.ghost) old.push({ name: "g", attrs: { class: "ghost", opacity: GHOST_OPACITY }, markup: part.ghost });
    out.push({ name: "g", attrs: { class: "old-place" }, children: old });
  }
  if (part.after_box) {
    out.push({ name: "rect", attrs: { ...boxAttrs(part.after_box), class: "new-place", fill: NEW, "fill-opacity": TINT, stroke: NEW, "stroke-width": "1.5" } });
    out.push(tag(part.tag, part.after_box[0], part.after_box[1] - 3));
  }
  return out;
}

// The point halfway along the middle of a way: where a jumper's tag stands.
function middle(way: Way): [number, number] {
  const i = Math.floor(way.length / 2);
  const [a, b] = way.length === 1 ? [way[0], way[0]] : [way[i - 1], way[i]];
  return [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
}

function joinMarks(join: JoinMark): Mark[] {
  const out: Mark[] = [];
  if (join.way_before && join.way_before.length > 1) {
    out.push(line(join.way_before, { class: "old-way", stroke: OLD, "stroke-width": String(OLD_WAY_WIDTH), "stroke-dasharray": "4 3", opacity: GHOST_OPACITY }));
  }
  if (join.way_after && join.way_after.length > 1) {
    out.push(line(join.way_after, { class: "casing", stroke: "#FFFFFF", "stroke-width": String(CASING_WIDTH) }));
    out.push(line(join.way_after, { class: "new-way", stroke: JUMPER, "stroke-width": String(JUMPER_WIDTH) }));
    const [x, y] = middle(join.way_after);
    out.push(tag(join.tag, x + 4, y - 4));
  }
  return out;
}

// Every mark of a preview, bottom to top: the parts' old places and new places with their words, then the jumpers.
export function marksOf(preview: Preview): Mark[] {
  return [...preview.parts.flatMap(partMarks), ...preview.joins.flatMap(joinMarks)];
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

function build(doc: Document, mark: Mark, unsafeWords: string): Element {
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

// Draw a preview's marks in one group over `svg` and return the group (it goes with the picture: a new picture mounts a new svg). The group
// takes no pointer. A mark outside spark's SVG vocabulary refuses the whole group.
export function drawMarks(svg: SVGSVGElement, preview: Preview, unsafeWords: string): SVGGElement {
  const doc = svg.ownerDocument;
  const group = doc.createElementNS(SVG_NAMESPACE, "g") as SVGGElement;
  group.setAttribute("class", "preview-marks");
  for (const mark of marksOf(preview)) group.appendChild(build(doc, mark, unsafeWords));
  if (unsafeIn(group as unknown as Node_)) throw new SceneError(unsafeWords);
  group.style.pointerEvents = "none"; // not an attribute of the vocabulary, so the style (set after the check, which refuses a `style`) carries it
  svg.appendChild(group);
  return group;
}
