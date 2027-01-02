// The body of the design checks page (P1790): `check-design` drawn as a verdict line, a counts line and one row for each check, inside `CheckView`
// (check_view.ts). The view holds no sentence, no count and no verdict: the verdict, the counts and every row's name and second line are Python's
// (`check_design.py`'s page words, which the server puts in place of the chat's), a row's mark comes from its `status` alone, and the labels ("Problem:", "Fix:",
// the screen reader's marks) are the shell's `data-design-*`. A fix shows only where Python gave its page form (`fixes_on_page`).
// story: story-check-my-own-design
// story: story-check-the-design
import type { CheckBody } from "./check_view";
import { rowsOf, text, valueOf } from "./view_parts";

// The row's class by the check's status: ok is a tick, skipped a grey dash, could-not-run a grey question mark, and problems a red mark.
const MARK: Record<string, string> = { ok: "ok", skipped: "skipped", "could-not-run": "blind", problems: "problem" };

export const designBody: CheckBody = (doc, el, words, answer, blocks) => {
  const marks: Record<string, string | undefined> = { ok: words.designMarkOk, skipped: words.designMarkSkipped, blind: words.designMarkBlind, problem: words.designMarkProblem };
  const verdict = text(valueOf(answer, "verdict"));
  const counts = text(valueOf(answer, "counts"));
  const box = el("div", undefined, "verdict-box"); // P1807: both lines in the one dark box
  box.setAttribute("role", "status"); // it is the answer's line: the maker's page draws no outcome line (P1854)
  if (verdict !== "") box.append(el("p", verdict, "verdict-line"));
  if (counts !== "") box.append(el("p", counts, "counts-line"));
  if (verdict !== "" || counts !== "") blocks.append(box);
  const list = el("ul", undefined, "design-rows");
  const strings = (value: unknown): string[] => (Array.isArray(value) ? value.map(String) : []);
  const line = (label: string | undefined, content: string, cls: string): HTMLElement => {
    const made = el("li", undefined, cls);
    made.append(el("span", label ?? "", "label"), el("span", " " + content));
    return made;
  };
  for (const result of rowsOf(answer, "results")) {
    const kind = MARK[text(result.status)] ?? "blind";
    const row = el("li", undefined, "design-row " + kind);
    row.dataset.checkRow = text(result.check);
    const head = el("p", undefined, "design-head");
    head.append(el("span", undefined, "mark"), el("span", marks[kind] ?? "", "sr-only"), el("span", " " + text(result.what), "what"));
    row.append(head);
    if (text(result.says) !== "") row.append(el("p", text(result.says), "says"));
    const lines = el("ul", undefined, "design-lines");
    const fixes = Array.isArray(result.fixes_on_page) ? result.fixes_on_page : [];
    strings(result.problems_on_page ?? result.problems).forEach((problem, i) => {
      lines.append(line(words.designProblem, problem, "problem-line"));
      if (typeof fixes[i] === "string" && fixes[i] !== "") lines.append(line(words.designFix, fixes[i] as string, "fix-line"));
    });
    for (const item of strings(result.unchecked_on_page ?? result.unchecked)) lines.append(line(words.designUnchecked, item, "unchecked-line"));
    for (const item of strings(result.unmeasured_on_page)) lines.append(line(words.designUnmeasured, item, "unmeasured-line"));
    if (lines.children.length > 0) row.append(lines);
    list.append(row);
  }
  blocks.append(list);
};
