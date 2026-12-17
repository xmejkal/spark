// The drag of a move on a board (P1636, shared with P1637): no DOM. A person picks a thing up (a trail), carries it over the board's pads and
// drops it; each pad it rests on is a dry run of spark's own `edit-layout-preview`, and a drop on an allowed pad hands spark's answer to
// the shell, which draws it as any preview. The App decides nothing: it snaps to the nearest pad, calls, and shows Python's words. A `Mover`
// is the Strategy of one kind of board (what is grabbed, which holes it owns, which call a drop makes); the session, the snap and the dry
// runs are the same for every board.
import { findingWords } from "./envelope";
import { type Preview, previewOf, tellOf } from "./move_envelope";
import type { Pad, Pt } from "./faces";
import type { OperationRunner, RunResult } from "./operation_runner";

export type { Pad, Pt };

// The pads of a board face, by the nearest to a point. The pitch is read from the pads (the shortest gap between two), never held here.
export class HoleSnap {
  pitch = 0;
  reach = 0; // the least a pointer's hit may reach, in the picture's units: a board whose half pitch is a few px still takes a 12 px hit
  pads: Pad[] = [];
  private byName = new Map<string, Pad>();

  constructor(pads: Pad[]) {
    this.set(pads);
  }

  // Every pad of the board, once they are known (a breadboard's free holes arrive after the picture).
  set(pads: Pad[]): void {
    this.pads = pads;
    this.byName.clear();
    let best = Infinity;
    for (let i = 0; i < pads.length; i++) {
      this.byName.set(pads[i].name, pads[i]);
      for (let j = i + 1; j < pads.length; j++) {
        const d = Math.hypot(pads[i].at[0] - pads[j].at[0], pads[i].at[1] - pads[j].at[1]);
        if (d > 0 && d < best) best = d;
      }
    }
    this.pitch = Number.isFinite(best) ? best : 0;
  }

  get(name: string): Pad | null {
    return this.byName.get(name) ?? null;
  }

  // The pad nearest to (x, y) when it lies within half a pitch, or `reach` if that is more; else null.
  nearest(x: number, y: number): Pad | null {
    let found: Pad | null = null;
    let best = Math.max(this.pitch / 2, this.reach);
    for (const pad of this.pads) {
      const d = Math.hypot(pad.at[0] - x, pad.at[1] - y);
      if (d <= best) {
        best = d;
        found = pad;
      }
    }
    return found;
  }

  // The pad `n` pitches from `from` in the direction (dx, dy) on the picture; `from` itself when none lies there.
  step(from: Pad, dx: number, dy: number, n: number): Pad {
    return this.nearest(from.at[0] + dx * this.pitch * n, from.at[1] + dy * this.pitch * n) ?? from;
  }

  // The nearest pad within 45 degrees of the direction (dx, dy), `n` times over: a breadboard's holes sit on one grid with a trench and rails
  // between, so a step goes to the next hole that way and not to the spot a pitch away. `from` itself when none lies that way.
  cone(from: Pad, dx: number, dy: number, n: number): Pad {
    let at = from;
    for (let i = 0; i < n; i++) {
      let next: Pad | null = null;
      let best = Infinity;
      for (const pad of this.pads) {
        const [vx, vy] = [pad.at[0] - at.at[0], pad.at[1] - at.at[1]];
        const d = Math.hypot(vx, vy);
        if (d === 0 || (vx * dx + vy * dy) / d < Math.SQRT1_2 - 1e-9) continue;
        if (d < best) {
          best = d;
          next = pad;
        }
      }
      if (next === null) break;
      at = next;
    }
    return at;
  }
}

// What a drag needs of a kind of board; `G` is what is grabbed.
export interface Mover<G> {
  all(): G[]; // every grabbable thing, in the order the arrow keys walk
  grabAt(x: number, y: number, r: number): G | null;
  key(g: G): string;
  label(g: G): string; // the words the picture holds for it (data-ends): never composed here
  anchors(g: G): Pt[]; // the points the rubber band runs from
  own(g: G): string[]; // the holes it already holds: a drop there asks nothing
  start(g: G): string; // the hole a keyboard drag starts on
  values(g: G, hole: string): Record<string, unknown>; // the call's own values for a drop on `hole`
  after(g: G, envelope: Record<string, unknown>): Pt[] | null; // the path the answer's picture gives it, for the faint line
  halo(g: G): Pt[]; // the line the halo runs along
  step?(g: G, from: Pad, dx: number, dy: number, n: number): Pad; // the keyboard's step, when not HoleSnap.step
  holding?(g: G, template: string, hole: string): string; // the shell's words for a keyboard carry over `hole`, its names filled in
  home(g: G): Pt; // where a refused drop springs back to
  allowed?(g: G): string[]; // the holes it may be dropped on: Python's list (a scene fact), never computed here (P1746)
}

export interface Clock {
  set(fn: () => void, ms: number): unknown;
  clear(handle: unknown): void;
}
export const realClock: Clock = { set: (fn, ms) => setTimeout(fn, ms), clear: (h) => clearTimeout(h as ReturnType<typeof setTimeout>) };

export const OPERATION = "edit-layout-preview";
export const REST_MS = 250; // the pointer rests this long on a hole before spark is asked (P1706, the PO)

// The dry runs of a drag: after a pause on a pad, one run at a time and at most one waiting, the latest pad (the others are dropped); an answer is
// kept by its key, so a drop on the pad the hover checked asks nothing again; `cancel` drops the waiting run and the answer of a run still out.
export class DryRuns {
  private cache = new Map<string, RunResult>();
  private flight = new Map<string, Promise<RunResult>>();
  private waiting: { key: string; values: Record<string, unknown>; done: (r: RunResult) => void } | null = null;
  private timer: unknown = null;
  private busy = false;
  private epoch = 0; // an answer is told only while its ask is the latest
  private token = 0; // the run out now; a cancel makes it old

  constructor(private runner: OperationRunner, private clock: Clock = realClock, private pause = REST_MS) {}

  cached(key: string): RunResult | null {
    return this.cache.get(key) ?? null;
  }

  // The answer of one call, from the cache or the run already out for this key, else a new run.
  result(key: string, values: Record<string, unknown>): Promise<RunResult> {
    const hit = this.cache.get(key);
    if (hit) return Promise.resolve(hit);
    const out = this.flight.get(key);
    if (out) return out;
    // a runner that throws at once is a run that failed, never a run that stays out
    const run = new Promise<RunResult>((go) => go(this.runner.run(OPERATION, values)))
      .catch((): RunResult => ({ ok: false, refused: false, finding: null }))
      .then((r) => {
        this.flight.delete(key);
        if (r.ok) this.cache.set(key, r);
        return r;
      });
    this.flight.set(key, run);
    return run;
  }

  // Ask after the pause; `started` is called when the pause ends (the rest, whether or not a run is out), `done` hears the answer unless `cancel` or a later `ask` came first.
  ask(key: string, values: Record<string, unknown>, done: (r: RunResult) => void, started?: () => void): void {
    this.drop();
    const hit = this.cache.get(key);
    if (hit) return done(hit);
    this.waiting = { key, values, done };
    this.timer = this.clock.set(() => {
      this.timer = null;
      started?.();
      this.pump();
    }, this.pause);
  }

  private pump(): void {
    if (this.busy || !this.waiting) return;
    const { key, values, done } = this.waiting;
    this.waiting = null;
    this.busy = true;
    const token = this.token;
    const epoch = this.epoch;
    void this.result(key, values).then((r) => {
      if (token !== this.token) return; // a cancel came first: this run is no longer the one out, and it frees nothing
      this.busy = false;
      if (epoch === this.epoch) done(r);
      if (this.timer === null) this.pump();
    });
  }

  private drop(): void {
    if (this.timer !== null) this.clock.clear(this.timer);
    this.timer = null;
    this.waiting = null;
    this.epoch++;
  }

  // The asker moved to another pad: the waiting run and any answer to come are dropped, but the run out keeps its place (one at a time).
  supersede(): void {
    this.drop();
  }

  // The drag ended: as `supersede`, and the run out is no longer the one out, so a run that never settles blocks no later pad.
  cancel(): void {
    this.drop();
    this.busy = false;
    this.token++;
  }
}

// A trail's line in the readout: the picture's own words for it first, with its stop, then the shell's labels (never composed here).
export const trailLine = (words: string, ...labels: string[]): string => [`${words}.`, ...labels].join(" ");

export type DragState = "idle" | "picked" | "held" | "dropping";
export type Verdict = "checking" | "ok" | "refused";

// The shell's words: its own labels, never the App's.
export interface DragLabels {
  grab: string; // a trail's line is `grab` and the picture's words for it
  enter: string; // the keyboard pick's line ends with this
  checking: string; // "Through {pad}, checking": the session fills in the pad's name only
  failed: string; // a run that could not run and said nothing
  holding?: string; // a keyboard carry over a hole: "Holding {part} by pin {pin}. Over {hole}: checking. ..." (a breadboard's)
}

export interface DragDeps<G> {
  mover: Mover<G>;
  snap: HoleSnap;
  runs: DryRuns;
  base: () => Record<string, unknown>; // the call's values that are not the move's: project, surface, settings
  labels: DragLabels;
  radius: number; // a grab's reach, in the picture's units; a pointer press may bring its own
  preview: (envelope: Record<string, unknown>, values: Record<string, unknown>) => void; // an allowed drop: draw spark's answer, with the values of the call that made it (Keep resends them, P1577)
  told?: (words: string) => void; // after each drop, once its answer is drawn: spark's words for Claude (an allowed drop's, or a refusal's)
  render: () => void; // the session changed
  acted?: () => void; // the person's next action or a redraw (a grab, a pick, a step, a face, a new picture): the words of a refused drop are old (P1746)
}

const ARROWS: Record<string, Pt> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
const SHIFT_PADS = 5;

// One drag at a time. Its fields are what a view draws.
export class DragSession<G> {
  state: DragState = "idle";
  grab: G | null = null;
  pad: Pad | null = null; // the pad the carry rests on
  verdict: Verdict | null = null;
  words = ""; // the readout: spark's words, or the shell's
  pointer: Pt | null = null;
  faint: Pt[] | null = null; // the path spark's answer gives the grab over `pad`
  rest: Preview | null = null; // spark's preview for the hole the pointer rests on: the view draws its marks (P1706)
  asking = false; // the pointer has rested and the answer is not in: the view shows the waiting dot
  sprung = false; // the last drag ended with the thing springing back
  private byKeys = false;
  private turn = 0;

  constructor(private d: DragDeps<G>) {}

  private pickWords(g: G): string {
    return trailLine(this.d.mover.label(g), this.d.labels.grab, this.d.labels.enter);
  }

  private holdWords(): string {
    return trailLine(this.d.mover.label(this.grab as G), this.d.labels.grab);
  }

  private reset(): void {
    this.pad = null;
    this.verdict = null;
    this.pointer = null;
    this.faint = null;
    this.rest = null;
    this.asking = false;
    this.words = "";
  }

  private end(sprung: boolean): void {
    this.turn++;
    this.d.runs.cancel();
    this.state = "idle";
    this.grab = null;
    this.byKeys = false;
    this.reset();
    this.sprung = sprung;
    this.d.render();
  }

  // Pointer: down on a thing picks it up and holds it.
  down(x: number, y: number, reach = this.d.radius): boolean {
    if (this.state !== "idle") return false;
    const grab = this.d.mover.grabAt(x, y, reach);
    if (grab === null) return false;
    this.d.acted?.();
    this.grab = grab;
    this.state = "held";
    this.sprung = false;
    this.byKeys = false;
    this.reset();
    this.pointer = [x, y];
    this.d.render();
    return true;
  }

  move(x: number, y: number): void {
    if (this.state !== "held") return;
    this.pointer = [x, y];
    this.over(this.d.snap.nearest(x, y));
  }

  // Pointer up: a drop on a pad that is not the grab's own, else it springs back with no run. A release outside the board is `up(…, false)`.
  up(x: number, y: number, inside = true): void {
    if (this.state !== "held") return;
    const pad = inside ? this.d.snap.nearest(x, y) : null;
    if (pad === null || this.isOwn(pad)) return this.end(true);
    void this.drop(pad);
  }

  cancel(): void {
    if (this.state !== "idle") this.end(this.state === "held" || this.state === "dropping");
  }

  // A step or a face change: what the last drag left (a refusal's words and its red mark) is old. A drag in the air is `cancel`'s.
  forget(): void {
    this.d.acted?.(); // unconditional: a redraw made a new session, and the strip may still show the old one's refusal
    if (this.state !== "idle" || (this.words === "" && !this.sprung)) return;
    this.reset();
    this.sprung = false;
    this.d.render();
  }

  // Pick up a thing already picked elsewhere (the picker's part): the keys then go on as for any picked thing (D6).
  pickUp(g: G): void {
    if (this.state !== "idle" && this.state !== "picked") return;
    this.d.acted?.();
    this.grab = g;
    this.state = "picked";
    this.sprung = false;
    this.reset();
    this.words = this.pickWords(g);
    this.d.render();
  }

  private isOwn(pad: Pad): boolean {
    return this.d.mover.own(this.grab as G).includes(pad.name);
  }

  private call(pad: Pad): { key: string; values: Record<string, unknown> } {
    const grab = this.grab as G;
    return { key: `${this.d.mover.key(grab)}>${pad.name}`, values: { ...this.d.base(), ...this.d.mover.values(grab, pad.name) } };
  }

  private over(pad: Pad | null): void {
    if (pad?.name === this.pad?.name) return;
    this.d.runs.supersede();
    this.clearOver();
    this.pad = pad;
    if (pad !== null && this.isOwn(pad)) this.words = this.holdWords(); // no check runs on its own pad: the readout keeps the grab line
    if (pad !== null && !this.isOwn(pad)) {
      const { key, values } = this.call(pad);
      const turn = this.turn;
      this.verdict = "checking";
      const { holding } = this.d.labels;
      this.words = this.byKeys && holding && this.d.mover.holding ? this.d.mover.holding(this.grab as G, holding, pad.name) : this.d.labels.checking.replace("{pad}", pad.name);
      const current = (): boolean => turn === this.turn && this.state === "held" && this.pad?.name === pad.name;
      this.d.runs.ask(key, values, (r) => current() && this.answered(r), () => {
        if (!current()) return;
        this.asking = true;
        this.d.render();
      });
    }
    this.d.render();
  }

  private clearOver(): void {
    this.verdict = null;
    this.faint = null;
    this.rest = null;
    this.asking = false;
    this.words = "";
  }

  // What a run's answer says: an ok run of an ok envelope is allowed, with the preview's words and its faint path; any other is refused.
  private answered(r: RunResult): void {
    const grab = this.grab as G;
    this.asking = false;
    this.rest = null;
    if (r.ok && r.structured.status === "ok") {
      this.verdict = "ok";
      let words = "";
      try {
        const preview = previewOf(r.structured);
        words = preview?.words ?? "";
        this.rest = preview;
      } catch {
        /* a preview that does not fit has no words here: the drop draws or refuses it */
      }
      this.words = words;
      this.faint = this.d.mover.after(grab, r.structured);
    } else {
      this.verdict = "refused";
      this.faint = null;
      this.words = (r.ok ? findingWords(r.structured) : r.finding) ?? this.d.labels.failed;
    }
    this.d.render();
  }

  private async drop(pad: Pad): Promise<void> {
    const { key, values } = this.call(pad);
    const turn = ++this.turn;
    this.d.runs.cancel();
    this.state = "dropping";
    this.pad = pad;
    this.d.render();
    const r = await this.d.runs.result(key, values);
    if (turn !== this.turn) return; // cancelled while the run was out
    if (r.ok && r.structured.status === "ok") {
      const envelope = r.structured;
      const told = tellOf(envelope);
      this.end(false);
      this.d.preview(envelope, values);
      if (told !== null) this.d.told?.(told);
    } else {
      const finding = r.ok ? findingWords(r.structured) : r.finding; // only spark's words go to Claude, never the shell's failed label
      this.answered(r);
      const words = this.words;
      this.end(true);
      this.words = words; // the refusal's words stay in the readout
      this.d.render();
      if (finding !== null) this.d.told?.(finding);
    }
  }

  // Keys. Arrows pick the previous or next thing; Enter picks it up (on its middle hole) and then drops it; arrows then move it one pad, Shift five;
  // Esc backs out one level. True when the key was the drag's.
  key(e: { key: string; shiftKey?: boolean }): boolean {
    const { mover } = this.d;
    const all = mover.all();
    if (e.key === "Escape") {
      if (this.state === "idle") return false;
      if (this.state === "held" && this.byKeys) {
        this.d.runs.cancel();
        this.turn++;
        this.state = "picked";
        this.byKeys = false;
        this.reset();
        this.words = this.pickWords(this.grab as G);
        this.d.render();
      } else this.end(this.state !== "picked");
      return true;
    }
    if (this.state === "dropping") return false;
    if (e.key === "Enter") {
      if (this.state === "picked") {
        const pad = this.d.snap.get(mover.start(this.grab as G));
        if (pad === null) return true;
        this.d.acted?.();
        this.state = "held";
        this.byKeys = true;
        this.sprung = false;
        this.reset();
        this.words = this.holdWords();
        this.pointer = pad.at;
        this.pad = pad;
        this.d.render();
        return true;
      }
      if (this.state === "held" && this.pad !== null && !this.isOwn(this.pad)) void this.drop(this.pad);
      return this.state === "held";
    }
    const dir = ARROWS[e.key];
    if (!dir) return false;
    if (this.state === "held") {
      if (!this.byKeys || this.pad === null) return false;
      const n = e.shiftKey ? SHIFT_PADS : 1;
      const grab = this.grab as G;
      const pad = mover.step ? mover.step(grab, this.pad, dir[0], dir[1], n) : this.d.snap.step(this.pad, dir[0], dir[1], n);
      this.pointer = pad.at;
      this.pad = null; // `over` sees a new pad even when the step did not move
      this.over(pad);
      return true;
    }
    if (all.length === 0) return false;
    const at = this.grab === null ? -1 : all.findIndex((g) => mover.key(g) === mover.key(this.grab as G));
    const forward = dir[0] + dir[1] > 0;
    const next = at < 0 ? (forward ? 0 : all.length - 1) : (at + (forward ? 1 : -1) + all.length) % all.length;
    this.d.acted?.(); // a pick by the arrow keys is the person's next action (the P1746 review)
    this.grab = all[next];
    this.state = "picked";
    this.sprung = false;
    this.reset();
    this.words = this.pickWords(all[next]);
    this.d.render();
    return true;
  }
}
