// The DOM half of the pick (P1483): each part of the picture becomes a radio of one radiogroup, "Pick a part". A click, Space or
// Enter picks, the arrows move between the parts and pick, and a ring marks the pick. The PO's look A, the artboard
// ViewerBreadboardP1483 (2026-12-03). Which parts can be picked, and the words, are pick.ts's and Python's.
import { Pick } from "./pick";
import type { Scene } from "./scene";
import type { Mounted } from "./viewer";

// The ring, in the picture's units: a teal stroke on a white casing for the pick, a thin teal one for the pointer.
export const RING = { colour: "#0F766E", casing: "#FFFFFF", picked: 3, casingWidth: 9, hover: 1.5 } as const;

export type RingState = "picked" | "hover" | null;
export interface Ring {
  set(state: RingState): void;
}

// What the picker needs of a part's group: tests pass fakes.
export interface RadioEl {
  dataset: { part?: string; pin?: string };
  style: { display: string };
  setAttribute(name: string, value: string): void;
  closest(selector: string): unknown;
  focus(): void;
}
export interface PickerSvg {
  querySelectorAll(selector: string): Iterable<RadioEl>;
  setAttribute(name: string, value: string): void;
  addEventListener(type: string, fn: (e: any) => void): void;
}
export interface PickerMount {
  svg: PickerSvg;
  parts: Mounted["parts"];
}

export interface PickerHooks {
  step(): number;
  // The pick changed: its words, or null when it was cleared. Called once per change, never for a hover.
  changed(words: string | null): void;
  // The words of the part under a mouse or a pen, or null: off a part, on the picked one, on one the step refuses, or on leaving (P1460).
  // Never a pick: no sink hears it. A touch fires pointerover too, and calls nothing; a touch reads a part from its aria-label.
  hovered?(words: string | null): void;
  // How a ring is made for a part's group; the default draws two rects inside the group.
  ring?(g: RadioEl): Ring;
  label?: string;
  // A drag holds a part: the arrows are the drag's, not the pick's (P1637).
  held?(): boolean;
}

// The real ring: a casing and a ring rect inside the part's group, round its body, so they turn with the part. The box is read when the ring is first
// shown, because a hidden group has none. Neither rect takes the pointer.
export function svgRing(g: RadioEl): Ring {
  const group = g as unknown as SVGGraphicsElement;
  let rects: { casing: SVGRectElement; ring: SVGRectElement } | null = null;
  // A group that is not drawn (the 2D sheet while the 3D view is on) has an empty box, or none: no ring is made, and the next set tries again.
  const make = (): NonNullable<typeof rects> | null => {
    let box: DOMRect;
    try {
      box = group.getBBox();
    } catch {
      return null;
    }
    if (box.width === 0 && box.height === 0) return null;
    const rect = (): SVGRectElement => {
      const r = document.createElementNS(group.namespaceURI, "rect") as SVGRectElement;
      for (const [k, v] of Object.entries({ x: box.x, y: box.y, width: box.width, height: box.height, fill: "none", "pointer-events": "none", "data-ring": "" })) {
        r.setAttribute(k, String(v));
      }
      group.appendChild(r);
      return r;
    };
    return { casing: rect(), ring: rect() };
  };
  return {
    set(state) {
      if (state !== null) rects ??= make();
      if (!rects) return;
      const paint = (r: SVGRectElement, colour: string, width: number): void => {
        r.setAttribute("stroke", colour);
        r.setAttribute("stroke-width", String(width));
        r.style.display = "";
      };
      rects.casing.style.display = state === "picked" ? "" : "none";
      rects.ring.style.display = state === null ? "none" : "";
      if (state === "picked") {
        paint(rects.casing, RING.casing, RING.casingWidth);
        paint(rects.ring, RING.colour, RING.picked);
      } else if (state === "hover") paint(rects.ring, RING.colour, RING.hover);
    },
  };
}

const RADIO = "g[data-part]";
const LABEL = ".label[data-part]"; // a part's label (P1537) stands outside its group so it stays upright: it picks the part (P1665) and is no radio
const ofPart = (target: unknown): RadioEl | null | undefined => {
  const near = target as RadioEl | null;
  return (near?.closest?.(RADIO) ?? near?.closest?.(LABEL)) as RadioEl | null | undefined;
};
const KEYS: Record<string, number> = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 };

// Whether a key came from inside the radiogroup: the walk's own arrow keys (Back, Next) leave those alone.
export const inRadiogroup = (target: unknown): boolean =>
  typeof (target as { closest?: unknown })?.closest === "function" &&
  (target as RadioEl).closest('[role="radiogroup"]') !== null;

export interface Picker {
  pick: Pick;
  // Pick a part by its id, as a click on it does (the 3D view's pick): a part the step hides changes nothing.
  choose(id: string | null): void;
  // The pointer is over a part, or over none (null), as pointerover and pointerleave are: the words go only to a mouse or a pen.
  hover(id: string | null, pointerType: string): void;
  // After the step or the face changed: clear a pick the step hides, and set each radio's state and tab stop.
  refresh(): void;
}

// Make each part of the picture (its group with no pin) a radio, and wire the click and the keys. The group itself takes the click: no extra hit shape.
export function wirePicker(mounted: PickerMount, scene: Scene, hooks: PickerHooks): Picker {
  const radios = new Map<string, { el: RadioEl; ring: Ring }[]>();
  for (const el of mounted.svg.querySelectorAll(RADIO)) {
    const id = el.dataset.part;
    if (id === undefined || el.dataset.pin !== undefined) continue; // a pin dot is not a part's body
    if (!(scene.parts ?? []).some((p) => p.id === id && p.words !== undefined)) continue;
    radios.set(id, [...(radios.get(id) ?? []), { el, ring: (hooks.ring ?? svgRing)(el) }]);
  }
  // a part in a face that is hidden from a screen reader (the perfboard's other face) takes no focus
  const usable = (id: string): boolean => (radios.get(id) ?? []).some(({ el }) => el.closest('[aria-hidden="true"]') === null);
  const pick = new Pick(scene, usable);
  if (radios.size > 0) {
    mounted.svg.setAttribute("role", "radiogroup"); // a picture with no part to pick is no group
    mounted.svg.setAttribute("aria-label", hooks.label ?? "Pick a part");
  }
  const words = new Map((scene.parts ?? []).map((p) => [p.id, p.words as string]));

  // A pin dot is no part to pick, but the dot of a part that only moves with another (R1) has no grab either: its hover reads that part's words (P1646).
  const movesWith = new Set((scene.parts ?? []).filter((p) => p.moves_with !== undefined).map((p) => p.id));
  const hoverId = (target: unknown): string | null => {
    const id = idOf(target);
    if (id !== null) return id;
    const el = ofPart(target);
    const part = el?.dataset.part;
    return part !== undefined && movesWith.has(part) && radios.has(part) ? part : null;
  };

  const refresh = (): void => {
    const n = hooks.step();
    if (pick.reconcile(n)) hooks.changed(null);
    const order = pick.order(n);
    const stop = pick.picked ?? order[0] ?? null; // the one tab stop: the pick, else the first part
    for (const [id, group] of radios) {
      for (const { el, ring } of group) {
        el.setAttribute("role", "radio");
        el.setAttribute("aria-label", words.get(id) ?? id);
        el.setAttribute("aria-checked", String(id === pick.picked));
        el.setAttribute("tabindex", id === stop && order.includes(id) ? "0" : "-1");
        ring.set(id === pick.picked ? "picked" : null);
      }
    }
  };
  const picked = (id: string | null): void => {
    if (id === null) return;
    refresh();
    radios.get(id)?.[0]?.el.focus();
    hooks.changed(pick.words());
  };
  const idOf = (target: unknown): string | null => {
    const el = ofPart(target);
    const id = el?.dataset.part;
    return el && id !== undefined && el.dataset.pin === undefined && radios.has(id) ? id : null;
  };

  const choose = (id: string | null): void => {
    if (id !== null && pick.choose(id, hooks.step())) picked(id);
    else if (id !== null) radios.get(id)?.[0]?.el.focus(); // a click on the picked part keeps it picked
  };
  const hover = (id: string | null, pointerType: string): void => {
    for (const [other, group] of radios) for (const { ring } of group) if (other !== pick.picked) ring.set(other === id ? "hover" : null);
    if (pointerType !== "mouse" && pointerType !== "pen") return;
    const shown = id !== null && id !== pick.picked && pick.order(hooks.step()).includes(id);
    hooks.hovered?.(shown ? (words.get(id) ?? null) : null);
  };
  mounted.svg.addEventListener("click", (e) => choose(idOf(e.target)));
  mounted.svg.addEventListener("keydown", (e) => {
    const id = idOf(e.target);
    if (id === null) return;
    if (e.key in KEYS) {
      if (hooks.held?.()) return;
      e.preventDefault();
      // the arrows go on from the part that has the focus (the pick, or the first part before any pick)
      const before = pick.picked;
      pick.picked = id;
      const to = pick.move(KEYS[e.key], hooks.step());
      if (to === null) pick.picked = before;
      else if (to !== before) picked(to);
    } else if (e.key === " " || e.key === "Enter") {
      e.preventDefault();
      if (pick.choose(id, hooks.step())) picked(id);
    }
  });
  mounted.svg.addEventListener("pointerover", (e) => hover(hoverId(e.target), e.pointerType));
  mounted.svg.addEventListener("pointerleave", () => {
    for (const [other, group] of radios) for (const { ring } of group) if (other !== pick.picked) ring.set(null);
    hooks.hovered?.(null);
  });
  refresh();
  return { pick, refresh, choose, hover };
}
