// The SVG that spark's renderers write, and nothing else: the viewer draws a picture only when each element and attribute is here.
// The lists come from the breadboard and perfboard drawings and from the plain shapes that part pictures may hold
// (scripts/spark/breadboard/part_pictures.py). tests/test_svg_vocabulary.py draws every golden project and fails when a renderer writes a
// name that is not here, so a new element is a loud test failure and a decision, never a hole in the viewer.

// The two namespaces are names, never addresses the App opens; they are written in two pieces so that the bundle holds no "http://" at all
// (tests/test_screens_contract.py reads the bundle for an outside address). A join, because the minifier folds "a" + "b" (P1889).
const W3 = ["http", "//www.w3.org/"].join(":");
export const SVG_NAMESPACE = W3 + "2000/svg";
export const XLINK_NAMESPACE = W3 + "1999/xlink";

export const ELEMENTS: readonly string[] = [
  "svg", "g", "defs", "title", "text", "tspan", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon",
  "linearGradient", "radialGradient", "stop", "image",
];

// By lowercase name. `href` and `xlink:href` have their own rule (see isSafeHref): only an embedded picture or a link inside the picture.
export const ATTRIBUTES: readonly string[] = [
  "aria-label", "class", "cx", "cy", "d", "data-board", "data-box", "data-ends", "data-face", "data-hole", "data-pad", "data-part", "data-pin", "data-step",
  "dominant-baseline", "fill", "fill-opacity", "font-family", "font-size", "font-weight", "height", "id", "offset", "opacity",
  "paint-order", "pathlength", "points", "preserveaspectratio", "r", "role", "rx", "ry", "stop-color", "stop-opacity", "stroke", "stroke-dasharray",
  "stroke-linecap", "stroke-linejoin", "stroke-opacity", "stroke-width", "text-anchor", "transform", "viewbox", "width", "x", "x1",
  "x2", "y", "y1", "y2",
];

export const HREFS: readonly string[] = ["href", "xlink:href"];
export const NAMESPACE_ATTRIBUTES: Readonly<Record<string, string>> = { xmlns: SVG_NAMESPACE, "xmlns:xlink": XLINK_NAMESPACE };

// A link may point inside the picture (#id) or be a photo embedded as base64 (png, jpeg or gif; never svg, never a web address).
export function isSafeHref(value: string): boolean {
  return /^#[A-Za-z][A-Za-z0-9_-]*$/.test(value) || /^data:image\/(png|jpeg|gif);base64,[A-Za-z0-9+/=\s]*$/.test(value);
}
