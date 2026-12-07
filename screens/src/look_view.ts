// The look page (P1692): `look` reads the board on USB and restarts it (the tool's own description says so, from Python's `RESTART_NOTICE`, and the
// page shows it above the button), then writes nothing to the board. The press goes through the generic yes card. The form is the port field of the
// listed schema; after an answer the button reads "Look again" and sends that port again. The answer's findings come first (`paintScreen`), then the
// board's rows as Python gives them, then each step that is the person's own, as a line to copy. A deploy step is only ever a line: the erase's yes is the
// person's, in their own terminal, so the card says so before the Copy line. Every label is the shell's `data-look-*`.
import { HeldCall } from "./held_call";
import { formOf, paintScreen, type ListedTool, type ScreenState, type ToolScreen, type ToolView } from "./tool_screen";
import { elFor, lineCard } from "./view_parts";

const DEPLOY = "deploy";
// A line with a placeholder in it (`<your replies file>`) is the agent's step, not one to paste.
const PLACEHOLDER = /<[^>]+>/;

export class LookView implements ToolView {
  private held = new HeldCall();
  private sent: Record<string, string | boolean> = {}; // the port last sent, kept over a repaint

  began(): void {
    this.held.began();
  }

  ended(...told: Parameters<HeldCall["ended"]>): void {
    this.held.ended(...told);
  }

  paint(doc: Document, root: HTMLElement, state: ScreenState, screen: ToolScreen, tools: readonly ListedTool[]): void {
    const words = root.dataset;
    const el = elFor(doc);
    const { busy, back, answer: given, refusal, code, partial } = this.held.shown(state, words, "lookStopped");
    const answer = given ?? partial; // a could-not-run envelope came as an error: it still holds the findings and the data that was read
    const asking = state.stage === "yes" && !busy;
    paintScreen(doc, root, { ...state, stage: asking ? "yes" : "answer", fields: [], answer: answer && { ...answer, data: [], steps: [] }, refusal: partial !== null && given === null ? null : refusal, outcome: answer !== null ? "ran" : state.outcome }, screen, tools);
    const waiting = refusal !== null && partial === null && code === "write_running"; // another run that is not read-only holds the project
    if (busy) {
      const working = el("p", words.lookWorking ?? "", "look-working");
      working.dataset.lookWorking = "";
      root.append(working);
    }
    if (waiting) {
      const wait = el("p", words.lookWaiting ?? "", "look-waiting");
      wait.dataset.lookWaiting = "";
      root.append(wait);
    }
    const again = answer !== null || back;
    if (!asking) {
      const form = formOf(doc, words, state.fields.filter((field) => field.name === "port"), (again ? words.lookAgain : words.lookRun) ?? "Look",
        (raw) => {
          this.sent = raw;
          void screen.submit(raw);
        }, this.sent, busy || waiting);
      root.append(form);
    }
    if (busy || answer === null) return;

    const rows = el("dl", undefined, "look-rows");
    rows.tabIndex = -1;
    for (const row of answer.data) rows.append(el("dt", row.key), el("dd", row.text));
    if (answer.data.length > 0) root.append(rows);
    for (const step of answer.steps) {
      if (step.button && step.op !== DEPLOY) {
        const open = el("button", step.why);
        open.type = "button";
        open.addEventListener("click", () => screen.open(step.op));
        root.append(open);
      } else if (step.line === null || !PLACEHOLDER.test(step.line)) {
        let warning: HTMLElement | undefined; // the erase: said before the line that can run it
        if (step.op === DEPLOY) {
          warning = el("p", words.lookEraseWarning ?? "", "erase-warning");
          warning.dataset.lookEraseWarning = "";
        }
        root.append(lineCard(el, words, step, warning));
      }
    }
    const finding = Array.from(root.children).find((child) => child.className === "findings");
    if (finding) (finding as HTMLElement).tabIndex = -1;
    this.held.focusOnce((finding ?? (answer.data.length > 0 ? rows : root)) as unknown as { focus?: () => void }, answer);
  }
}
