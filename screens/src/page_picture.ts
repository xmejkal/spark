// P2135 PR 3b: a picture of the page as it stands, for a feedback note. A page may not photograph the screen, so it draws itself: a copy of its body and its
// styles goes into an SVG image, the image onto a canvas, and the canvas gives a PNG. Nothing leaves the page here. What a field holds is not in the copy (it is
// no attribute), so no password can be; a menu shows its choice. A browser that refuses gives null, and the note goes without a picture.

const MAX_BYTES = 2 * 1024 * 1024; // PICTURE_MAX_BYTES in scripts/platform_base/memory/feedback.py; page_picture.test.ts holds the two together
const MOST_SIDE = 8192; // px of a canvas's side, and of its area: a phone's browser draws no larger one
const MOST_AREA = 16_000_000;
const PATIENCE_MS = 8000;
const STILL = "\n*, *::before, *::after { animation: none !important; transition: none !important }"; // the copy would start each one again, and a move's tags start unseen
const ABOVE = "\nhtml, body { background: none !important } * { visibility: hidden !important } #strip, #strip *, #note-layer, #note-layer * { visibility: visible !important }"; // what can lie over the 3D view: the refused strip, which is sticky, and the marks

// The scales to try, the sharpest first: the device's own up to 2, smaller for a page too large for a canvas, then halves.
export function scalesOf(width: number, height: number, ratio: number): number[] {
  const first = Math.min(ratio, 2, MOST_SIDE / Math.max(width, height), Math.sqrt(MOST_AREA / (width * height)));
  return [first, first / 2, first / 4, first / 8];
}

// The first PNG, as base64, that a note keeps, or null.
export function smallEnough(scales: number[], pngAt: (scale: number) => string): string | null {
  for (const scale of scales) {
    const [head, png] = pngAt(scale).split(",");
    if (head !== "data:image/png;base64" || !png) return null; // "data:,": the canvas could not be read
    if ((png.length * 3) / 4 <= MAX_BYTES) return png;
  }
  return null;
}

// The page's styles for the copy, whose window is the whole page: a `vh` stays the height of the person's own window.
export const stylesFor = (css: string, windowHeight: number): string => css.replace(/(\d*\.?\d+)vh\b/g, (_, n) => `${(Number(n) * windowHeight) / 100}px`);

// XML takes no control character, and one in the page's words would lose the whole picture.
export const xmlSafe = (text: string): string => text.replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\ufffe\uffff]/g, "");

// How far a sticky row stands from its own place in the page, in px: read with the row put back for a moment, before the browser shows it.
export function stuckBy(row: HTMLElement): number {
  const { position, top, bottom } = row.style, stuck = row.getBoundingClientRect().top;
  Object.assign(row.style, { position: "relative", top: "0px", bottom: "auto" });
  const own = row.getBoundingClientRect().top;
  Object.assign(row.style, { position, top, bottom });
  return stuck - own;
}

// The page as one SVG text. The note's own row keeps its room, so the marks stay over what they mark, and is not drawn. A canvas's picture is no part of a copy, so an empty box keeps its
// room: WebKit draws an image inside the copy late or never, so `pictureOfPage` draws the canvas itself.
// shortcut: a box that scrolls inside the page is drawn from its top; upgrade when a screen has more of them than the raw answer.
function pageSvg(doc: Document, width: number, height: number, windowHeight: number, xmlns: string): [page: string, above: string] {
  const body = doc.body.cloneNode(true) as HTMLElement;
  const live = [...doc.body.querySelectorAll<HTMLElement>("*")], copies = [...body.querySelectorAll<HTMLElement>("*")];
  live.forEach((one, i) => { // a sticky row sticks to the person's window, which the copy has none of: it keeps the place that it has now
    if (getComputedStyle(one).position === "sticky") Object.assign(copies[i].style, { position: "relative", bottom: "auto", top: `${stuckBy(one)}px` });
  });
  [...doc.body.querySelectorAll("select")].forEach((menu, i) => {
    [...body.querySelectorAll("select")[i].options].forEach((option, at) => option.toggleAttribute("selected", menu.options[at].selected));
  });
  const fields = [...doc.body.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>("input, textarea")];
  [...body.querySelectorAll("input, textarea")].forEach((copy, i) => { // blank, also of what the page itself wrote into the field
    copy.removeAttribute("value");
    copy.textContent = "";
    if (fields[i].value !== "") copy.removeAttribute("placeholder"); // the person did not see it
  });
  const drawn = [...doc.body.querySelectorAll("canvas")];
  [...body.querySelectorAll("canvas")].forEach((copy, i) => {
    const box = drawn[i].getBoundingClientRect(), look = getComputedStyle(drawn[i]);
    const room = doc.createElement("div");
    room.setAttribute("style", `display: block; width: ${box.width}px; height: ${box.height}px; background: ${look.backgroundColor}; border-radius: ${look.borderRadius}`);
    copy.replaceWith(room);
  });
  for (const script of [...body.querySelectorAll("script")]) script.remove();
  body.querySelector<HTMLElement>("#note")?.style.setProperty("visibility", "hidden");
  const root = doc.documentElement.cloneNode(false) as HTMLElement; // its theme and its style's variables
  const style = doc.createElement("style");
  style.textContent = stylesFor([...doc.querySelectorAll("style")].map((one) => one.textContent).join("\n"), windowHeight) + STILL;
  root.append(style, body);
  const svg = (): string => "data:image/svg+xml;charset=utf-8," // a blob: address would lock the canvas
    + encodeURIComponent(`<svg xmlns="${xmlns}" width="${width}" height="${height}"><foreignObject width="100%" height="100%">${xmlSafe(new XMLSerializer().serializeToString(root))}</foreignObject></svg>`);
  const page = svg();
  style.textContent += ABOVE;
  return [page, svg()];
}

// `over` is the marks' layer, the box that their points are fractions of; the picture is that box. `redraw3d` draws the 3D view again: its pixels last only until the browser shows them.
export async function pictureOfPage(doc: Document, over: Element, redraw3d: () => void): Promise<string | null> {
  const box = over.getBoundingClientRect(), page = doc.documentElement.getBoundingClientRect();
  if (!(box.width > 0 && box.height > 0)) return null;
  redraw3d();
  const width = doc.documentElement.clientWidth, height = Math.ceil(Math.max(page.height, box.bottom - page.top));
  const boards = [...doc.body.querySelectorAll("canvas")].map((live) => { // now: see `redraw3d`
    const still = doc.createElement("canvas");
    still.width = live.width;
    still.height = live.height;
    still.getContext("2d")?.drawImage(live, 0, 0);
    return { still, at: live.getBoundingClientRect() };
  }).filter(({ still, at }) => still.width > 0 && still.height > 0 && at.width > 0 && at.height > 0); // a hidden 3D view has no box, and an empty canvas cannot be drawn
  const images = pageSvg(doc, width, height, doc.defaultView?.innerHeight ?? height, over.querySelector("svg")!.namespaceURI!).map((address) => {
    const image = new Image();
    image.setAttribute("src", address);
    return image;
  });
  const ready = await Promise.race([Promise.all(images.map((image) => image.decode())).then(() => true), new Promise<false>((late) => setTimeout(() => late(false), PATIENCE_MS))]);
  if (!ready) return null;
  const [all, above] = images;
  return smallEnough(scalesOf(box.width, box.height, doc.defaultView?.devicePixelRatio ?? 1), (scale) => {
    const canvas = doc.createElement("canvas");
    canvas.width = Math.max(1, Math.round(box.width * scale));
    canvas.height = Math.max(1, Math.round(box.height * scale));
    const pen = canvas.getContext("2d");
    if (!pen) return "";
    pen.fillStyle = "#FFFFFF";
    pen.fillRect(0, 0, canvas.width, canvas.height);
    pen.scale(scale, scale);
    pen.drawImage(all, page.left - box.left, page.top - box.top, width, height);
    for (const { still, at } of boards) pen.drawImage(still, at.left - box.left, at.top - box.top, at.width, at.height);
    pen.drawImage(above, page.left - box.left, page.top - box.top, width, height);
    return canvas.toDataURL("image/png");
  });
}
