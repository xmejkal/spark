// The look page (P1692): `look` reads the board on USB and restarts it (the tool's own description says so, from Python's `RESTART_NOTICE`, and the
// page shows it above the button), then writes nothing to the board. The press is the look's own yes card (`yesButtons`: one green button and Cancel, no values). The form is the port field of the
// listed schema; after an answer the button reads "Look again" and sends that port again. The answer's findings come first (`paintScreen`), then the
// board's rows as Python gives them, then each step as Python gives it: a button where it is `pressable`, else a line to copy (Python marks no step pressable beside an open question, since a button would ask the same question again). An open question that Python marks `answerable_on_page` (P1727) gets the person's
// Yes after the findings: its why, one button that runs the look again with the question's key (`ToolScreen.answer`), and the line to copy as the
// other way; the form comes last. A step whose effects hold `deletes` (the deploy's erase) is warned first: its yes is the person's, in their own
// terminal. Every label is the shell's `data-look-*`.
import { HeldCall } from "./held_call";
import { formOf, paintScreen, type ListedTool, type ScreenState, type ToolScreen, type ToolView } from "./tool_screen";
import { yesButtons } from "./yes_card";
import { elFor, isObj, lineCard, text, valueOf } from "./view_parts";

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
    const { busy, back, asking, answer: given, refusal, code, partial } = this.held.shown(state, words, "lookStopped");
    const answer = given ?? partial; // a could-not-run envelope came as an error: it still holds the findings and the data that was read
    // P1727: each open question that the server marks answerable on the page (`answerable_on_page`, Python's decision) gets the person's Yes
    const questions = busy || answer === null ? [] : openItems(answer).filter((item) => item.answerable_on_page === true && typeof item.key === "string");
    paintScreen(doc, root, { ...state, stage: asking ? "yes" : "answer", fields: [], card: null, answer: answer && { ...answer, data: [], steps: [] }, refusal: partial !== null && given === null ? null : refusal, outcome: answer !== null && questions.length === 0 ? "ran" : state.outcome }, screen, tools);
    if (asking && state.card !== null) { // P1758: the look's own press, as the image's and the check's: one green button, no JSON
      const card = el("div", undefined, "yes-card");
      card.setAttribute("role", "group");
      card.append(...yesButtons(doc, words, state.card, { label: words.lookRun ?? "Look at the board", key: "lookRun", cls: "image-run" }, { key: "lookCancel", cls: "image-cancel" }, screen));
      root.append(card);
    }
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
    let form: HTMLElement | null = null;
    if (!asking) {
      form = formOf(doc, words, state.fields.filter((field) => field.name === "port"), (again ? words.lookAgain : words.lookRun) ?? "Look",
        (raw) => {
          this.sent = raw;
          void screen.submit(raw);
        }, this.sent, busy || waiting);
      if (questions.length === 0) root.append(form); // beside a question the form comes last, after the Yes and the line
    }
    if (busy || answer === null) return;
    const finding = Array.from(root.children).find((child) => child.className === "findings");
    for (const item of questions) root.append(this.yesBlock(doc, words, finding as HTMLElement | undefined, item, screen, answer.steps.length > 0));

    if (valueOf(answer, "written") === true) { // P1758: the look keeps its check record; the page says it in words, never as a raw row
      const kept = el("p", words.lookKept ?? "", "look-kept");
      root.append(kept);
    }
    const board = valueOf(answer, "board_says"); // P1758: the board question's board, in Python's words: its raw rows stay out
    if (typeof board === "string") root.append(el("p", board, "board-says"));
    const rows = el("dl", undefined, "look-rows");
    rows.tabIndex = -1;
    for (const row of answer.data.filter((row) => (questions.length === 0 || row.key !== "open") && !HIDDEN.has(row.key) && (typeof board !== "string" || !BOARD_ROWS.has(row.key)))) rows.append(el("dt", row.key), el("dd", row.text));
    if (rows.children.length > 0) root.append(rows);
    for (const step of answer.steps) {
      if (step.button) {
        const open = el("button", step.label);
        open.type = "button";
        open.addEventListener("click", () => screen.open(step.op, false, step.values));
        root.append(open);
        continue;
      }
      let warning: HTMLElement | undefined; // the erase (the core's `deletes`): said before the line that can run it
      if (step.effects.includes("deletes")) {
        warning = el("p", words.lookEraseWarning ?? "", "erase-warning");
        warning.dataset.lookEraseWarning = "";
      }
      root.append(lineCard(el, words, step, warning));
    }
    if (form !== null && questions.length > 0) root.append(form);
    if (finding) (finding as HTMLElement).tabIndex = -1;
    this.held.focusOnce((finding ?? (rows.children.length > 0 ? rows : root)) as unknown as { focus?: () => void }, answer);
  }
  // The block of one open question (P1727): its why, the lead line, the Yes (the person's own press, which sends the question's key) and the small
  // line that points to the line to copy. The group is labelled by the findings sentence, which `paintScreen` drew.
  private yesBlock(doc: Document, words: DOMStringMap, finding: HTMLElement | undefined, item: Record<string, unknown>, screen: ToolScreen, hasLine: boolean): HTMLElement {
    const el = elFor(doc);
    const group = el("div", undefined, "look-yes");
    group.setAttribute("role", "group");
    if (finding) {
      finding.id = "look-findings";
      group.setAttribute("aria-labelledby", finding.id);
    }
    const lead = el("p", words.lookYesSays ?? "");
    lead.dataset.lookYesSays = "";
    const press = el("button", words.lookYes ?? "Yes");
    press.type = "button";
    press.dataset.lookYes = "";
    press.addEventListener("click", () => void screen.answer(item.key as string));
    group.append(el("p", text(item.why)), lead, press);
    if (hasLine) { // P1758: Python leaves out a step with no line to paste, and the small line that points to a line goes with it
      const note = el("p", words.lookYesNote ?? "");
      note.dataset.lookYesNote = "";
      group.append(note);
    }
    return group;
  }
}

const HIDDEN = new Set(["written"]); // said in words
const BOARD_ROWS = new Set(["port", "product", "known_board", "board_says"]); // `board_says` says them

// The open questions of an answer: the items of its `data.open`.
const openItems = (answer: { data: ReadonlyArray<{ key: string; value: unknown }> }): Array<Record<string, unknown>> => {
  const value = answer.data.find((row) => row.key === "open")?.value;
  return Array.isArray(value) ? value.filter(isObj) : [];
};
