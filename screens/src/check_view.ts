// The check page (P1691, P1790): a check Operation drawn under `paintScreen`'s toolbar, outcome line, findings and notes, with a body that is a swappable
// part: `firmwareBody` draws `check-firmware` as three blocks (imports, own tests, pin map), and `designBody` (design_check_view.ts) draws `check-design`
// as one row for each check. The yes card, the working state, the answer's buttons and the waiting state are one code path. The view holds no sentence and
// no judgement: every number, name and state is Python's, a block is flagged only from the answer's `data.statuses`, and the labels are the shell's
// `data-<prefix>-*` (`check` for the firmware, `design` for the design). The pin block's sentences are Python's (`heading`, `unused`: the host puts `heading_on_page` and `unused_on_page` there) and its
// two marks the shell's: a name is drawn once, as a used chip marked from `in_map` alone, and the names the firmware does not use are Python's `unused_names`, folded (P1744). The press is the yes card's (the check runs the project's own tests and writes its record).
// story: story-firmware-uses-the-pin-map
import { HeldCall } from "./held_call";
import { paintScreen, type ListedTool, type ScreenState, type ToolScreen, type ToolView } from "./tool_screen";
import { yesButtons } from "./yes_card";
import type { EnvelopeView } from "./envelope_view";
import { elFor, objOf, rowsOf, text, valueOf, wordOf } from "./view_parts";

type Words = Record<string, string | undefined>;
type El = ReturnType<typeof elFor>;
// What a body draws into the blocks' box for an answer that is there and not busy: the box's children, by the page's words.
export type CheckBody = (doc: Document, el: El, words: Words, answer: EnvelopeView, blocks: HTMLElement) => void;

export function firmwareBody(doc: Document, el: El, words: Words, answer: EnvelopeView, blocks: HTMLElement): void {
  const statuses = objOf(answer, "statuses");
  const block = (name: string, key: string, lines: Array<string | HTMLElement>): void => {
    const made = el("section", undefined, "check-block" + (text(statuses[key]) !== "" && statuses[key] !== "ok" ? " flagged" : ""));
    made.dataset.checkBlock = key;
    made.append(el("h3", words[name] ?? key));
    for (const line of lines) made.append(typeof line === "string" ? el("p", line) : line);
    blocks.append(made);
  };
  const list = (items: string[], cls: string): HTMLElement => {
    const ul = el("ul", undefined, cls);
    for (const item of items) ul.append(el("li", item));
    return ul;
  };
  const imports = objOf(answer, "imports"); // each block whenever its own data has a value, also when the whole answer is could-not-run
  const modules = rowsOf(answer, "modules");
  const own = objOf(answer, "tests");
  const pins = objOf(answer, "pin_map");
  const count = (template: string | undefined, values: Record<string, unknown>): string =>
    Object.entries(values).reduce((line, [k, v]) => line.replace("{" + k + "}", String(v)), template ?? "");
  const has = (value: object): boolean => Object.keys(value).length > 0;
  if (has(imports)) block("checkImports", "imports", [
    typeof imports.imported === "number" ? count(words.checkImportsCount, imports) : wordOf(words, "checkState", text(imports.state)) ?? text(imports.state),
    list(modules.map((m) => [text(m.module), text(m.status), text(m.detail)].filter(Boolean).join(": ")), "modules"), // one line for each module
  ]);
  if (has(own)) block("checkTests", "tests", [
    own.state === "recorded" ? count(words.checkTestsCount, own) : wordOf(words, "checkState", text(own.state)) ?? text(own.state),
    ...(Array.isArray(own.failed) && own.failed.length > 0 ? [list(own.failed.map(String), "failed")] : []),
  ]);
  if (has(pins)) {
    const rows = Array.isArray(pins.used_names) ? (pins.used_names as Array<Record<string, unknown>>) : [];
    const used = el("ul", undefined, "chips used");
    for (const row of rows) {
      const found = row.in_map === true;
      const chip = el("li", undefined, found ? "found" : "missing");
      chip.append(el("span", text(row.name)), el("span", (found ? words.checkPinFound : words.checkPinMissing) ?? "", "mark"));
      used.append(chip);
    }
    const unused = Array.isArray(pins.unused_names) && pins.unused_names.length > 0 ? el("details", undefined, "unused") : null;
    if (unused !== null) unused.append(el("summary", text(pins.unused)), list((pins.unused_names as unknown[]).map(String), "chips"));
    const heading = pins.state === "recorded" ? text(pins.heading) : wordOf(words, "checkState", text(pins.state)) ?? text(pins.state);
    block("checkPinMap", "pin_map", [
      ...(heading !== "" ? [heading] : []),
      ...(rows.length > 0 ? [used] : []),
      ...(unused !== null ? [unused] : []),
      ...(Array.isArray(pins.not_compared) && pins.not_compared.length > 0 ? [list(pins.not_compared.map((m) => text((m as Record<string, unknown>).file) + ":" + String((m as Record<string, unknown>).line)), "not-compared")] : []),
    ]);
  }
}

export class CheckView implements ToolView {
  private held = new HeldCall();

  // `op` is the tool the view runs again, `prefix` the start of the shell's word keys (`checkRun`, `designRun`), `body` draws the answer. `ownSteps`: the view
  // draws the answer's button steps itself, beside "again": after it when Python sends a `firmware_button` word (a problem was found), else before it.
  constructor(private op = "check-firmware", private prefix = "check", private body: CheckBody = firmwareBody, private ownSteps = false) {}

  began(): void {
    this.held.began();
  }

  ended(...told: Parameters<HeldCall["ended"]>): void {
    this.held.ended(...told);
  }

  paint(doc: Document, root: HTMLElement, state: ScreenState, screen: ToolScreen, tools: readonly ListedTool[]): void {
    const words = root.dataset;
    const el = elFor(doc);
    const word = (name: string): string | undefined => words[this.prefix + name]; // the shell's `data-<prefix>-<name>`
    const { busy, back, asking, answer: given, refusal, code, partial } = this.held.shown(state, words, this.prefix + "Stopped", true);
    const answer = given ?? partial; // a could-not-run envelope came as an error: it still holds the data that was read
    // The design screen draws the verdict, the counts and the rows itself: the core's Finding sentences stay for the chat (P1790). A refusal has no rows, so it keeps them.
    const hideFindings = this.prefix === "design" && rowsOf(answer, "results").length > 0;
    // P1854: a screen with the core's verdict says its own answer, so the maker's page draws no "spark answers" line over it.
    const verdictShown = !screen.mode.rawRows && text(valueOf(answer, "verdict")) !== "";
    const shown = answer && { ...answer, data: [], findings: hideFindings ? null : answer.findings, steps: this.ownSteps ? [] : answer.steps };
    paintScreen(doc, root, { ...state, stage: "answer", fields: [], card: null, answer: shown, refusal: partial !== null && given === null ? null : refusal, outcome: verdictShown ? null : given === null && partial !== null ? "ran" : back && answer !== null ? "written" : state.outcome }, screen, tools);

    const blocks = el("div", undefined, "check-blocks" + (this.prefix === "check" ? "" : " " + this.prefix)); // one reserved row in the working and the answer states
    blocks.tabIndex = -1;
    if (!busy && answer !== null) this.body(doc, el, words, answer, blocks);
    if (busy) {
      blocks.dataset[this.prefix + "Working"] = "";
      blocks.append(el("p", word("Working") ?? "", "check-working")); // P1758: the box says that the check runs
    }
    if (busy || blocks.children.length > 0) root.append(blocks); // no reserved gap above a yes card or a form
    if (!busy && valueOf(answer, "written") === true) root.append(el("p", word("Written") ?? "", "written"));

    const button = (content: string, name: string, onClick: () => void, cls = "check-run"): HTMLButtonElement => {
      const made = el("button", content, cls);
      made.type = "button";
      made.dataset[name] = "";
      made.addEventListener("click", onClick);
      return made;
    };
    const done = state.stage === "answer" || back;
    if (asking && state.card !== null) {
      root.append(...yesButtons(doc, words, state.card, { label: word("Run") ?? "Check", key: this.prefix + "Run", cls: "check-run" }, { key: this.prefix + "Cancel", cls: "check-cancel" }, screen));
    } else if (busy) {
      const wait = button(word("Run") ?? "Check", this.prefix + "Working", () => {});
      wait.disabled = true;
      root.append(wait);
    } else if (!done) root.append(button(word("Run") ?? "Check", this.prefix + "Run", () => void screen.submit({})));
    else {
      const waiting = refusal !== null && code === "write_running"; // another write is running: the same press would repeat the refusal
      const again = button(waiting ? word("Waiting") ?? "Wait" : word("Again") ?? "Check again", this.prefix + (waiting ? "Waiting" : "Again"), () => screen.open(this.op, true)); // `go` keeps the yes card from coming back to the last answer (P1790, P1828)
      again.disabled = waiting;
      const anyway = text(valueOf(answer, "firmware_button")); // Python's word after a problem: the next step stays, and comes after "again"
      const nextFirst = anyway === ""; // the board: with no problem the next step is the green one, after a problem "again" is
      const offered = this.ownSteps ? (answer?.steps ?? []).filter((step) => step.button) : [];
      const next = offered.map((step) => button(anyway || step.label, this.prefix + "Next", () => screen.open(step.op, true, step.values), nextFirst ? "check-run" : "check-next"));
      // The step's own reason, above the buttons: the look's says to wire the board first. The design screen says its own words.
      if (this.prefix === "check") root.append(...offered.map((step) => el("p", step.why, "check-next-why")));
      if (nextFirst && next.length > 0) again.className = "check-next";
      root.append(...(nextFirst ? [...next, again] : [again, ...next]));
    }
    this.held.focusOnce(blocks as unknown as { focus?: () => void }, busy ? null : answer);
  }
}
