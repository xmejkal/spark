// The scenario page (P1691): `run-scenario` as its dry run only, which the server serves alone (a paid run spends Wokwi minutes and is the
// person's own, in their terminal). The scenario is chosen from the project's own (the server's `enum`); the answer's rows are Python's, and the
// paid run is only a line to copy. The page has no control that starts a paid run: its one press sends the call the screen builds, whose `dry_run`
// is the schema's const true. Every label is the shell's `data-scenario-*`.
import { HeldCall } from "./held_call";
import { paintScreen, type ListedTool, type ScreenState, type ToolScreen, type ToolView } from "./tool_screen";
import { elFor, valueOf } from "./view_parts";

const ROWS = ["scenario", "ran", "log", "wokwi_minutes"];

export class ScenarioView implements ToolView {
  private held = new HeldCall();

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
    paintScreen(doc, root, { ...state, stage: "answer", fields: [], card: null, answer: answer && { ...answer, data: [], steps: [] }, refusal, outcome: back && answer !== null ? "ran" : state.outcome }, screen, tools);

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
    run.addEventListener("click", () => void screen.submit({ scenario: pick.value }));
    if (options.length === 0) {
      const none = el("p", words.scenarioNoneFound ?? "", "none-found");
      none.dataset.scenarioNoneFound = "";
      root.append(none);
    } else root.append(pick);
    root.append(run);
    if (busy || answer === null) return;
    const rows = el("dl", undefined, "scenario-rows");
    for (const key of ROWS) {
      const value = valueOf(answer, key);
      rows.append(el("dt", key), el("dd", value === null || value === undefined ? words.scenarioNone ?? "" : String(value)));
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
