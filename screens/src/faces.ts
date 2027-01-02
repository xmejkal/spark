// The faces of a perfboard's picture: which face the viewer shows. Python writes each face's own box on its group
// (`g[data-face][data-box="left top width height"]`); the viewer sets the picture's viewBox to one box, or puts the whole one back.
// It computes no geometry and reads no step. No DOM is needed: a group is anything with a dataset and attributes.
// story: story-solder-on-a-perfboard

export type Pt = [number, number];
export interface Pad {
  name: string;
  at: Pt;
  group?: string; // the row a breadboard hole joins, as the scene writes it
}

export interface FaceGroup {
  dataset: { face?: string; box?: string };
  setAttribute(name: string, value: string): void;
  removeAttribute(name: string): void;
}

export interface Face {
  el: FaceGroup;
  box: string; // the group's data-box, as four numbers joined by spaces
}

// What showFace needs of the viewer's Mounted: the SVG's viewBox to set, each face by its name, and the whole viewBox to put back.
export interface FaceView {
  svg: { setAttribute(name: string, value: string): void };
  faces: Map<string, Face>;
  whole: string;
}

const fourNumbers = (box: string | undefined): number[] | null => {
  const parts = (box ?? "").trim().split(/\s+/).map(Number);
  return parts.length === 4 && parts.every((n) => Number.isFinite(n)) ? parts : null;
};

// The groups that name a face and carry a box of four finite numbers, by name, in the SVG's order. A group with no box, a bad box or no name
// is left out, and is never given a box; a name that stands twice keeps its first group.
export function collectFaces(groups: Iterable<FaceGroup>): Map<string, Face> {
  const faces = new Map<string, Face>();
  for (const el of groups) {
    const name = el.dataset.face;
    const box = fourNumbers(el.dataset.box);
    if (name && box && !faces.has(name)) faces.set(name, { el, box: box.join(" ") });
  }
  return faces;
}

// Show one face alone: the viewBox is its box (the nested svg clips the other face from the eye), and the other face group is hidden from a
// screen reader. An empty name, or a name with no face, shows both: the whole viewBox, and no group hidden.
export function showFace(view: FaceView, name: string): void {
  const chosen = view.faces.get(name);
  view.svg.setAttribute("viewBox", chosen ? chosen.box : view.whole);
  for (const face of view.faces.values()) {
    if (chosen && face !== chosen) face.el.setAttribute("aria-hidden", "true");
    else face.el.removeAttribute("aria-hidden");
  }
}

export interface FaceButton {
  dataset: { face?: string };
  // typed with `never` for the event so that a real HTMLButtonElement, whose handler takes a MouseEvent, fits and a plain object does too
  onclick: ((ev: never) => unknown) | null;
  setAttribute(name: string, value: string): void;
}

// Wire the faces control to a newly drawn picture: it shows only when the picture has two faces or more, opens on `start` (P1636: the face the
// person was on, when the new picture has it) or else on both faces (the empty name), and a press shows the button's face and presses that
// button alone. `changed` hears each face shown, the opening one too. onclick, not addEventListener, so that the next open replaces the
// handlers of the last picture.
export function wireFaces(control: { hidden: boolean | string }, buttons: FaceButton[], view: FaceView, start = "", changed?: (name: string) => void): void {
  control.hidden = view.faces.size < 2;
  const choose = (name: string): void => {
    showFace(view, name);
    for (const b of buttons) b.setAttribute("aria-pressed", String((b.dataset.face ?? "") === name));
    changed?.(view.faces.has(name) ? name : "");
  };
  for (const b of buttons) b.onclick = () => choose(b.dataset.face ?? "");
  choose(view.faces.size >= 2 && view.faces.has(start) ? start : "");
}

// The pads a face names itself: each `circle[data-hole]` of a face group, by the hole it draws and the point it stands at. Python writes them on the
// back face, which is mirrored, so the App never works a mirrored point out (P1636's drag and P1631's rings both read it here).
export function padsIn(root: ParentNode): Pad[] {
  return [...root.querySelectorAll<SVGCircleElement>("circle[data-hole]")].map((c) => ({
    name: c.dataset.hole as string,
    at: [Number(c.getAttribute("cx")), Number(c.getAttribute("cy"))],
  }));
}
