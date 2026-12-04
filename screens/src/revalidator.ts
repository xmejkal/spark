// The App asks again whether the layout it shows is still current (P1579). It holds the arguments of the show-layout call that opened it
// and the fingerprint of the scene it drew, and runs show-layout again with `seen` set to that fingerprint (docs/guide/agents/layout.md). Python
// answers "current" (no scene) or a new scene; the App compares nothing and writes no sentence. A new scene is handed to `redraw`. It asks
// on focus and every REVALIDATE_MS, one run at a time, and only when it holds both (an App that a move's preview or a written edit
// opened holds no fingerprint) and the host can run a tool. Claude is not told of a redraw here (P1578's ContextSink does that).
import { isCurrent } from "./envelope";
import type { OperationRunner } from "./operation_runner";

// A fixed 30 s, with no setting until a need shows.
export const REVALIDATE_MS = 30000;

type Obj = Record<string, unknown>;

export class SceneRevalidator {
  private args: Obj | null = null;
  private fingerprint: string | null = null;
  private busy = false;

  constructor(private runner: OperationRunner, private redraw: (envelope: Obj) => void) {}

  // The arguments of the call that opened the App (the host's tool-input).
  use(args: Obj): void {
    this.args = args;
  }

  // The fingerprint of the scene now on screen; null when what is on screen is no show-layout scene.
  hold(fingerprint: string | null): void {
    this.fingerprint = fingerprint;
  }

  async revalidate(): Promise<void> {
    if (this.busy || this.args === null || this.fingerprint === null || !this.runner.available()) return;
    this.busy = true;
    try {
      const ran = await this.runner.run("show-layout", { ...this.args, seen: this.fingerprint });
      if (ran.ok && !isCurrent(ran.structured) && typeof ran.structured.data === "object" && ran.structured.data !== null) this.redraw(ran.structured);
    } finally {
      this.busy = false;
    }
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
