// The drag of a thing over the named places of a drawing: no DOM. A person picks a thing up, carries it and drops it; each place that it rests on is
// a dry run of the app's own Operation, and a drop on an allowed place hands the answer on. Nothing here decides: it snaps to the nearest place,
// asks, and shows the app's words. A `Mover` is the Strategy of one kind of drawing (what is grabbed, where it is, which call a drop makes); the
// session, the snap and the dry runs are the same for every drawing. drag_view.ts draws it on an app's SVG.
// First built for Spark's boards, and moved here from it.
import { findingWords } from "./envelope";
import type { OperationRunner, RunResult } from "./operation_runner";

export type Pt = [number, number];
export interface Place {
  name: string;
  at: Pt; // in the drawing's own units
  box?: [x: number, y: number, width: number, height: number]; // a place that is an area, such as a cell of a board
}

// The places of a drawing, by the nearest to a point. The pitch is read from the places (the shortest gap between two), never held here.
export class PlaceSnap {
  pitch = 0;
  reach = 0; // the least a pointer's hit may reach, in the drawing's units
  places: Place[] = [];
  private byName = new Map<string, Place>();

  constructor(places: Place[]) {
    this.set(places);
  }

  set(places: Place[]): void {
    this.places = places;
    this.byName.clear();
    let best = Infinity;
    for (let i = 0; i < places.length; i++) {
      this.byName.set(places[i].name, places[i]);
      for (let j = i + 1; j < places.length; j++) {
        const d = Math.hypot(places[i].at[0] - places[j].at[0], places[i].at[1] - places[j].at[1]);
        if (d > 0 && d < best) best = d;
      }
    }
    this.pitch = Number.isFinite(best) ? best : 0;
  }

  get(name: string): Place | null {
    return this.byName.get(name) ?? null;
  }

  // The place nearest to (x, y) when it lies within half a pitch, or `reach` if that is more; else null. Where places are areas: the smallest one that holds the point.
  nearest(x: number, y: number): Place | null {
    let found: Place | null = null;
    if (this.places.some((place) => place.box)) {
      for (const place of this.places) {
        const [left, top, width, height] = place.box ?? [NaN, NaN, NaN, NaN];
        if (x >= left && x <= left + width && y >= top && y <= top + height && (!found || width * height < found.box![2] * found.box![3])) found = place;
      }
      return found;
    }
    let best = Math.max(this.pitch / 2, this.reach);
    for (const place of this.places) {
      const d = Math.hypot(place.at[0] - x, place.at[1] - y);
      if (d <= best) {
        best = d;
        found = place;
      }
    }
    return found;
  }

  // The place `n` pitches from `from` in the direction (dx, dy); `from` itself when none lies there. For places on one even grid.
  step(from: Place, dx: number, dy: number, n: number): Place {
    return this.nearest(from.at[0] + dx * this.pitch * n, from.at[1] + dy * this.pitch * n) ?? from;
  }

  // The nearest place within 45 degrees of the direction (dx, dy), `n` times over, so that a step goes to the next place that way
  // however unevenly the places lie. `from` itself when none lies that way.
  cone(from: Place, dx: number, dy: number, n: number): Place {
    let at = from;
    for (let i = 0; i < n; i++) {
      let next: Place | null = null;
      let best = Infinity;
      for (const place of this.places) {
        const [vx, vy] = [place.at[0] - at.at[0], place.at[1] - at.at[1]];
        const d = Math.hypot(vx, vy);
        if (d === 0 || (vx * dx + vy * dy) / d < Math.SQRT1_2 - 1e-9) continue;
        if (d < best) {
          best = d;
          next = place;
        }
      }
      if (next === null) break;
      at = next;
    }
    return at;
  }
}

// What a drag needs of a kind of drawing; `G` is what is grabbed.
export interface Mover<G> {
  all(): G[]; // every thing that can be grabbed, in the order the arrow keys walk
  grabAt(x: number, y: number, r: number): G | null;
  key(g: G): string;
  label(g: G): string; // the drawing's own words for it: never composed here
  own(g: G): string[]; // the places it holds already: a drop there asks nothing
  start(g: G): string; // the place a keyboard drag starts on
  values(g: G, place: string): Record<string, unknown>; // the call's own values for a drop on `place`
  after?(g: G, answer: Record<string, unknown>): Pt[] | null; // the path the answer's drawing gives it, for a faint line
  step?(g: G, from: Place, dx: number, dy: number, n: number): Place; // the keyboard's step, when not PlaceSnap.cone
  holding?(g: G, template: string, place: string): string; // the words for a keyboard carry over `place`, its names filled in
}

export interface Clock {
  set(fn: () => void, ms: number): unknown;
  clear(handle: unknown): void;
}
export const realClock: Clock = { set: (fn, ms) => setTimeout(fn, ms), clear: (h) => clearTimeout(h as ReturnType<typeof setTimeout>) };

export const REST_MS = 250; // the pointer rests this long on a place before the app is asked

// The dry runs of a drag: after a pause on a place, one run of `op` at a time and at most one waiting, the latest place (the others are dropped);
// an answer is kept by its key, so a drop on the place the hover checked asks nothing again; `cancel` drops the waiting run and the answer of a run
// still out. An answer is kept as long as this object is, so make a new one when the drawing changes.
export class DryRuns {
  private cache = new Map<string, RunResult>();
  private flight = new Map<string, Promise<RunResult>>();
  private waiting: { key: string; values: Record<string, unknown>; done: (r: RunResult) => void } | null = null;
  private timer: unknown = null;
  private busy = false;
  private epoch = 0; // an answer is told only while its ask is the latest
  private token = 0; // the run out now; a cancel makes it old

  constructor(private runner: OperationRunner, private op: string, private clock: Clock = realClock, private pause = REST_MS) {}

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
    const run = new Promise<RunResult>((go) => go(this.runner.run(this.op, values)))
      .catch((): RunResult => ({ ok: false, refused: false, finding: null }))
      .then((r) => {
        this.flight.delete(key);
        if (r.ok) this.cache.set(key, r);
        return r;
      });
    this.flight.set(key, run);
    return run;
  }

  // Ask after the pause; `started` is called when the pause ends (whether or not a run is out), `done` hears the answer unless `cancel` or a later `ask` came first.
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

  // The asker moved to another place: the waiting run and any answer to come are dropped, but the run out keeps its place (one at a time).
  supersede(): void {
    this.drop();
  }

  // The drag ended: as `supersede`, and the run out is no longer the one out, so a run that never settles blocks no later place.
  cancel(): void {
    this.drop();
    this.busy = false;
    this.token++;
  }
}

// What a dry run's answer says of a drop.
export interface Answer {
  ok: boolean;
  words: string | null; // the app's words: that it may go there, or why not
  rest?: unknown; // the app's preview of the drop, for the view's marks while the pointer rests
  tell?: string | null; // the app's words for the chat's model after an allowed drop
}

// The answer of an Operation whose ok envelope has `data.words`, and whose refusal is a finding.
export const readAnswer = (r: RunResult): Answer => {
  if (r.ok && r.structured.status === "ok") return { ok: true, words: (r.structured.data as { words?: string } | null)?.words ?? "" };
  return { ok: false, words: r.ok ? findingWords(r.structured) : r.finding };
};

// A thing's line in the readout: the drawing's own words for it first, with a stop, then the view's labels.
export const thingLine = (words: string, ...labels: string[]): string => [`${words}.`, ...labels].join(" ");

export type DragState = "idle" | "picked" | "held" | "dropping";
export type Verdict = "checking" | "ok" | "refused";

// The view's words: its own labels, never the app's.
export interface DragLabels {
  grab: string; // a thing's line is the drawing's words for it and `grab`
  enter: string; // the keyboard pick's line ends with this
  checking: string; // "Over {place}, checking": the session fills in the place's name only
  failed: string; // a run that could not run and said nothing
  holding?: string; // a keyboard carry over a place, filled in by `Mover.holding`
}

export interface DragDeps<G> {
  mover: Mover<G>;
  snap: PlaceSnap;
  runs: DryRuns;
  base: () => Record<string, unknown>; // the call's values that are not the move's: which drawing
  labels: DragLabels;
  radius: number; // a grab's reach, in the drawing's units; a press may bring its own
  preview: (answer: Record<string, unknown>, values: Record<string, unknown>) => void; // an allowed drop, with the values of the call that asked
  told?: (words: string) => void; // after each drop: the app's words for the chat's model (an allowed drop's, or a refusal's)
  render: () => void; // the session changed
  acted?: () => void; // the person's next action (a grab, a pick): the words of a refused drop are old
  read?: (r: RunResult) => Answer; // else `readAnswer`
}

const ARROWS: Record<string, Pt> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
const SHIFT_PLACES = 5;

// One drag at a time. Its fields are what a view draws.
export class DragSession<G> {
  state: DragState = "idle";
  grab: G | null = null;
  pad: Place | null = null; // the place the carry rests on
  verdict: Verdict | null = null;
  words = ""; // the readout: the app's words, or the view's
  pointer: Pt | null = null;
  faint: Pt[] | null = null; // the path the answer gives the grab over `pad`
  rest: unknown = null; // the app's preview for the place the pointer rests on
  asking = false; // the pointer has rested and the answer is not in: the view shows the waiting dot
  sprung = false; // the last drag ended with the thing springing back
  missed: Place | null = null; // the place that the app refused at the last drop, while its words stand
  private byKeys = false;
  private turn = 0;

  constructor(private d: DragDeps<G>) {}

  private pickWords(g: G): string {
    return thingLine(this.d.mover.label(g), this.d.labels.grab, this.d.labels.enter);
  }

  private holdWords(): string {
    return thingLine(this.d.mover.label(this.grab as G), this.d.labels.grab);
  }

  private read(r: RunResult): Answer {
    return (this.d.read ?? readAnswer)(r);
  }

  private reset(): void {
    this.missed = null;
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
    this.hold(grab, [x, y]);
    return true;
  }

  // Hold a thing that the view found under the pointer by itself, such as by the element that was pressed.
  hold(g: G, pointer: Pt): void {
    if (this.state !== "idle" && this.state !== "picked") return;
    this.d.acted?.();
    this.grab = g;
    this.state = "held";
    this.sprung = false;
    this.byKeys = false;
    this.reset();
    this.pointer = pointer;
    this.d.render();
  }

  move(x: number, y: number): void {
    if (this.state !== "held") return;
    this.pointer = [x, y];
    const pad = this.d.snap.nearest(x, y);
    // The carried thing goes with the pointer, so each move is a change that the view draws.
    // shortcut: the view draws all its marks anew; move the copy alone if a drawing with many places lags.
    if (pad?.name === this.pad?.name) this.d.render();
    else this.over(pad);
  }

  // Pointer up: a drop on a place that is not the grab's own, else it springs back with no run. A release outside the drawing is `up(…, false)`.
  up(x: number, y: number, inside = true): void {
    if (this.state !== "held") return;
    const pad = inside ? this.d.snap.nearest(x, y) : null;
    if (pad === null || this.isOwn(pad)) return this.end(true);
    void this.drop(pad);
  }

  // A tap on a place while a thing is picked: the second tap of "tap the thing, then the place". False when nothing was dropped.
  dropOn(x: number, y: number): boolean {
    if (this.state !== "picked") return false;
    const pad = this.d.snap.nearest(x, y);
    if (pad === null || this.isOwn(pad)) return false;
    void this.drop(pad);
    return true;
  }

  cancel(): void {
    if (this.state !== "idle") this.end(this.state === "held" || this.state === "dropping");
  }

  // What the last drag left (a refusal's words) is old, such as after a step of the history. A drag in the air is `cancel`'s.
  forget(): void {
    this.d.acted?.(); // unconditional: a redraw made a new session, and the screen may still show the old one's refusal
    if (this.state !== "idle" || (this.words === "" && !this.sprung)) return;
    this.reset();
    this.sprung = false;
    this.d.render();
  }

  // Pick up a thing that was picked elsewhere, such as by a tap: the keys and `dropOn` then go on as for any picked thing.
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

  private isOwn(pad: Place): boolean {
    return this.d.mover.own(this.grab as G).includes(pad.name);
  }

  private call(pad: Place): { key: string; values: Record<string, unknown> } {
    const grab = this.grab as G;
    return { key: `${this.d.mover.key(grab)}>${pad.name}`, values: { ...this.d.base(), ...this.d.mover.values(grab, pad.name) } };
  }

  private over(pad: Place | null): void {
    if (pad?.name === this.pad?.name) return;
    this.d.runs.supersede();
    this.clearOver();
    this.pad = pad;
    if (pad !== null && this.isOwn(pad)) this.words = this.holdWords(); // no check runs on its own place: the readout keeps the grab line
    if (pad !== null && !this.isOwn(pad)) {
      const { key, values } = this.call(pad);
      const turn = this.turn;
      this.verdict = "checking";
      const { holding } = this.d.labels;
      this.words = this.byKeys && holding && this.d.mover.holding ? this.d.mover.holding(this.grab as G, holding, pad.name) : this.d.labels.checking.replace("{place}", pad.name);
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

  private answered(r: RunResult): void {
    const answer = this.read(r);
    this.asking = false;
    this.verdict = answer.ok ? "ok" : "refused";
    this.words = answer.words ?? this.d.labels.failed;
    this.rest = answer.ok ? (answer.rest ?? null) : null;
    this.faint = answer.ok && r.ok ? (this.d.mover.after?.(this.grab as G, r.structured) ?? null) : null;
    this.d.render();
  }

  private async drop(pad: Place): Promise<void> {
    const { key, values } = this.call(pad);
    const turn = ++this.turn;
    this.d.runs.cancel();
    this.state = "dropping";
    this.pad = pad;
    this.d.render();
    const r = await this.d.runs.result(key, values);
    if (turn !== this.turn) return; // cancelled while the run was out
    const answer = this.read(r);
    if (answer.ok && r.ok) {
      this.end(false);
      this.d.preview(r.structured, values);
      if (answer.tell) this.d.told?.(answer.tell);
    } else {
      this.answered(r);
      const words = this.words;
      this.end(true);
      this.words = words; // the refusal's words stay in the readout
      this.missed = pad;
      this.d.render();
      if (answer.words !== null) this.d.told?.(answer.words); // only the app's words go to the chat, never the view's failed label
    }
  }

  // Keys. Arrows pick the previous or next thing; Enter lifts it (from its own place) and then drops it; arrows then carry it one place, Shift five;
  // Esc goes back one level. True when the key was the drag's.
  key(e: { key: string; shiftKey?: boolean }): boolean {
    const { mover, snap } = this.d;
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
        const pad = snap.get(mover.start(this.grab as G));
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
      const n = e.shiftKey ? SHIFT_PLACES : 1;
      const grab = this.grab as G;
      const pad = mover.step ? mover.step(grab, this.pad, dir[0], dir[1], n) : snap.cone(this.pad, dir[0], dir[1], n);
      this.pointer = pad.at;
      this.pad = null; // `over` sees a new place even when the step did not move
      this.over(pad);
      return true;
    }
    if (all.length === 0) return false;
    const at = this.grab === null ? -1 : all.findIndex((g) => mover.key(g) === mover.key(this.grab as G));
    const forward = dir[0] + dir[1] > 0;
    const next = at < 0 ? (forward ? 0 : all.length - 1) : (at + (forward ? 1 : -1) + all.length) % all.length;
    this.d.acted?.(); // a pick by the arrow keys is the person's next action
    this.grab = all[next];
    this.state = "picked";
    this.sprung = false;
    this.reset();
    this.words = this.pickWords(all[next]);
    this.d.render();
    return true;
  }
}
