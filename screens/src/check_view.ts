// The firmware check page (P1691): `check-firmware` drawn as three blocks (imports, own tests, pin map) under `paintScreen`'s toolbar, outcome line,
// findings and notes. The view holds no sentence and no judgement: every number, name and state is Python's, a block is flagged only from the answer's
// `data.statuses`, and the labels are the shell's `data-check-*`. The press is the yes card's (the check runs the project's own tests and writes its record).
import { HeldCall } from "./held_call";
import { paintScreen, wordOf, yesWords, type ListedTool, type ScreenState, type ToolScreen, type ToolView } from "./tool_screen";
import { fillsList } from "./yes_card";
import { elFor, objOf, rowsOf, text, valueOf } from "./view_parts";

export class CheckView implements ToolView {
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
    const { busy, back, answer: given, refusal, code, partial } = this.held.shown(state, words, "checkStopped", true);
    const answer = given ?? partial; // a could-not-run envelope came as an error: it still holds the data that was read
    paintScreen(doc, root, { ...state, stage: "answer", fields: [], card: null, answer: answer && { ...answer, data: [] }, refusal: partial !== null && given === null ? null : refusal, outcome: given === null && partial !== null ? "ran" : back && answer !== null ? "written" : state.outcome }, screen, tools);

    const blocks = el("div", undefined, "check-blocks"); // one reserved row in the working and the answer states
    blocks.tabIndex = -1;
    const statuses = objOf(answer, "statuses");
    const block = (name: string, key: string, lines: Array<string | HTMLElement>): void => {
      const made = el("section", undefined, "check-block" + (!busy && answer !== null && text(statuses[key]) !== "" && statuses[key] !== "ok" ? " flagged" : ""));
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
    if (!busy && answer !== null) { // each block whenever its own data has a value, also when the whole answer is could-not-run
      const imports = objOf(answer, "imports");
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
      if (has(pins)) block("checkPinMap", "pin_map", [
        pins.state === "recorded" ? count(words.checkUsed, pins) : wordOf(words, "checkState", text(pins.state)) ?? text(pins.state),
        list(Array.isArray(pins.names) ? pins.names.map(String) : [], "chips"),
        ...(Array.isArray(pins.missing) && pins.missing.length > 0 ? [list(pins.missing.map((m) => text((m as Record<string, unknown>).name)), "missing")] : []),
        ...(Array.isArray(pins.not_compared) && pins.not_compared.length > 0 ? [list(pins.not_compared.map((m) => text((m as Record<string, unknown>).file) + ":" + String((m as Record<string, unknown>).line)), "not-compared")] : []),
      ]);
    }
    if (busy) blocks.dataset.checkWorking = "";
    if (busy || blocks.children.length > 0) root.append(blocks); // no reserved gap above a yes card or a form
    if (!busy && valueOf(answer, "written") === true) root.append(el("p", words.checkWritten ?? "", "written"));

    const button = (content: string, name: string, onClick: () => void, cls = "check-run"): HTMLButtonElement => {
      const made = el("button", content, cls);
      made.type = "button";
      made.dataset[name] = "";
      made.addEventListener("click", onClick);
      return made;
    };
    const done = state.stage === "answer" || back;
    if (state.stage === "yes" && !back && state.card !== null) {
      root.append(el("p", yesWords(words, state.card), "yes-says"));
      const fills = fillsList(doc, words, state.card);
      if (fills !== null) root.append(fills);
      root.append(button(words.checkRun ?? "Check", "checkRun", () => void screen.yes()), button(words.cancel ?? "Cancel", "checkCancel", () => screen.cancel(), "check-cancel"));
    } else if (busy) {
      const wait = button(words.checkRun ?? "Check", "checkWorking", () => {});
      wait.disabled = true;
      root.append(wait);
    } else if (!done) root.append(button(words.checkRun ?? "Check", "checkRun", () => void screen.submit({})));
    else {
      const waiting = refusal !== null && code === "write_running"; // another write is running: the same press would repeat the refusal
      const again = button(waiting ? words.checkWaiting ?? "Wait" : words.checkAgain ?? "Check again", waiting ? "checkWaiting" : "checkAgain", () => {
        screen.open("check-firmware");
        void screen.submit({});
      });
      again.disabled = waiting;
      root.append(again);
    }
    this.held.focusOnce(blocks as unknown as { focus?: () => void }, busy ? null : answer);
  }
}
