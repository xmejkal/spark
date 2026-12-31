// The DOM half of the drag (P1636): turns pointer and key events on the picture into a DragSession's calls, and draws the session's state over the
// picture as one marks group (an ink halo and a hand on a trail, the ghost of the held one, the rubber band, the ring on a pad, the faint path).
// It writes no sentence: the words are the session's (spark's) or the shell's labels. Checked in Chrome, as `mount` and the marks are; the data half
// (`dragMarks`) is pure and tested by bun.
import { BreadboardMover, type Grab } from "./breadboard_mover";
import { type BoardMover, boardAnswer, OPERATION } from "./board_drag";
import { DragSession, DryRuns, PlaceSnap, type Pt, thingLine, type Verdict } from "./drag";
import type { Pad } from "./faces";
import { padsIn } from "./faces";
import type { OperationRunner } from "./operation_runner";
import type { Box, Preview } from "./move_envelope";
import { INK, marksOf, OUTLINE, RANK_OWN } from "./preview_marks";
import { boxOfElement, build, type Mark, safeGroup, strippedCopy } from "./svg_marks";
import type { Hole, Scene } from "./scene";
import { type Trail, TrailMover } from "./trail_mover";
import { SVG_NAMESPACE } from "./svg_vocabulary";
import type { Mounted } from "./viewer";

export const RED = "#B00020"; // the words under the board
export const HALO_WIDTH = 10;
export const MOUSE_REACH_PX = 12; // a hit stroke of 24 px
export const TOUCH_REACH_PX = 22; // and of 44 px
export const SPRING_MS = 150;

// What the host gives a drag: the project to run on, what a drop shows, and the settings the picture was drawn with.
export interface DragHost {
  project(): string | null;
  preview(envelope: Record<string, unknown>, values: Record<string, unknown>): void;
  busy?(): boolean; // a Keep is out: no drag starts (P1577)
  settings(): Record<string, unknown>;
  holes?(scene: Scene): Promise<Hole[]>; // a breadboard's every hole, once per surface (the scene holds only the taken ones)
  told?(words: string): void; // after a drop: what Claude is told, drawn after the preview
}

export interface MarksIn {
  pitch: number;
  halo: Pt[] | null; // the trail under the pointer, or the picked one
  band: { from: Pt[]; to: Pt } | null; // a held trail's two ends and the pointer
  ring: { at: Pt; verdict: Verdict | null } | null;
  faint: Pt[] | null;
  rest?: Mark[] | null; // spark's marks for the hole the pointer rests on, at 70% (P1706)
  dot?: Pt | null; // the waiting dot: the pointer has rested and the answer is not in
  refused?: Box | null; // the held part's box over a refused hole: a dashed ink outline
  allowed?: Pt[] | null; // the holes the held end may take, Python's list (P1746): one ink ring around each
}

export const REST_OPACITY = "0.7";
export const DOT_R = "4";
export const ALLOWED_R = 0.42; // of a pitch: a ring that a person sees around a hole (a dot in the hole's own gray was not seen in Chrome)

// The rest preview leaves out what the drag already shows: the lifted part and its old place, the change of rank 1 (the part or the join the person moves).
export const withoutOwn = (preview: Preview): Preview => ({ ...preview, parts: preview.parts.filter((p) => p.rank !== RANK_OWN), joins: preview.joins.filter((j) => j.rank !== RANK_OWN) });

// The rest preview's marks: drawn from Python's own new ways (no copy of the picture's wires: the picture is the one before the move, and its wire stands where the old one did).
export const restMarksOf = (preview: Preview): Mark[] => marksOf(withoutOwn(preview));

const line = (a: Pt, b: Pt, stroke: string, extra: Record<string, string> = {}): Mark => ({
  name: "line",
  attrs: { x1: String(a[0]), y1: String(a[1]), x2: String(b[0]), y2: String(b[1]), stroke, "stroke-width": "1.5", "stroke-linecap": "round", ...extra },
});
const path = (points: Pt[], attrs: Record<string, string>): Mark => ({
  name: "polyline",
  attrs: { points: points.map((p) => p.join(",")).join(" "), fill: "none", "stroke-linejoin": "round", "stroke-linecap": "round", ...attrs },
});

// The marks of one state, in the spark SVG vocabulary, all in ink (no teal on the board): the ring on an allowed pad, the dot while a run is out, a dashed outline when refused.
export function dragMarks(m: MarksIn): Mark[] {
  const marks: Mark[] = [];
  for (const at of m.allowed ?? []) marks.push({ name: "circle", attrs: { cx: String(at[0]), cy: String(at[1]), r: String(m.pitch * ALLOWED_R), class: "allowed", fill: "none", stroke: INK, "stroke-width": "1.2" } });
  if (m.rest && m.rest.length > 0) marks.push({ name: "g", attrs: { class: "rest", opacity: REST_OPACITY }, children: m.rest });
  if (m.halo) marks.push(path(m.halo, { stroke: INK, "stroke-width": String(HALO_WIDTH), "stroke-opacity": "0.45" }));
  if (m.faint) marks.push(path(m.faint, { stroke: INK, "stroke-width": "3", "stroke-opacity": "0.55" }));
  if (m.band) for (const from of m.band.from) marks.push(line(from, m.band.to, INK, { "stroke-dasharray": "4 3" }));
  if (m.ring) {
    const r = m.pitch * 0.75; // a ring of 1.5 pitches across
    marks.push({ name: "circle", attrs: { cx: String(m.ring.at[0]), cy: String(m.ring.at[1]), r: String(r), fill: "none", stroke: INK, "stroke-width": "1.5" } });
  }
  if (m.refused) {
    const [x, y, w, h] = m.refused.map((v, i) => (i < 2 ? v - OUTLINE.off : v + 2 * OUTLINE.off));
    marks.push({ name: "rect", attrs: { x: String(x), y: String(y), width: String(w), height: String(h), rx: "5", class: "refused-box", fill: "none", stroke: INK, "stroke-width": OUTLINE.width, "stroke-dasharray": OUTLINE.dash } });
  }
  if (m.dot) marks.push({ name: "circle", attrs: { cx: String(m.dot[0]), cy: String(m.dot[1]), r: DOT_R, class: "wait-dot", fill: INK } });
  return marks;
}

// The shell's words (data-* on #sheet): never the App's.
export interface DragShell {
  grab: string;
  back: string;
  enter: string;
  checking: string;
  failed: string;
  holding?: string;
}

export interface DragWire {
  svg: SVGSVGElement;
  mounted: Mounted;
  scene: Scene;
  sheet: HTMLElement;
  runner: OperationRunner;
  host: DragHost;
  shell: DragShell;
  shown: (step: number) => boolean; // whether a join's step is on screen now
  onLast: () => boolean; // a breadboard moves on its last step only
  picked: () => string | null; // the part the picker holds picked, for the keyboard path
  say: (text: string | null, loud: boolean, refused: boolean) => void; // the readout: null gives it back to the pick's line
  strip: (text: string | null) => void; // the strip above the board: a refused drop's words (P1746), or null to give it back
}

// What a drag's words do (P1746): the words of a refused drop go to the strip at the top, where the person looks, and the readout under the board
// gives its line back; any other words (a grab, a hover's check, a refusal while the end is held) are the readout's.
export function tellDrag(w: Pick<DragWire, "say" | "strip">, text: string, dropped: boolean, refused: boolean): void {
  if (dropped) {
    w.strip(text);
    w.say(null, false, false);
  } else w.say(text === "" ? null : text, true, refused);
}

// What a kind of board gives the one drag: the holes it snaps to, its Mover, when it is on, how a held thing is shown, and what says it is not on.
interface Kit<G> {
  snap: PlaceSnap;
  mover: BoardMover<G>;
  active(face: string): boolean;
  ghost(grab: G | null, by: Pt | null): void; // the held thing shown moved by `by`, or put back when `grab` is null
  hint: string; // the picture's things that say, when the drag is not on, where to go to move them
  pickUp?(): G | null; // the part the picker holds, as a grab: the keyboard path starts from it
  tab: boolean; // the board is one tab stop while the drag is on (a breadboard's parts are the picker's)
  captureOnDown: boolean; // the pointer is captured at the press (a perfboard's trail), not at the first move (a breadboard's part: a click must reach the picker)
  box?(grab: G): Box | null; // the held thing's box as drawn now (after `ghost` lifted it), for a refused hole's outline
  reach: boolean; // a drop takes the nearest hole within the mouse's reach, where half a pitch is less than that in px
}

// A perfboard: the back face's pads and the trails drawn there; the trail held is dimmed.
function perfboardKit(w: DragWire): Kit<Trail> | null {
  const { svg } = w;
  const back = svg.querySelector('g[data-face="back"]');
  const pads: Pad[] = back ? padsIn(back) : [];
  if (pads.length === 0) return null;
  const subjects = new Map<number, string>();
  for (const g of svg.querySelectorAll<SVGGElement>('g[data-face="back"] g.trail[data-ends]')) subjects.set(Number(g.dataset.step), g.dataset.ends as string);
  const snap = new PlaceSnap(pads);
  let held: SVGGElement | null = null;
  return {
    snap,
    mover: new TrailMover(w.scene.joins ?? [], snap, subjects, w.shown),
    active: (face) => face === "back",
    ghost(trail) {
      const now = trail ? svg.querySelector<SVGGElement>(`g[data-face="back"] g.trail[data-step="${trail.step}"]`) : null;
      if (held && held !== now) held.style.opacity = "";
      if (now) now.style.opacity = "0.4";
      held = now;
    },
    hint: "g.trail[data-ends]",
    tab: true,
    captureOnDown: true,
    reach: false,
  };
}

// The mouse's reach in the picture's units, from the picture's px per unit.
export const mouseReach = (pxPerUnit: number): number => MOUSE_REACH_PX / (pxPerUnit || 1);

// A part's own transform with a translate put in front of it, so the turn it has is kept.
export const lift = (own: string | null, dx: number, dy: number): string => `translate(${dx} ${dy})${own ? ` ${own}` : ""}`;

// A faint copy of an element at its place, put in front of it: not a part, a pin or a step to anything that looks for one (the picker, the veil).
// A part's caption gets none (P1652): the held caption shows once, and a copy over it reads as one smeared line. Nor does its label or leader (P1665):
// they stand outside the part's group and are lifted with it by the same translate, upright, so the old place shows no pill.
export function oldPlace(el: Element): Element | null {
  if (["caption", "label", "leader"].includes(el.getAttribute("class") ?? "")) return null;
  const copy = strippedCopy(el);
  copy.setAttribute("aria-hidden", "true");
  copy.style.opacity = "0.4";
  copy.style.pointerEvents = "none";
  el.parentNode?.insertBefore(copy, el);
  return copy;
}

// A breadboard: the scene's holes (every one once the host has fetched them), a part held by a pin or a jumper by an end. A held part is the
// picture's own elements moved with a translate put in front of their own transform (so a turn is kept) and put back after; a held jumper is dimmed.
export function breadboardKit(w: DragWire): Kit<Grab> | null {
  const pad = (h: Hole): Pad => ({ name: h.name, at: h.at, group: h.group });
  const snap = new PlaceSnap((w.scene.holes ?? []).map(pad));
  if (snap.places.length === 0 && !w.host.holes) return null; // P1708: a scene with no holes drags once the host's every hole arrives
  void w.host.holes?.(w.scene).then((all) => snap.set(all.map(pad)), () => {});
  const mover = new BreadboardMover(w.scene, snap);
  const lifted = new Map<Element, string | null>();
  const left: Element[] = []; // the faint copies that stand at a held part's old place
  const put = (): void => {
    for (const [el, was] of lifted) {
      if (was === null) el.removeAttribute("transform");
      else el.setAttribute("transform", was);
      (el as SVGElement).style.opacity = "";
    }
    lifted.clear();
    for (const copy of left.splice(0)) copy.remove();
  };
  return {
    snap,
    mover,
    active: () => w.onLast(),
    ghost(g, by) {
      put();
      if (g === null) return;
      if (g.kind === "end") {
        for (const el of w.mounted.joins.get(g.step) ?? []) {
          lifted.set(el, el.getAttribute("transform"));
          el.style.opacity = "0.4";
        }
        return;
      }
      const [dx, dy] = by ?? [0, 0];
      for (const el of w.mounted.parts.get(g.part) ?? []) {
        const own = el.getAttribute("transform");
        lifted.set(el, own);
        const copy = oldPlace(el);
        if (copy) left.push(copy); // before the lift: it stands where the part stood
        el.setAttribute("transform", lift(own, dx, dy));
      }
    },
    hint: "[data-pin], g.wire",
    pickUp: () => {
      const id = w.picked();
      return id === null ? null : mover.ofPart(id);
    },
    box(g) {
      if (g.kind === "end") return null;
      const live = (w.mounted.parts.get(g.part) ?? []).find((el) => el.classList.contains("part"));
      return live ? boxOfElement(w.svg, live as unknown as SVGGraphicsElement) : null;
    },
    tab: false,
    captureOnDown: false,
    reach: true,
  };
}

// Wire the drag onto a mounted picture; null when the picture holds nothing to snap to.
export function wireDrag(w: DragWire): { face(name: string): void; stepped(): void; held(): boolean } | null {
  if (w.scene.surface.kind === "breadboard") {
    const kit = breadboardKit(w);
    return kit && wire(w, kit);
  }
  const kit = perfboardKit(w);
  return kit && wire(w, kit);
}

function wire<G>(w: DragWire, kit: Kit<G>): { face(name: string): void; stepped(): void; held(): boolean } {
  const { svg, sheet } = w;
  const { snap, mover } = kit;
  const overlay = svg.ownerDocument.createElementNS(SVG_NAMESPACE, "g") as SVGGElement;
  overlay.setAttribute("aria-hidden", "true");
  overlay.setAttribute("class", "drag-marks");
  overlay.style.pointerEvents = "none";
  svg.appendChild(overlay);
  w.mounted.order.push(overlay); // the veil's redraw puts the children back in this order: the marks stay on top
  const reduced = (svg.ownerDocument.defaultView as Window).matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

  let face = "";
  let hover: G | null = null; // the thing under a mouse, when the drag is on
  let hinted = false; // the readout holds the shell's "go there to move" words
  let springing = 0;
  let spoken = "";
  let pressed: Pt | null = null; // where the press took the grab
  let before: string | null = null; // the pick as a key found it, before the picker acted on it

  const session = new DragSession<G>({
    mover,
    snap,
    runs: new DryRuns(w.runner, OPERATION),
    read: boardAnswer,
    base: () => ({ project: w.host.project(), surface: w.scene.surface.id, ...w.host.settings() }),
    labels: { grab: w.shell.grab, enter: w.shell.enter, checking: w.shell.checking, failed: w.shell.failed, holding: w.shell.holding },
    radius: MOUSE_REACH_PX,
    preview: (envelope, values) => w.host.preview(envelope, values),
    told: (words) => w.host.told?.(words),
    render: () => draw(),
    acted: () => w.strip(null),
  });
  const on = (): boolean => kit.active(face);

  const toPicture = (e: { clientX: number; clientY: number }): Pt | null => {
    const ctm = svg.getScreenCTM();
    if (!ctm) return null;
    if (kit.reach) snap.reach = mouseReach(ctm.a);
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(ctm.inverse());
    return [p.x, p.y];
  };
  const reachOf = (e: PointerEvent): number => (e.pointerType === "touch" ? TOUCH_REACH_PX : MOUSE_REACH_PX) / (svg.getScreenCTM()?.a || 1);

  // The rest preview's marks, made once for each answer; none once a build of them was refused.
  let made: { from: Preview; marks: Mark[] | null } | null = null;
  function restMarks(): Mark[] | null {
    const from = session.rest as Preview | null;
    if (!from) return null;
    if (made?.from !== from) made = { from, marks: restMarksOf(from) };
    return made.marks;
  }

  function render(band: Pt | null, ring: boolean): void {
    const grab = session.grab;
    const rest = session.state === "held" || session.state === "dropping" ? restMarks() : null;
    const carried = session.state === "held" || session.state === "dropping";
    const drawn = (rest: Mark[] | null): Element[] =>
      Array.from(safeGroup(svg.ownerDocument, dragMarks({
        pitch: snap.pitch,
        halo: session.state === "picked" && grab ? mover.halo(grab) : session.state === "idle" && hover ? mover.halo(hover) : null,
        band: grab && band ? { from: mover.anchors(grab), to: band } : null,
        ring: ring && session.pad && session.verdict === "ok" ? { at: session.pad.at, verdict: "ok" } : null, // a refused hole has the dashed outline, a waiting one the dot
        faint: carried && !rest ? session.faint : null, // the rest marks say where the wires go: no old path beside them
        rest,
        dot: session.asking ? session.pointer ?? session.pad?.at ?? null : null,
        refused: session.verdict === "refused" && grab ? kit.box?.(grab) ?? null : null,
        allowed: carried && grab && mover.allowed ? mover.allowed(grab).map((name) => snap.get(name)?.at).filter((p): p is Pt => !!p) : null, // a hole the snap does not know yet is skipped
      }), "").children);
    try {
      overlay.replaceChildren(...drawn(carried ? restMarks() : null)); // one build, its elements checked: a mark outside the vocabulary or a ghost that does not parse draws none of the rest
    } catch {
      if (made) made = { from: made.from, marks: null };
      overlay.replaceChildren(...drawn(null));
    }
  }

  function spring(from: Pt, anchors: Pt[], home: Pt): void {
    if (reduced) return render(null, false);
    const start = performance.now();
    const turn = ++springing;
    const frame = (now: number): void => {
      if (turn !== springing) return;
      const t = Math.min(1, (now - start) / SPRING_MS);
      const at: Pt = [from[0] + (home[0] - from[0]) * t, from[1] + (home[1] - from[1]) * t];
      if (t >= 1) return render(null, false);
      overlay.replaceChildren(...dragMarks({ pitch: snap.pitch, halo: null, band: { from: anchors, to: at }, ring: null, faint: null }).map((m) => build(svg.ownerDocument, m, "")));
      requestAnimationFrame(frame);
    };
    requestAnimationFrame(frame);
  }

  let last: { pointer: Pt | null; anchors: Pt[]; home: Pt } = { pointer: null, anchors: [], home: [0, 0] };
  function draw(): void {
    const trail = session.grab;
    const carried = session.state === "held" || session.state === "dropping";
    // the carry moves by how far the pad it rests on is from its own grab point, or, before it rests on a pad, how far the pointer went from the press
    const from = trail ? mover.anchors(trail)[0] : null;
    const to = session.pad?.at ?? null;
    const by: Pt | null = from && to ? [to[0] - from[0], to[1] - from[1]] : session.pointer && pressed ? [session.pointer[0] - pressed[0], session.pointer[1] - pressed[1]] : null;
    kit.ghost(carried ? trail : null, by);
    svg.style.touchAction = session.state === "held" ? "none" : "";
    svg.style.cursor = session.state === "held" || session.state === "dropping" ? "grabbing" : hover ? "grab" : "";
    sheet.dataset.drag = session.state;
    const text = session.words;
    if (text !== spoken) {
      spoken = text;
      tellDrag(w, text, session.state === "idle" && session.sprung && text !== "", session.verdict === "refused");
    }
    if (session.state === "held" || session.state === "dropping") {
      last = { pointer: session.pointer, anchors: trail ? mover.anchors(trail) : [], home: trail ? mover.home(trail) : [0, 0] };
      render(session.pointer, session.pad !== null);
    } else if (session.sprung && last.pointer && last.anchors.length > 0) {
      const { pointer, anchors, home } = last;
      last = { pointer: null, anchors: [], home: [0, 0] };
      spring(pointer as Pt, anchors, home);
    } else render(null, false);
  }

  svg.addEventListener("pointerdown", (e) => {
    if (!on() || e.button !== 0 || w.host.busy?.()) return;
    const at = toPicture(e);
    if (!at) return;
    if (session.state === "held" && e.pointerType === "touch") {
      // tap-tap: the second tap is the drop (a tap on no pad springs back)
      session.move(...at);
      session.up(...at);
      e.preventDefault();
    } else if (session.state === "idle" && ((pressed = at), session.down(...at, reachOf(e)))) {
      if (!sheet.hasAttribute("tabindex")) sheet.tabIndex = -1; // a breadboard's sheet is no tab stop, but it takes the focus for Esc and the arrows
      if (kit.captureOnDown && e.pointerType !== "touch") svg.setPointerCapture(e.pointerId);
      sheet.focus({ preventScroll: true }); // Escape and the arrows reach the sheet's keys; preventDefault below would not move the focus
      e.preventDefault();
    }
  });
  svg.addEventListener("pointermove", (e) => {
    const at = toPicture(e);
    if (!at) return;
    if (session.state === "held") {
      // captured at the first move, not at the press: a press and release on one thing is a click, which the picker hears on the part
      if (e.pointerType !== "touch" && !svg.hasPointerCapture(e.pointerId)) svg.setPointerCapture(e.pointerId);
      return session.move(...at);
    }
    if (!on() || e.pointerType === "touch" || session.state !== "idle") return;
    const over = mover.grabAt(at[0], at[1], reachOf(e));
    if (over !== hover) {
      if (over || hover) w.say(over ? thingLine(mover.label(over), w.shell.grab) : null, false, false); // a mouse on a trail reads its grab line
      hover = over;
      draw();
    }
  });
  svg.addEventListener("pointerup", (e) => {
    if (session.state !== "held" || e.pointerType === "touch") return;
    const at = toPicture(e);
    const box = svg.getBoundingClientRect();
    const inside = e.clientX >= box.left && e.clientX <= box.right && e.clientY >= box.top && e.clientY <= box.bottom;
    if (svg.hasPointerCapture(e.pointerId)) svg.releasePointerCapture(e.pointerId);
    if (at) session.up(...at, inside);
    else session.cancel();
  });
  svg.addEventListener("pointercancel", () => session.cancel());
  svg.addEventListener("pointerleave", () => {
    if (hover !== null && session.state === "idle") {
      w.say(null, false, false);
      hover = null;
      draw();
    }
  });
  // While the drag is off (a perfboard's front face, a breadboard's earlier step), a thing under the pointer says where to move it (the shell's words).
  svg.addEventListener("pointerover", (e) => {
    if (on() || e.pointerType === "touch") return;
    const onTrail = (e.target as Element | null)?.closest?.(kit.hint) != null;
    if (onTrail !== hinted) w.say(onTrail ? w.shell.back : null, false, false); // a part's hover words are the picker's, not to be cleared by this
    hinted = onTrail;
  });
  // onkeydown, not addEventListener: the sheet outlives a picture, and the next open replaces this handler
  svg.addEventListener("keydown", () => (before = w.picked()), true);
  sheet.onkeydown = (e) => {
    if (!on()) {
      // the drag is off here (a breadboard's earlier step): Enter on a part already picked says where to go to move it
      if (kit.pickUp && e.key === "Enter" && before !== null && before === w.picked()) {
        w.say(w.shell.back, false, false);
        hinted = true;
      }
      return;
    }
    if (w.host.busy?.()) return; // a Keep is out: the part stays where it is (P1577)
    if (kit.pickUp && (session.state === "idle" || session.state === "picked")) {
      // the picker owns the keys until a part it holds is picked up: Enter on a part that was already picked (D6), Esc to let go
      const grab = e.key === "Enter" && before !== null && before === w.picked() ? kit.pickUp() : null;
      if (grab !== null) session.pickUp(grab);
      else if (e.key !== "Escape") return;
    }
    if (session.key(e)) e.preventDefault();
  };

  return {
    held: () => session.state === "held" || session.state === "dropping",
    // The step changed: what is on screen changed with it, so a drag in the air ends and the hover is taken again.
    stepped(): void {
      if (hinted) w.say(null, false, false);
      hinted = false;
      session.cancel();
      session.forget();
      hover = null;
      draw();
    },
    // The face shown changed: the board is one tab stop only in the back face, and a drag does not outlive it.
    face(name: string): void {
      face = name;
      if (hinted) w.say(null, false, false);
      hinted = false;
      session.cancel();
      session.forget();
      hover = null;
      if (kit.tab && kit.active(name)) {
        sheet.tabIndex = 0;
        sheet.setAttribute("role", "group");
        sheet.setAttribute("aria-label", w.shell.grab);
      } else {
        sheet.removeAttribute("tabindex");
        sheet.removeAttribute("role");
        sheet.removeAttribute("aria-label");
      }
      draw();
    },
  };
}
