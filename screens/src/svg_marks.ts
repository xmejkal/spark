// Signs over a picture: plain data first, then built as safe SVG in one group that takes no pointer. An app gives its own signs to `safeGroup`; the
// outline and the numbered tag of a marked part are here (`tagParts`).
//
//   tagParts(svg, [{ part: "leaf", number: 1, by: "Claude", person: false }]);   // each group with that `data-part` gets its signs
import { type Node_, parseSvg, unsafeIn, UnsafeSvg } from "./safe_svg";
import { SVG_NAMESPACE } from "./svg_vocabulary";

export type Box = [number, number, number, number]; // left, top, width, height

// A sign: an SVG element's name and attributes, its text, a piece of markup (which the page parses and checks) and its children.
export interface Mark {
  name: string;
  attrs: Record<string, string>;
  text?: string;
  markup?: string;
  children?: Mark[];
}

// A sign as the plain node `unsafeIn` reads. Its markup is the page's to parse.
export function asNode(mark: Mark): Node_ {
  return {
    localName: mark.name,
    namespaceURI: SVG_NAMESPACE,
    attributes: Object.entries(mark.attrs).map(([name, value]) => ({ name, value })),
    children: (mark.children ?? []).map(asNode),
  };
}

export function build(doc: Document, mark: Mark, unsafeWords = "This sign is not safe to draw."): Element {
  const el = doc.createElementNS(SVG_NAMESPACE, mark.name);
  for (const [name, value] of Object.entries(mark.attrs)) el.setAttribute(name, value);
  if (mark.text !== undefined) el.textContent = mark.text;
  if (mark.markup !== undefined) {
    const parsed = parseSvg(`<svg xmlns="${SVG_NAMESPACE}">${mark.markup}</svg>`);
    if (typeof parsed === "string") throw new UnsafeSvg(unsafeWords); // nothing is imported
    for (const child of Array.from(parsed.children)) el.appendChild(doc.importNode(child, true));
  }
  for (const child of mark.children ?? []) el.appendChild(build(doc, child, unsafeWords));
  return el;
}

// The signs in one group, checked as the picture is: one that is outside the vocabulary refuses the whole group.
export function safeGroup(doc: Document, marks: Mark[], unsafeWords = "This sign is not safe to draw."): SVGGElement {
  const group = doc.createElementNS(SVG_NAMESPACE, "g") as SVGGElement;
  for (const mark of marks) group.appendChild(build(doc, mark, unsafeWords));
  if (unsafeIn(group as unknown as Node_)) throw new UnsafeSvg(unsafeWords);
  return group;
}

// A copy of an element of the picture that is no part and no picked thing to anything that looks for one, and no stop for the keys.
export function strippedCopy(el: Element): SVGElement {
  const copy = el.cloneNode(true) as SVGElement;
  for (const name of ["data-part", "data-pin", "data-step", "role", "tabindex", "aria-label", "aria-checked", "id"]) copy.removeAttribute(name);
  return copy;
}

// The box of an element in the units of `root` (the picture, or a group of it), round its drawing (getBBox, taken through the element's own transform), padded a little
// so the box does not touch the drawing; null where the browser cannot measure it (not drawn, or no DOM).
export const BOX_PAD = 2;
export function boxOfElement(root: SVGGraphicsElement, el: SVGGraphicsElement): Box | null {
  try {
    const own = el.getBBox();
    const to = root.getScreenCTM();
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

// The signs of one marked part: an outline round `box`, and a tag with the number of each mark, and with who made it when an AI did. A tag stands over its
// part, or under it when it would stand above `top`, and stays between `left` and `right`. It moves off the tags in `taken` where there is room above `bottom`, and joins them. The colours are the card's (`dr-` classes), and a dashed line is an AI's.
export function partMarks([x, y, width, height]: Box, marks: [number: number, by: string, person: boolean][], size: number, top = -Infinity, right = Infinity, left = -Infinity, taken: Box[] = [], bottom = Infinity): Mark[] {
  const text = marks.map(([number, by, person]) => (person ? String(number) : `${number} ${by} (AI)`)).join(", ");
  const tall = 1.5 * size, wide = 0.62 * size * [...text].length + size; // shortcut: letters are taken as 0.62 of their size wide; measure them when a name does not fit
  const from = Math.max(left, Math.min(x, right - wide));
  const covers = (at: number): boolean => taken.some(([tx, ty, tw, th]) => from < tx + tw && tx < from + wide && at < ty + th && ty < at + tall);
  const usual = y - tall < top ? y + height : y - tall;
  let at = usual, step = y - tall < top ? tall : -tall;
  while (covers(at)) {
    at += step; // a tag that would cover another one goes on up, and under its part when the top is reached
    if (at < top) [at, step] = [y + height, tall];
    if (at + tall > bottom) { at = usual; break; } // no room: it covers one, and stays in the picture
  }
  taken.push([from, at, wide, tall]);
  const n = (value: number): string => String(Math.round(value * 100) / 100);
  return [{
    name: "g", attrs: { class: marks.some(([, , person]) => person) ? "dr-mark" : "dr-mark ai" },
    children: [
      { name: "rect", attrs: { class: "dr-ring", x: n(x), y: n(y), width: n(width), height: n(height), rx: n(size / 2), fill: "none", "stroke-width": n(size / 5) } },
      { name: "rect", attrs: { class: "dr-tag", x: n(from), y: n(at), width: n(wide), height: n(tall), rx: n(size / 3), "stroke-width": n(size / 12) } },
      { name: "text", attrs: { class: "dr-word", x: n(from + size / 2), y: n(at + 1.08 * size), "font-size": n(size) }, text },
    ],
  }];
}

const TAG_PX = 12; // the letters of a tag on the screen, however large the picture is drawn

// Put the signs of `marks` over the parts of `root`, in place of those that were there. Call it when `root` is on the page: a part is measured there.
export function tagParts(root: SVGGraphicsElement, marks: readonly { part: string; number: number; by: string; person: boolean }[]): void {
  root.querySelector(":scope > .drawing-marks")?.remove();
  const scale = root.getScreenCTM?.()?.a, signs: Mark[] = [];
  if (!scale) return; // it is not drawn now
  const edge = (root as Partial<SVGSVGElement>).viewBox?.baseVal; // a group that an app moves has no edge of its own
  const taken: Box[] = [];
  for (const el of root.querySelectorAll<SVGGraphicsElement>("g[data-part]")) {
    const on = marks.filter((mark) => mark.part === el.dataset.part), box = on.length ? boxOfElement(root, el) : null;
    if (box) signs.push(...partMarks(box, on.map((mark) => [mark.number, mark.by, mark.person]), TAG_PX / scale, edge?.y, edge?.width ? edge.x + edge.width : undefined, edge?.width ? edge.x : undefined, taken, edge?.height ? edge.y + edge.height : undefined));
  }
  if (!signs.length) return;
  const group = safeGroup(root.ownerDocument, signs);
  group.setAttribute("class", "drawing-marks");
  group.setAttribute("aria-hidden", "true"); // the list of marks says it in words
  group.style.pointerEvents = "none";
  root.append(group);
}
