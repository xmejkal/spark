// The build page (P1690): `build-board` drawn as its working state, its stages and the files it kept. It is the view of the `build-board`
// tool in a ToolScreen (tool_screen.ts `ToolView`); the toolbar, the outcome line, the findings, the notes and the next steps come from
// `paintScreen`, and this view adds the Build button (ready, working, after), the working bar with the seconds, one chip for each stage
// the answer lists, and the kept files. It holds no sentence: every stage, status, code, detail and `why` is Python's (`stages` and `kept`
// of the answer), and the labels are the shell's `data-build-*`. A stage the answer leaves out is not drawn: the page has no stage table.
// P1700: where the host has `/progress` (a browser), the chips are the server's live rows, never the page's guess: the first frame is the tool's
// `spark/stages` (every stage "not tried"), then each poll on the 1 s timer, then one last poll after the end. Without it, the answer's rows.
import type { EnvelopeView } from "./envelope_view";
import { HeldCall } from "./held_call";
import { resultOf, type RunResult } from "./operation_runner";
import { paintScreen, yesWords, type ListedTool, type ScreenState, type ToolScreen, type ToolView } from "./tool_screen";
import { STAGES_META } from "./yes_card";
import { elFor, isObj, rowsOf, stageChips, text, valueOf, type Obj } from "./view_parts";

// The page's clock: one interval, which a test replaces.
export interface Timers {
  every(fn: () => void, ms: number): unknown;
  stop(handle: unknown): void;
  now(): number;
  timeOfDay(iso: string): string; // the time of day of an ISO time, in the person's zone
}
const REAL: Timers = { every: (fn, ms) => setInterval(fn, ms), stop: (handle) => clearInterval(handle as number), now: () => Date.now(),
  timeOfDay: (iso) => new Date(iso).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) };

// The data rows this view draws itself (the others are raw rows that only the developer mode keeps).
const BY_VIEW = ["stages", "kept", "missing_facts", "unserved", "left_off"];

export class BuildView implements ToolView {
  private timer: unknown = null;
  private startedAt = 0;
  private span: HTMLElement | null = null;
  private strip: HTMLElement | null = null;
  // The build's own call and answer, kept across a switch to another tool and back in one page (P1690, held_call.ts).
  private held = new HeldCall();

  // The server's latest rows of this build (null: none yet), the list they are drawn in, the one-time-poll after the end that is still out and the
  // count of builds, which drops an answer to a poll of an earlier one.
  private rows: Obj[] | null = null;
  private live: HTMLElement | null = null;
  private finalPending = false;
  private generation = 0;
  private make: ReturnType<typeof elFor> | null = null;
  // A build that a reload came back to (P1700 PR 3): `landing` lands the call that this page did not send, `pending` is what `began` takes
  // of the load-time answer (its rows, its seconds on the server's clock and its end time), `endedAt` is the ISO time the last poll or that answer gave.
  private landing: ((result: RunResult) => void) | null = null;
  private pending: { rows: Obj[]; seconds: number; endedAt: string | null } | null = null;
  private endedAt: string | null = null;

  constructor(private timers: Timers = REAL, private progress: (() => Promise<unknown>) | null = null) {}

  // The load-time `/progress` answer as the call that `ToolScreen.resume` runs, or null (no build, or one that never began: no seconds, so a
  // refused call that holds none is never shown as a dead "Wait"). An ended build lands at once with its held result; a running one lands
  // when a poll says it ended.
  resume(said: unknown): Promise<RunResult> | null {
    if (!isObj(said) || (said.state !== "running" && said.state !== "ended") || !Array.isArray(said.stages) || typeof said.seconds !== "number") return null;
    this.pending = { rows: said.stages.filter(isObj), seconds: said.seconds, endedAt: typeof said.ended_at === "string" ? said.ended_at : null };
    if (said.state === "ended") return Promise.resolve(resultOf(isObj(said.result) ? said.result : undefined));
    return new Promise((resolve) => (this.landing = resolve));
  }

  began(): void {
    this.held.began();
    this.rows = this.pending?.rows ?? null;
    this.endedAt = this.pending?.endedAt ?? null;
    this.startedAt = this.timers.now() - (this.pending?.seconds ?? 0) * 1000;
    this.pending = null;
    this.finalPending = false;
    this.generation++;
  }

  ended(answer: EnvelopeView | null, refusal: string | null, code: string | null, partial: EnvelopeView | null = null): void {
    this.held.ended(answer, refusal, code, partial);
    this.finalPending = this.progress !== null;
    this.poll(true);
  }

  // One poll of /progress. While the call runs it takes only a "running" answer, and after the end (the last poll) only an "ended" one; anything else, a
  // failed poll or an answer to an earlier build is dropped, and the rows on the page stay.
  private poll(last: boolean): void {
    if (this.progress === null) return;
    const generation = this.generation;
    const take = (said: unknown): void => {
      if (generation !== this.generation) return;
      if (last) this.finalPending = false;
      if (!last && this.landing && isObj(said) && said.state === "ended") { // the resumed build ended: this poll is its call's answer
        const land = this.landing;
        this.landing = null;
        return land(resultOf(isObj(said.result) ? said.result : undefined));
      }
      if (!isObj(said) || said.state !== (last ? "ended" : "running") || !Array.isArray(said.stages) || this.held.running === last) return;
      this.rows = said.stages.filter(isObj);
      if (last && typeof said.ended_at === "string") this.endedAt = said.ended_at;
      if (this.live?.isConnected && this.make) this.draw(this.live, this.rows, this.make);
    };
    const dropped = (): void => { // a last poll that failed, with no row to show: no empty box stays
      if (this.live && this.strip && this.live.children.length === 0 && this.strip.children.length === 1) this.strip.remove();
    };
    this.progress().then(take, () => (take(null), last && dropped()));
  }

  private draw(list: HTMLElement, rows: Obj[], el: ReturnType<typeof elFor>): HTMLElement {
    list.replaceChildren();
    return stageChips(el, rows, list);
  }

  // The seconds of the working chip. A tick stops itself for a span gone from the page or a call that has ended.
  private tick(): void {
    const span = this.span;
    if (span === null || !span.isConnected || !this.held.running) return this.stop();
    span.textContent = String(Math.floor((this.timers.now() - this.startedAt) / 1000));
    this.poll(false);
  }

  private stop(): void {
    if (this.timer !== null) this.timers.stop(this.timer);
    this.timer = null;
    this.span = null;
  }

  paint(doc: Document, root: HTMLElement, state: ScreenState, screen: ToolScreen, tools: readonly ListedTool[]): void {
    const words = root.dataset;
    const el = <K extends keyof HTMLElementTagNameMap>(tag: K, content?: string, cls?: string): HTMLElementTagNameMap[K] => {
      const made = doc.createElement(tag);
      if (content !== undefined) made.textContent = content;
      if (cls) made.className = cls;
      return made;
    };
    // a build still out when the person comes back to this tool is working too; coming back, the last answer is drawn under a fresh form
    const { busy, back, answer, refusal, code, partial } = this.held.shown(state, words, "buildStopped");
    if (!busy) this.stop();
    const rest = answer === null ? [] : answer.data.filter((row) => !BY_VIEW.includes(row.key));
    // the generic part: no form, no yes card, no working line and no raw data (this view draws them; the other data rows go last)
    paintScreen(doc, root, { ...state, stage: "answer", fields: [], card: null, answer: answer && { ...answer, data: [] }, refusal, outcome: back && answer !== null ? "written" : state.outcome }, screen, tools);

    const strip = el("div", undefined, "build-strip"); // the same box in the working and the answer states, so nothing jumps
    const button = (content: string, name: string, onClick: () => void, cls: string): HTMLButtonElement => {
      const made = el("button", content, cls);
      made.type = "button";
      made.dataset[name] = "";
      made.addEventListener("click", onClick);
      return made;
    };
    const verdict = answer ?? partial; // a could-not-run envelope came as an error: it still says Build failed
    let chips: HTMLElement = el("ul", undefined, "stages");
    if (busy) {
      const [before, after] = (words.buildWorking ?? "{seconds}").split("{seconds}");
      const chip = el("li", undefined, "chip working");
      const span = el("span", String(Math.floor((this.timers.now() - this.startedAt) / 1000)), "seconds");
      chip.append(before, span, after ?? "");
      chips.append(chip);
      strip.append(chips, el("div", undefined, "bar"));
      this.live = null;
      if (this.progress !== null) {
        const first = tools.find((tool) => tool.name === "build-board")?._meta?.[STAGES_META];
        this.live = this.draw(el("ul", undefined, "stages live"), this.rows ?? (Array.isArray(first) ? first.filter(isObj) : []), el);
        strip.append(this.live);
      }
      this.span = span;
      if (this.timer === null) {
        this.timer = this.timers.every(() => this.tick(), 1000);
        this.poll(false);
      }
    } else {
      if (verdict !== null) { // the header chip ends as Built or Build failed, in the place of Building… N s (P1700)
        const ok = verdict.status === "ok";
        const header = el("ul", undefined, "stages");
        header.append(el("li", ok ? words.buildBuilt ?? "Built" : words.buildFailed ?? "Build failed", "verdict " + (ok ? "done" : "failed")));
        if (this.endedAt !== null && words.buildEnded !== undefined) header.append(el("li", words.buildEnded.replace("{time}", this.timers.timeOfDay(this.endedAt)), "ended"));
        strip.append(header);
      }
      chips = this.draw(el("ul", undefined, "stages"), (answer !== null || refusal !== null || back ? this.rows : null) ?? rowsOf(answer, "stages"), el);
      this.live = chips;
      this.strip = strip;
      strip.append(chips);
    }
    this.make = el;
    if (busy || chips.children.length > 0 || this.finalPending || verdict !== null) root.append(strip); // no reserved gap above a yes card or a form

    if (state.stage === "yes" && state.card !== null) root.append(el("p", yesWords(words, state.card), "yes-says"));
    // ready: the first press goes to the yes card, the second runs the build; working: disabled; after: Build again
    const after = state.stage === "answer" || back;
    if (!busy && !after && state.stage === "form") root.append(button(words.buildRun ?? "Build", "buildRun", () => void screen.submit({}), "build-run"));
    else if (!busy && !after && state.stage === "yes") {
      root.append(button(words.buildRun ?? "Build", "buildRun", () => void screen.yes(), "build-run"));
      root.append(button(words.cancel ?? "Cancel", "buildCancel", () => screen.cancel(), "build-cancel"));
    } else if (busy) {
      const wait = button(words.buildRun ?? "Build", "buildRun", () => {}, "build-run");
      wait.disabled = true;
      root.append(wait);
    } else {
      if (answer?.status === "ok" && tools.some((tool) => tool.name === "show-layout"))
        root.append(button(words.buildBoard ?? "The board", "buildBoard", () => screen.open("show-layout", true), "build-board"));
      // another build is running (write_running): Build again would repeat the refusal, so it waits
      const waiting = refusal !== null && code === "write_running";
      const again = button(waiting ? words.buildWaiting ?? "Wait" : words.buildAgain ?? "Build again", "buildAgain", () => rebuild(screen), "build-again");
      again.disabled = waiting;
      root.append(again);
    }

    // P1732 A3: what the board record lacks (its subject key is for the developer mode) and the needs left off the board, in Python's words, in both modes
    const missing = rowsOf(answer, "missing_facts");
    if (!busy && missing.length > 0) {
      const list = el("ul", undefined, "missing-facts");
      list.setAttribute("aria-label", words.buildMissing ?? "");
      for (const item of missing) list.append(el("li", [screen.mode.rawRows ? text(item.subject) : "", text(item.sentence), text(item.fix)].filter(Boolean).join(" ")));
      root.append(list);
    }
    const leftOff = valueOf(answer, "left_off"); // the CLI's own sentence for each need, with its picks
    if (!busy && Array.isArray(leftOff) && leftOff.length > 0) {
      const list = el("ul", undefined, "unserved-rows");
      list.setAttribute("aria-label", words.buildUnserved ?? "");
      for (const sentence of leftOff) list.append(el("li", text(sentence)));
      root.append(list);
    }

    const kept = rowsOf(answer, "kept");
    if (!busy && kept.length > 0) {
      const list = el("ul", undefined, "kept");
      for (const entry of kept) {
        const did = text(entry.did);
        const row = el("li", undefined, "kept-row " + did.replace(/\s+/g, "-") + (text(entry.code) ? " code-" + text(entry.code) : ""));
        row.dataset.did = did;
        row.append(el("span", did, "did"), el("span", text(entry.file).split("/").pop() ?? "", "file"), el("span", text(entry.why), "why"));
        list.append(row);
      }
      root.append(list);
    }
    if (!busy && screen.mode.rawRows && rest.length > 0) { // the maker sees no raw row: the outcome line says the status
      const data = el("dl", undefined, "data");
      for (const row of rest) data.append(el("dt", row.key), el("dd", row.text));
      root.append(data);
    }
  }
}

const rebuild = (screen: ToolScreen): void => screen.open("build-board", true);
