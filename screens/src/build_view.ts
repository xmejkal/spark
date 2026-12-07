// The build page (P1690): `build-board` drawn as its working state, its stages and the files it kept. It is the view of the `build-board`
// tool in a ToolScreen (tool_screen.ts `ToolView`); the toolbar, the outcome line, the findings, the notes and the next steps come from
// `paintScreen`, and this view adds the Build button (ready, working, after), the working bar with the seconds, one chip for each stage
// the answer lists, and the kept files. It holds no sentence: every stage, status, code, detail and `why` is Python's (`stages` and `kept`
// of the answer), and the labels are the shell's `data-build-*`. A stage the answer leaves out is not drawn: the page has no stage table.
import type { EnvelopeView } from "./envelope_view";
import { HeldCall } from "./held_call";
import { paintScreen, yesWords, type ListedTool, type ScreenState, type ToolScreen, type ToolView } from "./tool_screen";
import { rowsOf, text } from "./view_parts";

// ok is done; skipped is amber and is no pass; anything else (could-not-run, problems) is failed.
export const stageClass = (status: string): string => (status === "ok" ? "done" : status === "skipped" ? "skipped" : "failed");

// The page's clock: one interval, which a test replaces.
export interface Timers {
  every(fn: () => void, ms: number): unknown;
  stop(handle: unknown): void;
  now(): number;
}
const REAL: Timers = { every: (fn, ms) => setInterval(fn, ms), stop: (handle) => clearInterval(handle as number), now: () => Date.now() };

export class BuildView implements ToolView {
  private timer: unknown = null;
  private startedAt = 0;
  private span: HTMLElement | null = null;
  private screen: ToolScreen | null = null;
  // The build's own call and answer, kept across a switch to another tool and back in one page (P1690, held_call.ts).
  private held = new HeldCall();

  constructor(private timers: Timers = REAL) {}

  began(): void {
    this.held.began();
  }

  ended(answer: EnvelopeView | null, refusal: string | null, code: string | null): void {
    this.held.ended(answer, refusal, code);
  }

  // The seconds of the working chip. A tick stops itself for a span gone from the page or a call that has ended.
  private tick(): void {
    const span = this.span;
    if (span === null || !span.isConnected || !this.held.running) return this.stop();
    span.textContent = String(Math.floor((this.timers.now() - this.startedAt) / 1000));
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
    const { busy, back, answer, refusal, code } = this.held.shown(state, words, "buildStopped");
    this.screen = screen;
    if (!busy) this.stop();
    const rest = answer === null ? [] : answer.data.filter((row) => row.key !== "stages" && row.key !== "kept");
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
    const chips = el("ul", undefined, "stages");
    if (busy) {
      const [before, after] = (words.buildWorking ?? "{seconds}").split("{seconds}");
      const chip = el("li", undefined, "chip working");
      const span = el("span", "0", "seconds");
      chip.append(before, span, after ?? "");
      chips.append(chip);
      strip.append(chips, el("div", undefined, "bar"));
      this.span = span;
      if (this.timer === null) {
        this.startedAt = this.timers.now();
        this.timer = this.timers.every(() => this.tick(), 1000);
      }
    } else {
      for (const stage of rowsOf(answer, "stages")) {
        const status = text(stage.status);
        const chip = el("li", undefined, "chip " + stageClass(status));
        chip.dataset.stageStatus = status;
        chip.append(el("span", text(stage.name), "name"), el("span", text(stage.detail), "detail"));
        if (status !== "ok") chip.append(el("span", status, "status"), ...(text(stage.code) ? [el("span", text(stage.code), "code")] : []));
        chips.append(chip);
      }
      strip.append(chips);
    }
    if (busy || chips.children.length > 0) root.append(strip); // no reserved gap above a yes card or a form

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
        root.append(button(words.buildBoard ?? "The board", "buildBoard", () => void open(screen, "show-layout"), "build-board"));
      // another build is running (write_running): Build again would repeat the refusal, so it waits
      const waiting = refusal !== null && code === "write_running";
      const again = button(waiting ? words.buildWaiting ?? "Wait" : words.buildAgain ?? "Build again", "buildAgain", () => void rebuild(screen), "build-again");
      again.disabled = waiting;
      root.append(again);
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
    if (!busy && rest.length > 0) {
      const data = el("dl", undefined, "data");
      for (const row of rest) data.append(el("dt", row.key), el("dd", row.text));
      root.append(data);
    }
  }
}

// Open a tool's screen and run it with no values: the first press of a tool that lists only optional fields stops at its form.
async function open(screen: ToolScreen, name: string): Promise<void> {
  screen.open(name);
  await screen.submit({});
}
const rebuild = (screen: ToolScreen): Promise<void> => open(screen, "build-board");
