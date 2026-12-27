// The line on which the app's server tells its own page that the data changed (platform_base/server/mcp_events.py). An open screen then reads
// again at once, and asks by itself only now and then. The line carries no data: who hears of a change reads what it shows, so a lost word
// never leaves a wrong screen for long. In a chat there is no line, and while it is broken there is none either: then a screen asks as before.

export const TOLD_META = "platform/told"; // the server's mark on a tool: the line tells each change of what this tool reads (server/calls.py)
export const SLOW_MS = 30_000; // how long a screen waits for a word before it asks by itself
const LONGEST_REST = 30_000;
const PLACES = 3; // how many windows of one app hold a line. A browser gives one server six connections, and a press needs one too

// Runs `hold` in one of the few places that all windows of this app in this browser share. With none free it does nothing, and the screen asks as before.
async function inPlace(hold: () => Promise<unknown>, locks = typeof navigator === "undefined" ? undefined : navigator.locks): Promise<void> {
  if (!locks) return void (await hold()); // a browser gives locks only to https and to this computer
  for (let n = 0; n < PLACES; n++) {
    if (await locks.request("platform-line-" + n, { ifAvailable: true }, async (free) => (free ? (await hold(), true) : false))) return;
  }
}

export type Heard = (kind: string, cursor: string | null, truncated: boolean) => void;
// Opens the line after `cursor`, tells each message, and ends when the line does.
export type Listen = (cursor: string | null, heard: Heard, stop: AbortSignal) => Promise<unknown>;
export type Changes = Pick<ChangeLine, "told" | "tells" | "pause">;
type On = { sleep?: (ms: number) => Promise<unknown>; page?: Page; locks?: LockManager };
type Page = { readonly hidden: boolean; addEventListener(kind: string, look: () => void): void };

const wait = (ms: number): Promise<unknown> => new Promise((done) => setTimeout(done, ms));

export class ChangeLine {
  told = 0; // how many times a reader has a reason to read again
  private open = false;
  private started = false;
  private cursor: string | null = null;
  leastMs = 800; // the least time between two reads of one screen, so many changes, or a read that itself changes something, are no storm of calls
  private wakes = new Set<() => void>();

  constructor(private listen: Listen, private knows: (tool: string) => boolean, private on: On = {}) {}

  tells(tool: string): boolean {
    return this.open && this.knows(tool);
  }

  // Until something is told after `seen`, a `told` that the reader took before its last read, and at most `ms`. For a tool that the line does not know: `ms`.
  async pause(tool: string, seen: number, ms: number, sleep = wait): Promise<unknown> {
    if (!this.knows(tool)) return sleep(ms);
    if (!this.started) void this.keep();
    const from = performance.now();
    let wake = (): void => {};
    if (this.told === seen) await Promise.race([new Promise<void>((done) => this.wakes.add((wake = done))), sleep(ms)]);
    this.wakes.delete(wake);
    const rest = Math.min(ms, this.leastMs) - (performance.now() - from);
    if (this.told !== seen && rest > 0) await wait(rest);
  }

  private tell(): void {
    this.told++;
    for (const wake of this.wakes) wake();
  }

  // Holds the line open while the person sees the page. A hidden page holds none, so its place is free for another window.
  private async keep(): Promise<never> {
    this.started = true;
    const { sleep = wait, page = typeof document === "undefined" ? undefined : document } = this.on;
    let stop = new AbortController(), seen = (): void => {};
    page?.addEventListener("visibilitychange", () => {
      if (page.hidden) return stop.abort();
      seen();
      this.tell();
    });
    for (let failed = 0; ; failed++) {
      if (page?.hidden) await new Promise<void>((done) => (seen = done));
      stop = new AbortController();
      await inPlace(() => this.listen(this.cursor, (kind, cursor, truncated) => {
        const missed = kind === "event" || truncated || (kind === "active" && this.cursor === null);
        failed = 0;
        this.open = true;
        this.cursor = cursor ?? this.cursor;
        if (missed) this.tell();
      }, stop.signal), this.on.locks).catch(() => {}); // a line that breaks or never came is no fault that a person must hear of: the screen asks as before
      if (this.open) (this.open = false), this.tell(); // who waits long asks now
      await sleep(Math.min(LONGEST_REST, 1000 * 2 ** failed) + Math.random() * 500);
    }
  }
}
