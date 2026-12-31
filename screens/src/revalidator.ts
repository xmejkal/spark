// The App asks again whether the layout it shows is still current (P1579). It holds the arguments of the show-layout call that opened it
// and the fingerprint of the scene it drew, and runs show-layout again with `seen` set to that fingerprint (docs/guide/agents/layout.md). Python
// answers "current" (no scene) or a new scene; the App compares nothing and writes no sentence. A new scene is handed to `redraw`, a refusal to
// `refuse` (and the App asks on with no `seen`, so a fix is noticed). It asks on focus, when the document turns visible and every REVALIDATE_MS, one run at a time, and only
// while a show-layout scene is on screen (`track`; a move's preview calls `untrack`; a written edit tracks its own fingerprint), when it holds the call's arguments and
// the host can run a tool. A scene with a finding carries no fingerprint, so it asks with no `seen` and takes only a scene that carries one
// (the finding is fixed). Claude is not told of a redraw here (the ContextSink of P1578 does that).
import { findingWords } from "./envelope";
import { isCurrent } from "./move_envelope";
import { KIND_SETTINGS } from "./app_draw";
import type { OperationRunner } from "./operation_runner";

// What show-layout takes of the call that opened the App: the call may be an edit-layout-preview (part, pin, hole), whose arguments show-layout refuses.
const ASKED = ["project", "surface", "holes", ...KIND_SETTINGS];

// A fixed 3 s, with no setting until a need shows.
export const REVALIDATE_MS = 3000;

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);

// What the App needs of a revalidator to say what is on screen.
export interface Tracker {
  track(fingerprint: string | null): void;
  untrack(): void;
}

export class SceneRevalidator implements Tracker {
  private args: Obj | null = null;
  private on = false; // a show-layout scene is on screen
  private fingerprint: string | null = null;
  private epoch = 0; // changes with what is on screen, so a run that began before the change draws nothing
  private busy = false;

  constructor(private runner: OperationRunner, private redraw: (envelope: Obj) => void, private refuse: (words: string, envelope?: Obj) => void = () => {}, private still: (envelope: Obj) => void = () => {}) {}

  // The arguments of the call that opened the App (the host's tool-input).
  use(args: Obj): void {
    // an edit-layout join's `holes` is a list, which show-layout refuses: only a string ("all") is show-layout's
    this.args = Object.fromEntries(Object.entries(args).filter(([key, value]) => ASKED.includes(key) && (key !== "holes" || typeof value === "string")));
  }

  // A show-layout scene is on screen, drawn with this fingerprint (null: the scene had a finding, so it carries none).
  track(fingerprint: string | null): void {
    this.on = true;
    this.fingerprint = fingerprint;
    this.epoch++;
  }

  // What is on screen is no show-layout scene (a preview, a written edit, a refusal): ask nothing.
  untrack(): void {
    this.on = false;
    this.fingerprint = null;
    this.epoch++;
  }

  async revalidate(): Promise<void> {
    if (this.busy || !this.on || this.args === null || !this.runner.available()) return;
    this.busy = true;
    const epoch = this.epoch;
    const seen = this.fingerprint;
    try {
      const ran = await this.runner.run("show-layout", seen === null ? { ...this.args } : { ...this.args, seen });
      if (epoch !== this.epoch) return; // what is on screen changed while the run was out
      this.answered(ran, seen);
    } finally {
      this.busy = false;
    }
  }

  private answered(ran: Awaited<ReturnType<OperationRunner["run"]>>, seen: string | null): void {
    if (!ran.ok) {
      if (!ran.refused) this.stop(ran.finding, ran.structured); // the Operation could not run: the picture is old, say so
      return; // the host would not run it: nothing is known
    }
    if (isCurrent(ran.structured)) return;
    const data = ran.structured.data;
    if (!isObj(data)) return this.stop(findingWords(ran.structured), ran.structured);
    if (seen === null && typeof data.fingerprint !== "string") return this.still(ran.structured); // still has its finding: nothing new to draw
    this.redraw(ran.structured);
  }

  private stop(words: string | null, envelope?: Obj): void {
    this.fingerprint = null; // the picture is old: keep asking, with no `seen`, until a scene that has a fingerprint comes
    this.epoch++;
    this.refuse(words ?? "The layout could not be read again and gave no finding.", envelope);
  }

  // Revalidate on the window's focus and on the timer `every` sets up. With `doc`, also when it turns visible, and never while it is hidden.
  watch(
    win: { addEventListener(type: "focus", fn: () => void): void },
    every: (fn: () => void, ms: number) => void,
    doc?: { visibilityState: string; addEventListener(type: "visibilitychange", fn: () => void): void },
  ): void {
    const ask = (): void => {
      if (doc === undefined || doc.visibilityState === "visible") void this.revalidate();
    };
    win.addEventListener("focus", ask);
    doc?.addEventListener("visibilitychange", ask);
    every(ask, REVALIDATE_MS);
  }
}
