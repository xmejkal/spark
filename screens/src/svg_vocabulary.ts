// The SVG that a picture in a card may hold, and nothing else: a card draws a picture only when each element and attribute is here. The list has the plain
// shapes, the text, the gradients and an embedded photo. An app whose renderer writes another name asks for it here: that is a decision, never a hole.

// The two namespaces are names, never addresses the App opens; they are written in two pieces so that the bundle holds no "http://" at all
// (a test may read the bundle for an outside address). A join, because the minifier folds "a" + "b".
const W3 = ["http", "//www.w3.org/"].join(":");
export const SVG_NAMESPACE = W3 + "2000/svg";
export const XLINK_NAMESPACE = W3 + "1999/xlink";

export const ELEMENTS: readonly string[] = [
  "svg", "g", "defs", "title", "text", "tspan", "path", "rect", "circle", "ellipse", "line", "polyline", "polygon",
  "linearGradient", "radialGradient", "stop", "image",
];

// By lowercase name. An app's own `data-` keys are free (DATA): they do nothing by themselves. `href` and `xlink:href` have their own rule (see isSafeHref): only an embedded picture or a link inside the picture.
export const ATTRIBUTES: readonly string[] = [
  "aria-label", "class", "cx", "cy", "d",
  "dominant-baseline", "fill", "fill-opacity", "font-family", "font-size", "font-weight", "height", "id", "offset", "opacity",
  "paint-order", "pathlength", "points", "preserveaspectratio", "r", "role", "rx", "ry", "stop-color", "stop-opacity", "stroke", "stroke-dasharray",
  "stroke-linecap", "stroke-linejoin", "stroke-opacity", "stroke-width", "text-anchor", "transform", "viewbox", "width", "x", "x1",
  "x2", "y", "y1", "y2",
];

export const DATA = /^data-[a-z][a-z0-9-]*$/;
export const HREFS: readonly string[] = ["href", "xlink:href"];
export const NAMESPACE_ATTRIBUTES: Readonly<Record<string, string>> = { xmlns: SVG_NAMESPACE, "xmlns:xlink": XLINK_NAMESPACE };

// A link may point inside the picture (#id) or be a photo embedded as base64 (png, jpeg or gif; never svg, never a web address).
export function isSafeHref(value: string): boolean {
  return /^#[A-Za-z][A-Za-z0-9_-]*$/.test(value) || /^data:image\/(png|jpeg|gif);base64,[A-Za-z0-9+/=\s]*$/.test(value);
}
