// The deploy page (P1692): `deploy` as its dry run only, which the server serves alone (a real run erases and writes the board, and that yes is the
// person's, in their own terminal). The form is the tool's listed fields; its one button always sends `dry_run` true, and the page has no other control
// that runs a deploy. The answer: the findings first (`paintScreen`), then one chip for each stage the run reached (Python's `data.stages`), the commands a
// real run would run, and the look as the next step. Every label is the shell's `data-deploy-*`; every other word is Python's.
import { HeldCall } from "./held_call";
import { formOf, paintScreen, type ListedTool, type ScreenState, type ToolScreen, type ToolView } from "./tool_screen";
import { elFor, lineCard, rowsOf, stageChips, valueOf } from "./view_parts";

export class DeployView implements ToolView {
  private held = new HeldCall();
  private sent: Record<string, string | boolean> = {}; // what the last press sent, kept over a repaint

  began(): void {
    this.held.began();
  }

  ended(...told: Parameters<HeldCall["ended"]>): void {
    this.held.ended(...told);
  }

  paint(doc: Document, root: HTMLElement, state: ScreenState, screen: ToolScreen, tools: readonly ListedTool[]): void {
    const words = root.dataset;
    const el = elFor(doc);
    const { busy, answer: given, refusal, partial } = this.held.shown(state, words, "deployStopped");
    const answer = given ?? partial; // a could-not-run envelope came as an error: it still holds the stages and the findings
    const asking = state.stage === "yes" && !busy; // P1738: the tool list asks first (deploy's widest dry run runs the compile check): the generic yes card, as the look's
    paintScreen(doc, root, { ...state, stage: asking ? "yes" : "answer", fields: [], card: asking ? state.card : null, answer: answer && { ...answer, data: [], steps: [] }, refusal: partial !== null && given === null ? null : refusal, outcome: answer !== null ? "ran" : state.outcome }, screen, tools);

    const note = el("p", words.deployDryRun ?? "", "deploy-dry-run");
    note.dataset.deployDryRun = "";
    // `dry_run` is the page's own: the form lists no field for it, and the press sends it true whatever the schema says. The maker's form draws the port alone: a step's button brings the rest (`no_simulation`)
    const form = formOf(doc, words, state.fields.filter((field) => (screen.mode.portOnly ? field.name === "port" : field.name !== "dry_run")), words.deployRun ?? "Dry run, for free",
      (raw) => {
        this.sent = raw;
        void screen.submit({ ...raw, dry_run: true });
      }, this.sent, busy);
    if (asking) return; // the card holds Yes and Cancel; the note and the form come back after it
    root.append(note, form);
    if (busy || answer === null) return;

    const strip = el("div", undefined, "deploy-strip"); // one box whether it holds chips or not, so nothing jumps
    strip.tabIndex = -1; // a focus target, once for each answer, when there is no finding
    strip.append(stageChips(el, rowsOf(answer, "stages")));
    root.append(strip);
    const commands = valueOf(answer, "commands");
    if (Array.isArray(commands) && commands.length > 0) {
      const box = el("div", undefined, "deploy-commands");
      box.dataset.deployCommands = words.deployCommands ?? "";
      box.append(el("p", words.deployCommands ?? ""));
      for (const command of commands) box.append(el("code", Array.isArray(command) ? command.join(" ") : String(command)));
      root.append(box);
    }
    for (const step of answer.steps) {
      if (!step.button) {
        root.append(lineCard(el, words, step));
        continue;
      }
      const look = el("button", words.deployLook ?? "Look at the board", "deploy-look");
      look.type = "button";
      look.dataset.deployLook = "";
      look.addEventListener("click", () => screen.open(step.op, false, step.values));
      root.append(el("p", step.why, "deploy-look-why"), look, el("p", tools.find((tool) => tool.name === step.op)?.description ?? "", "deploy-look-says"));
    }
    const finding = Array.from(root.children).find((child) => child.className === "findings"); // paintScreen's, tabindex set below
    if (finding) (finding as HTMLElement).tabIndex = -1;
    this.held.focusOnce((finding ?? strip) as unknown as { focus?: () => void }, answer);
  }
}
