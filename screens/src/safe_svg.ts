// The one check of a picture's SVG (P1689, moved out of viewer.ts): spark's own vocabulary only, so the board's viewer and the
// needs page both draw a picture the same safe way. `unsafeIn` is pure and tested in bun; `parseSvg` is its DOM step, checked in Chrome.
import { ATTRIBUTES, ELEMENTS, HREFS, isSafeHref, NAMESPACE_ATTRIBUTES, SVG_NAMESPACE } from "./svg_vocabulary";

// What unsafeIn reads of an element: tests pass plain objects.
export interface Node_ {
  localName: string;
  namespaceURI: string | null;
  attributes: ArrayLike<{ name: string; value: string }>;
  children: ArrayLike<Node_>;
}

// A value that runs code or loads a file by itself: javascript: after the spaces and control characters a browser drops, or a CSS url()
// that is not a link to a gradient inside the picture.
const runsCode = (value: string): boolean => {
  const bare = value.replace(/[\u0000- ]/g, "").toLowerCase();
  return value.includes("\\") || bare.startsWith("javascript:") || /url\((?!#)/.test(bare);
};

// Whether a picture is not spark's own SVG vocabulary (svg_vocabulary.ts): every element must be an SVG-namespace element of the list,
// every attribute one of the list (so no handler and no animation), no value may run code, and a link may only point inside the picture or
// hold an embedded png, jpeg or gif. Anything else refuses the whole picture; the App holds the host's channel (the PO's D2 on #2139).
export function unsafeIn(node: Node_): boolean {
  if (node.namespaceURI !== SVG_NAMESPACE || !ELEMENTS.includes(node.localName)) return true;
  for (const { name, value } of Array.from(node.attributes)) {
    const key = name.toLowerCase();
    if (runsCode(value)) return true;
    if (Object.hasOwn(NAMESPACE_ATTRIBUTES, key)) {
      if (NAMESPACE_ATTRIBUTES[key] !== value) return true;
    } else if (HREFS.includes(key)) {
      if (!isSafeHref(value)) return true;
    } else if (!ATTRIBUTES.includes(key)) return true;
  }
  return Array.from(node.children).some(unsafeIn);
}

// The DOM step: parse the text (never innerHTML) and check it. "unparsed" for a text that is no XML, "unsafe" for a picture that unsafeIn
// refuses, else the svg element, still in the parsing document (import it before it is put in the page).
export function parseSvg(text: string): Element | "unparsed" | "unsafe" {
  const doc = new DOMParser().parseFromString(text, "image/svg+xml");
  if (doc.getElementsByTagName("parsererror").length > 0) return "unparsed";
  return unsafeIn(doc.documentElement as unknown as Node_) ? "unsafe" : doc.documentElement;
}
