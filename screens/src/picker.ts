// The one way to pick a part of a drawing: each group of the picture with `data-part` is a radio of one radiogroup, "Pick a part". A click, Space or Enter picks,
// the arrows move between the parts and pick, and a ring marks the pick. The picture is the app's own svg, and the words of each part are the app's too.
//
//   const picker = wirePicker(svg, () => parts, { changed: (words, id) => tellPick(sink, "Picked", words) });   // parts: [{ id, words }]
//   picker.refresh();   // after the app drew the picture again, or after its parts changed
import type { ContextSink } from "./context_sink";

export interface Part {
  id: string;
  words?: string; // what a person hears of it; a part with none cannot be picked
  hidden?: boolean; // the drawing does not show it now
}

// The choice, with no page: which parts can be picked, which one is, and the words that go with it.
export class Pick {
  picked: string | null = null;

  // `usable` is the caller's own test of a part (the page refuses one that is hidden from a screen reader).
  constructor(private parts: () => readonly Part[], private usable: (id: string) => boolean = () => true) {}

  order(): string[] {
    return this.parts().filter((part) => part.words !== undefined && !part.hidden && this.usable(part.id)).map((part) => part.id);
  }

  words(): string | null {
    return this.parts().find((part) => part.id === this.picked)?.words ?? null;
  }

  // True when the pick changed. Picking the picked part again changes nothing.
  choose(id: string): boolean {
    if (id === this.picked || !this.order().includes(id)) return false;
    this.picked = id;
    return true;
  }

  // The arrows: pick the part `by` away in the order, round the ends. From no pick, +1 is the first part and -1 the last.
  move(by: number): string | null {
    const order = this.order();
    if (order.length === 0) return null;
    const at = this.picked === null ? -1 : order.indexOf(this.picked);
    this.picked = order[at === -1 ? (by > 0 ? 0 : order.length - 1) : (at + by + order.length) % order.length];
    return this.picked;
  }

  // Clear a pick that the drawing no longer shows, so that nobody is told of a part that the person cannot see. True when it was cleared.
  reconcile(): boolean {
    if (this.picked === null || this.order().includes(this.picked)) return false;
    this.picked = null;
    return true;
  }
}

// The pick as one line, for the page and the chat alike; "" when nothing is picked.
export const pickLine = (label: string, words: string | null): string => (words === null ? "" : `${label}: ${words}`);

// A pick changed, or was cleared: the chat's AI hears its line, once.
export const tellPick = (sink: ContextSink, label: string, words: string | null): void => sink.tell(pickLine(label, words));

// The ring, in the picture's units: a teal stroke on a white casing for the pick, a thin teal one for the pointer.
export const RING = { colour: "#0F766E", casing: "#FFFFFF", picked: 3, casingWidth: 9, hover: 1.5 } as const;

export type RingState = "picked" | "hover" | null;
export interface Ring {
  set(state: RingState): void;
}

// What the picker needs of a part's group and of the picture: tests pass fakes.
export interface RadioEl {
  dataset: { part?: string; pin?: string };
  setAttribute(name: string, value: string): void;
  closest(selector: string): unknown;
  focus(): void;
}
export interface PickerSvg {
  querySelectorAll(selector: string): Iterable<RadioEl>;
  setAttribute(name: string, value: string): void;
  addEventListener(type: string, fn: (e: any) => void): void;
}

export interface PickerHooks {
  // The pick changed: its words and its id, or null twice when it was cleared. Called once per change, never for a hover.
  changed(words: string | null, id: string | null): void;
  // The words of the part under a mouse or a pen, or null: off a part, on the picked one, or on leaving. Never a pick. A touch fires pointerover
  // too, and calls nothing; a touch reads a part from its aria-label.
  hovered?(words: string | null): void;
  ring?(g: RadioEl): Ring; // how a part is marked as picked; the default draws two rects inside its group
  label?: string;
  held?(): boolean; // a drag holds a part: the arrows are the drag's, not the pick's
  dots?(id: string): boolean; // whether a dot of this part (`data-pin`) tells the part's words under the pointer; a dot is never picked
}

// The real ring: a casing and a ring rect inside the part's group, round its body, so they turn with the part. The box is read when the ring is first
// shown, because a hidden group has none. Neither rect takes the pointer.
export function svgRing(g: RadioEl): Ring {
  const group = g as unknown as SVGGraphicsElement;
  let rects: { casing: SVGRectElement; ring: SVGRectElement } | null = null;
  // A group that is not drawn has an empty box, or none: no ring is made, and the next set tries again.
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
      if (rects?.ring.parentNode !== group) rects = null; // the app drew the part again inside its group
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
const LABEL = ".label[data-part]"; // a label that stands outside its part's group picks the part, and is no radio
const near = (target: unknown): RadioEl | null => {
  const el = target as RadioEl | null;
  return ((el?.closest?.(RADIO) ?? el?.closest?.(LABEL)) as RadioEl | null | undefined) ?? null;
};
const KEYS: Record<string, number> = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 };

// Whether a key came from inside the radiogroup: a page's own arrow keys leave those alone.
export const inRadiogroup = (target: unknown): boolean =>
  typeof (target as { closest?: unknown })?.closest === "function" && (target as RadioEl).closest('[role="radiogroup"]') !== null;

export interface Picker {
  pick: Pick;
  choose(id: string | null): void; // as a click on the part does; a part that the drawing hides changes nothing
  hover(id: string | null, pointerType: string): void; // as the pointer over the part does, or over none
  refresh(): void; // after the picture or its parts changed: find the parts again, clear a pick that is gone, and set each radio's state
  focus(): void; // put the keys on the picked part, such as after a redraw took its element away
}

export function wirePicker(svg: PickerSvg, parts: () => readonly Part[], hooks: PickerHooks): Picker {
  let radios = new Map<string, { el: RadioEl; ring: Ring }[]>();
  const scan = (): void => {
    const rings = new Map([...radios.values()].flat().map((one) => [one.el, one.ring]));
    const known = new Set(parts().filter((part) => part.words !== undefined).map((part) => part.id));
    radios = new Map();
    for (const el of svg.querySelectorAll(RADIO)) {
      const id = el.dataset.part;
      if (id === undefined || el.dataset.pin !== undefined || !known.has(id)) continue; // a dot is not the part's body
      radios.set(id, [...(radios.get(id) ?? []), { el, ring: rings.get(el) ?? (hooks.ring ?? svgRing)(el) }]);
    }
    if (radios.size === 0) return; // a picture with no part to pick is no group
    svg.setAttribute("role", "radiogroup");
    svg.setAttribute("aria-label", hooks.label ?? "Pick a part");
  };
  const pick = new Pick(parts, (id) => (radios.get(id) ?? []).some(({ el }) => el.closest('[aria-hidden="true"]') === null));
  const wordsOf = (id: string): string | null => parts().find((part) => part.id === id)?.words ?? null;

  const refresh = (): void => {
    scan();
    if (pick.reconcile()) hooks.changed(null, null);
    const order = pick.order(), stop = pick.picked ?? order[0] ?? null; // the one tab stop: the pick, else the first part
    const words = new Map(parts().map((part) => [part.id, part.words ?? part.id]));
    for (const [id, group] of radios) for (const { el, ring } of group) {
      el.setAttribute("role", "radio");
      el.setAttribute("aria-label", words.get(id)!);
      el.setAttribute("aria-checked", String(id === pick.picked));
      el.setAttribute("tabindex", id === stop ? "0" : "-1");
      ring.set(id === pick.picked ? "picked" : null);
    }
  };
  const focus = (id = pick.picked): void => {
    if (id !== null) radios.get(id)?.[0]?.el.focus();
  };
  const picked = (id: string): void => {
    refresh();
    focus();
    hooks.changed(pick.words(), id);
  };
  const idOf = (target: unknown): string | null => {
    const el = near(target), id = el?.dataset.part;
    return el && id !== undefined && el.dataset.pin === undefined && radios.has(id) ? id : null;
  };
  const dotOf = (target: unknown): string | null => {
    const id = near(target)?.dataset.part;
    return id !== undefined && radios.has(id) && hooks.dots?.(id) ? id : null;
  };

  const choose = (id: string | null): void => {
    if (id === null) return;
    if (pick.choose(id)) picked(id);
    else focus(id); // a click on the picked part keeps it picked
  };
  const hover = (id: string | null, pointerType: string): void => {
    for (const [other, group] of radios) for (const { ring } of group) if (other !== pick.picked) ring.set(other === id ? "hover" : null);
    if (pointerType !== "mouse" && pointerType !== "pen") return;
    hooks.hovered?.(id !== null && id !== pick.picked && pick.order().includes(id) ? wordsOf(id) : null);
  };
  svg.addEventListener("click", (e) => choose(idOf(e.target)));
  svg.addEventListener("keydown", (e) => {
    const id = idOf(e.target);
    if (id === null) return;
    if (e.key in KEYS) {
      if (hooks.held?.()) return;
      e.preventDefault();
      // the arrows go on from the part that has the focus: the pick, or the first part before any pick
      const before = pick.picked;
      pick.picked = id;
      const to = pick.move(KEYS[e.key]);
      if (to === null) pick.picked = before;
      else if (to !== before) picked(to);
    } else if (e.key === " " || e.key === "Enter") {
      e.preventDefault();
      if (pick.choose(id)) picked(id);
    }
  });
  svg.addEventListener("pointerover", (e) => hover(idOf(e.target) ?? dotOf(e.target), e.pointerType));
  svg.addEventListener("pointerleave", () => hover(null, "mouse"));
  refresh();
  return { pick, refresh, choose, hover, focus: () => focus() };
}
