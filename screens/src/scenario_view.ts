// The scenario page (P1691): `run-scenario` as its dry run only, which the server serves alone (a paid run spends Wokwi minutes and is the
// person's own, in their terminal). The scenario is chosen from the project's own (the server's `enum`); the answer's rows are Python's, and the
// paid run is only a line to copy. The page has no control that starts a paid run: its one press sends the call the screen builds, whose `dry_run`
// is the schema's const true. Every label is the shell's `data-scenario-*`.
import { HeldCall } from "./held_call";
import { paintScreen, type ListedTool, type ScreenState, type ToolScreen, type ToolView } from "./tool_screen";
import { elFor, valueOf } from "./view_parts";

// The answer's rows, each with the shell's word for its label (`data-scenario-row-ran`); a boolean is the shell's yes or no, a null the shell's no-value word.
const ROWS: Array<[string, string]> = [["scenario", "scenarioRowScenario"], ["ran", "scenarioRowRan"], ["log", "scenarioRowLog"], ["wokwi_minutes", "scenarioRowWokwiMinutes"]];

export class ScenarioView implements ToolView {
  private held = new HeldCall();
  private chosen: string | null = null; // the scenario last sent, kept over a repaint so the select still shows it

  began(): void {
    this.held.began();
  }

  ended(...told: Parameters<HeldCall["ended"]>): void {
    this.held.ended(...told);
  }

  paint(doc: Document, root: HTMLElement, state: ScreenState, screen: ToolScreen, tools: readonly ListedTool[]): void {
    const words = root.dataset;
    const el = elFor(doc);
    const { busy, back, answer, refusal } = this.held.shown(state, words, "scenarioStopped");
    const field = state.fields.find((one) => one.name === "scenario");
    paintScreen(doc, root, { ...state, stage: "answer", fields: [], card: null, answer: answer && { ...answer, data: [], steps: [] }, refusal, outcome: answer !== null ? "written" : state.outcome }, screen, tools);

    // the outcome above is the same done word as the other firmware pages
    const options = field?.options ?? [];
    const pick = el("select");
    pick.id = "scenario";
    pick.setAttribute("aria-label", words.scenarioChoose ?? "Scenario");
    for (const option of options) {
      const made = el("option", option);
      made.value = option;
      pick.append(made);
    }
    const run = el("button", words.scenarioRun ?? "Check for free", "scenario-run");
    run.type = "button";
    run.dataset.scenarioRun = "";
    run.disabled = options.length === 0 || busy; // no scenario: nothing to check (E2)
    if (this.chosen !== null && options.includes(this.chosen)) pick.value = this.chosen;
    run.addEventListener("click", () => {
      this.chosen = pick.value;
      void screen.submit({ scenario: pick.value });
    });
    if (options.length === 0) {
      const none = el("p", words.scenarioNoneFound ?? "", "none-found");
      none.dataset.scenarioNoneFound = "";
      root.append(none);
    } else root.append(pick);
    root.append(run);
    if (busy || answer === null) return;
    const rows = el("dl", undefined, "scenario-rows");
    rows.tabIndex = -1; // a focus target, once for each answer
    for (const [key, label] of ROWS) {
      const value = valueOf(answer, key);
      const shown = value === null || value === undefined ? words.scenarioNoValue : typeof value === "boolean" ? words[value ? "scenarioYes" : "scenarioNo"] : String(value);
      rows.append(el("dt", words[label] ?? key), el("dd", shown ?? ""));
    }
    root.append(rows);
    for (const step of answer.steps.filter((one) => !one.button)) {
      const card = el("div", undefined, "line-card"); // the paid run: its why, then the line to copy; the card holds no other button
      card.append(el("p", step.why));
      if (step.line === null) card.append(el("span", words.noLine ?? "", "no-line"));
      else {
        const line = step.line;
        const copy = el("button", words.copy ?? "Copy");
        copy.type = "button";
        copy.addEventListener("click", () => void navigator.clipboard?.writeText(line));
        card.append(el("code", line), copy);
      }
      root.append(card);
    }
    this.held.focusOnce(rows as unknown as { focus?: () => void }, answer);
  }
}
