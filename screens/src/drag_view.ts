// The DOM half of the drag (P1636): turns pointer and key events on the picture into a DragSession's calls, and draws the session's state over the
// picture as one marks group (a teal halo and a hand on a trail, the ghost of the held one, the rubber band, the ring on a pad, the faint path).
// It writes no sentence: the words are the session's (spark's) or the shell's labels. Checked in Chrome, as `mount` and the marks are; the data half
// (`dragMarks`) is pure and tested by bun.
import { DragSession, DryRuns, HoleSnap, type Pad, type Pt, trailLine, type Verdict } from "./drag";
import type { OperationRunner } from "./operation_runner";
import { build, type Mark } from "./preview_marks";
import type { Scene } from "./scene";
import { type Trail, TrailMover } from "./trail_mover";
import { SVG_NAMESPACE } from "./svg_vocabulary";
import type { Mounted } from "./viewer";

export const TEAL = "#0F766E";
export const INK = "#15181D";
export const RED = "#B00020"; // the words under the board
export const RING_RED = "#F87171"; // the refused ring: 3:1 against the black board (WCAG 1.4.11)
export const HALO_WIDTH = 10;
export const MOUSE_REACH_PX = 12; // a hit stroke of 24 px
export const TOUCH_REACH_PX = 22; // and of 44 px
export const SPRING_MS = 150;

// What the host gives a drag: the project to run on, what a drop shows, and the settings the picture was drawn with.
export interface DragHost {
  project(): string | null;
  preview(envelope: Record<string, unknown>): void;
  settings(): Record<string, unknown>;
}

export interface MarksIn {
  pitch: number;
  halo: Pt[] | null; // the trail under the pointer, or the picked one
  band: { from: Pt[]; to: Pt } | null; // a held trail's two ends and the pointer
  ring: { at: Pt; verdict: Verdict | null } | null;
  faint: Pt[] | null;
}

const line = (a: Pt, b: Pt, stroke: string, extra: Record<string, string> = {}): Mark => ({
  name: "line",
  attrs: { x1: String(a[0]), y1: String(a[1]), x2: String(b[0]), y2: String(b[1]), stroke, "stroke-width": "1.5", "stroke-linecap": "round", ...extra },
});
const path = (points: Pt[], attrs: Record<string, string>): Mark => ({
  name: "polyline",
  attrs: { points: points.map((p) => p.join(",")).join(" "), fill: "none", "stroke-linejoin": "round", "stroke-linecap": "round", ...attrs },
});

// The marks of one state, in the spark SVG vocabulary: the ring is #15181D while a run is out, teal when the pad is allowed, red and crossed when refused.
export function dragMarks(m: MarksIn): Mark[] {
  const marks: Mark[] = [];
  if (m.halo) marks.push(path(m.halo, { stroke: TEAL, "stroke-width": String(HALO_WIDTH), "stroke-opacity": "0.45" }));
  if (m.faint) marks.push(path(m.faint, { stroke: TEAL, "stroke-width": "3", "stroke-opacity": "0.55" }));
  if (m.band) for (const from of m.band.from) marks.push(line(from, m.band.to, TEAL, { "stroke-dasharray": "4 3" }));
  if (m.ring) {
    const { at, verdict } = m.ring;
    const colour = verdict === "ok" ? TEAL : verdict === "refused" ? RING_RED : INK;
    const r = m.pitch * 0.75; // a ring of 1.5 pitches across
    marks.push({ name: "circle", attrs: { cx: String(at[0]), cy: String(at[1]), r: String(r), fill: "none", stroke: colour, "stroke-width": "1.5" } });
    if (verdict === "refused") {
      const d = r * 0.7;
      marks.push(line([at[0] - d, at[1] - d], [at[0] + d, at[1] + d], RING_RED), line([at[0] - d, at[1] + d], [at[0] + d, at[1] - d], RING_RED));
    }
  }
  return marks;
}

// The shell's words (data-* on #sheet): never the App's.
export interface DragShell {
  grab: string;
  back: string;
  enter: string;
  checking: string;
  failed: string;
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
  say: (text: string | null, loud: boolean, refused: boolean) => void; // the readout: null gives it back to the pick's line
}

// Wire the drag onto a mounted perfboard picture; null when the picture holds no back-face pad to snap to.
export function wireDrag(w: DragWire): { face(name: string): void; stepped(): void } | null {
  const { svg, sheet } = w;
  const pads: Pad[] = [...svg.querySelectorAll<SVGCircleElement>('g[data-face="back"] circle[data-hole]')].map((c) => ({
    name: c.dataset.hole as string,
    at: [Number(c.getAttribute("cx")), Number(c.getAttribute("cy"))],
  }));
  if (pads.length === 0) return null;
  const subjects = new Map<number, string>();
  for (const g of svg.querySelectorAll<SVGGElement>('g[data-face="back"] g.trail[data-ends]')) subjects.set(Number(g.dataset.step), g.dataset.ends as string);
  const snap = new HoleSnap(pads);
  const mover = new TrailMover(w.scene.joins ?? [], snap, subjects, w.shown);
  const overlay = svg.ownerDocument.createElementNS(SVG_NAMESPACE, "g") as SVGGElement;
  overlay.setAttribute("aria-hidden", "true");
  overlay.setAttribute("class", "drag-marks");
  overlay.style.pointerEvents = "none";
  svg.appendChild(overlay);
  w.mounted.order.push(overlay); // the veil's redraw puts the children back in this order: the marks stay on top
  const reduced = (svg.ownerDocument.defaultView as Window).matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;

  let face = "";
  let hover: Trail | null = null; // the trail under a mouse, in the back face
  let hinted = false; // the readout holds the shell's "show the back face" words
  let springing = 0;
  let spoken = "";
  let held: SVGGElement | null = null; // the back group of the held trail, shown as the ghost

  const session = new DragSession<Trail>({
    mover,
    snap,
    runs: new DryRuns(w.runner),
    base: () => ({ project: w.host.project(), surface: w.scene.surface.id, ...w.host.settings() }),
    labels: { grab: w.shell.grab, enter: w.shell.enter, checking: w.shell.checking, failed: w.shell.failed },
    radius: MOUSE_REACH_PX,
    preview: (envelope) => w.host.preview(envelope),
    render: () => draw(),
  });

  const toPicture = (e: { clientX: number; clientY: number }): Pt | null => {
    const ctm = svg.getScreenCTM();
    if (!ctm) return null;
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(ctm.inverse());
    return [p.x, p.y];
  };
  const reachOf = (e: PointerEvent): number => (e.pointerType === "touch" ? TOUCH_REACH_PX : MOUSE_REACH_PX) / (svg.getScreenCTM()?.a || 1);

  function render(band: Pt | null, ring: boolean): void {
    const trail = session.grab as Trail | null;
    const marks = dragMarks({
      pitch: snap.pitch,
      halo: session.state === "picked" && trail ? trail.points : session.state === "idle" ? (hover?.points ?? null) : null,
      band: trail && band ? { from: mover.anchors(trail), to: band } : null,
      ring: ring && session.pad ? { at: session.pad.at, verdict: session.verdict } : null,
      faint: session.state === "held" || session.state === "dropping" ? session.faint : null,
    });
    overlay.replaceChildren(...marks.map((m) => build(svg.ownerDocument, m, "")));
  }

  function spring(from: Pt, anchors: Pt[]): void {
    if (reduced) return render(null, false);
    const start = performance.now();
    const turn = ++springing;
    const frame = (now: number): void => {
      if (turn !== springing) return;
      const t = Math.min(1, (now - start) / SPRING_MS);
      const at: Pt = [from[0] + (anchors[0][0] - from[0]) * t, from[1] + (anchors[0][1] - from[1]) * t];
      if (t >= 1) return render(null, false);
      overlay.replaceChildren(...dragMarks({ pitch: snap.pitch, halo: null, band: { from: anchors, to: at }, ring: null, faint: null }).map((m) => build(svg.ownerDocument, m, "")));
      requestAnimationFrame(frame);
    };
    requestAnimationFrame(frame);
  }

  let last: { pointer: Pt | null; anchors: Pt[] } = { pointer: null, anchors: [] };
  function draw(): void {
    const trail = session.grab as Trail | null;
    const wasHeld = held;
    const nowHeld = (session.state === "held" || session.state === "dropping") && trail
      ? svg.querySelector<SVGGElement>(`g[data-face="back"] g.trail[data-step="${trail.step}"]`)
      : null;
    if (wasHeld && wasHeld !== nowHeld) wasHeld.style.opacity = "";
    if (nowHeld) nowHeld.style.opacity = "0.4";
    held = nowHeld;
    svg.style.touchAction = session.state === "held" ? "none" : "";
    svg.style.cursor = session.state === "held" || session.state === "dropping" ? "grabbing" : hover ? "grab" : "";
    sheet.dataset.drag = session.state;
    const text = session.words;
    if (text !== spoken) {
      spoken = text;
      w.say(text === "" ? null : text, true, session.verdict === "refused" || (session.state === "idle" && session.sprung && text !== ""));
    }
    if (session.state === "held" || session.state === "dropping") {
      last = { pointer: session.pointer, anchors: trail ? mover.anchors(trail) : [] };
      render(session.pointer, session.pad !== null);
    } else if (session.sprung && last.pointer && last.anchors.length > 0) {
      const { pointer, anchors } = last;
      last = { pointer: null, anchors: [] };
      spring(pointer as Pt, anchors);
    } else render(null, false);
  }

  svg.addEventListener("pointerdown", (e) => {
    if (face !== "back" || e.button !== 0) return;
    const at = toPicture(e);
    if (!at) return;
    if (session.state === "held" && e.pointerType === "touch") {
      // tap-tap: the second tap is the drop (a tap on no pad springs back)
      session.move(...at);
      session.up(...at);
      e.preventDefault();
    } else if (session.state === "idle" && session.down(...at, reachOf(e))) {
      if (e.pointerType !== "touch") svg.setPointerCapture(e.pointerId);
      sheet.focus({ preventScroll: true }); // Escape and the arrows reach the sheet's keys; preventDefault below would not move the focus
      e.preventDefault();
    }
  });
  svg.addEventListener("pointermove", (e) => {
    const at = toPicture(e);
    if (!at) return;
    if (session.state === "held") return session.move(...at);
    if (face !== "back" || e.pointerType === "touch" || session.state !== "idle") return;
    const over = mover.grabAt(at[0], at[1], reachOf(e));
    if (over !== hover) {
      if (over || hover) w.say(over ? trailLine(mover.label(over), w.shell.grab) : null, false, false); // a mouse on a trail reads its grab line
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
  // In both faces and the front, a trail under the pointer says where to move it (the shell's words).
  svg.addEventListener("pointerover", (e) => {
    if (face === "back" || e.pointerType === "touch") return;
    const onTrail = (e.target as Element | null)?.closest?.("g.trail[data-ends]") != null;
    if (onTrail !== hinted) w.say(onTrail ? w.shell.back : null, false, false); // a part's hover words are the picker's, not to be cleared by this
    hinted = onTrail;
  });
  // onkeydown, not addEventListener: the sheet outlives a picture, and the next open replaces this handler
  sheet.onkeydown = (e) => {
    if (face === "back" && session.key(e)) e.preventDefault();
  };

  return {
    // The step changed: what is on screen changed with it, so a drag in the air ends and the hover is taken again.
    stepped(): void {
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
      const back = name === "back";
      if (back) {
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
