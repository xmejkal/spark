// The small parts that the tools' own views share (P1690, P1691): reading an answer's data rows by key and making an element.
import { viewOf, type EnvelopeView, type StepView } from "./envelope_view";
import type { OperationRunner, RunResult } from "./operation_runner";

export type Obj = Record<string, unknown>;
// The shell's word of a key with a part in it: `data-effect-writes` is `wordOf(words, "effect", "writes")`.
export const wordOf = (words: Record<string, string | undefined>, key: string, part: string): string | undefined =>
  words[key + part.charAt(0).toUpperCase() + part.slice(1).replace(/-(.)/g, (_, c: string) => c.toUpperCase())];

export const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);
export const text = (v: unknown): string => (typeof v === "string" ? v : "");
export const rowsOf = (answer: EnvelopeView | null, key: string): Obj[] => {
  const value = answer?.data.find((row) => row.key === key)?.value;
  return Array.isArray(value) ? value.filter(isObj) : [];
};
export const objOf = (answer: EnvelopeView | null, key: string): Obj => {
  const value = answer?.data.find((row) => row.key === key)?.value;
  return isObj(value) ? value : {};
};
export const valueOf = (answer: EnvelopeView | null, key: string): unknown => answer?.data.find((row) => row.key === key)?.value;

// The start of the page after one that began at `start` (P1689, P1769): Python's `shown` further; null at its `total`, at no `truncated` (one page)
// and at a page that shows nothing.
export const nextStart = (t: EnvelopeView["truncated"], start: number): number | null => {
  if (t === null || t.shown <= 0) return null;
  const next = start + t.shown;
  return next >= t.total ? null : next;
};

// The pages of a paged tool from `start` (P1769): `op` with `values` and the page's `start`, each ok page
// handed to `onPage` with its answer. A failed page goes to `onFail` and ends the load. False when the load stopped (a failed page, or a screen
// that is no longer the current one), true when every page came.
export async function loadPages(runner: OperationRunner, op: string, values: Record<string, unknown>, isCurrent: () => boolean,
  onPage: (page: EnvelopeView, structured: Record<string, unknown>) => void, onFail: (ran: RunResult & { ok: false }) => void, start = 0): Promise<boolean> {
  let at: number | null = start;
  while (at !== null && isCurrent()) {
    const ran = await runner.run(op, { ...values, start: at });
    if (!isCurrent()) return false;
    if (!ran.ok) {
      onFail(ran);
      return false;
    }
    const page = viewOf(ran.structured, []);
    onPage(page, ran.structured);
    at = nextStart(page.truncated, at);
  }
  return at === null;
}

// `el(tag, text, class)`: an element whose text goes in by `textContent`, never as markup.
export const elFor = (doc: Document) => <K extends keyof HTMLElementTagNameMap>(tag: K, content?: string, cls?: string): HTMLElementTagNameMap[K] => {
  const made = doc.createElement(tag);
  if (content !== undefined) made.textContent = content;
  if (cls) made.className = cls;
  return made;
};

// What an element means (platform_base/design.py, MEANINGS): the code says it, and the design gives the color and the icon (app.css). The
// word is for a screen reader. A word that this page does not know changes nothing.
export const MEANINGS: Record<string, string> = { success: "Success", warning: "Warning", error: "Error", working: "Working", "input-required": "Waiting for you" };
export const means = <E extends HTMLElement>(el: ReturnType<typeof elFor>, made: E, meaning: string, words: string): E => {
  if (!Object.hasOwn(MEANINGS, meaning)) {
    made.textContent = words;
    return made;
  }
  made.dataset.means = meaning;
  const mark = el("span", undefined, "means");
  mark.setAttribute("role", "img");
  mark.setAttribute("aria-label", MEANINGS[meaning]);
  made.replaceChildren(mark, el("span", words));
  return made;
};

// A question box (P1769, P1900): Python's sentence, then the controls that answer it, so every screen asks in one look.
export const questionBox = (el: ReturnType<typeof elFor>, sentence: string, ...controls: HTMLElement[]): HTMLElement => {
  const box = el("div", undefined, "question");
  box.append(el("p", sentence), ...controls);
  return box;
};

// The parts of a Keep refused as changed since the preview (P1809): a red strip, like any outcome that is not ok, that holds Python's sentence, and under it
// the fix as a plain muted line when there is one (a preview with no Keep has none).
export const refusalParts = (el: ReturnType<typeof elFor>, lines: readonly string[]): HTMLElement[] => {
  const strip = el("div", undefined, "outcome problems refusal-strip");
  strip.setAttribute("role", "status");
  strip.append(el("p", lines[0]));
  return lines.length > 1 ? [strip, el("p", lines[1], "refusal-fix")] : [strip];
};

// ok is done; skipped is amber and is no pass; running is the working chip's look; not tried and waiting are quiet (the live build, P1700); anything else
// (could-not-run, problems) is failed.
const STAGE_CLASS: Record<string, string> = { ok: "done", skipped: "skipped", running: "working", "not tried": "nt", waiting: "nt" };
export const stageClass = (status: string): string => STAGE_CLASS[status] ?? "failed";

// One chip for each row of an answer's `stages` (P1692): its name and detail, and for a status that is not ok the status and the
// code. Every word is Python's. A stage the answer leaves out is not drawn.
export const stageChips = (el: ReturnType<typeof elFor>, rows: Obj[], chips: HTMLElement = el("ul", undefined, "stages")): HTMLElement => {
  for (const stage of rows) {
    const status = text(stage.status);
    const chip = el("li", undefined, "chip " + stageClass(status));
    chip.dataset.stageStatus = status;
    chip.append(el("span", text(stage.name), "name"), el("span", text(stage.detail), "detail"));
    if (status !== "ok") chip.append(el("span", status, "status"), ...(text(stage.code) ? [el("span", text(stage.code), "code")] : []));
    chips.append(chip);
  }
  return chips;
};

// A step for the person's own terminal (P1691): its why, then the line to copy; the card holds no other button. `warning` (P1692, an element made
// from the shell's words) goes before the Copy line.
export const lineCard = (el: ReturnType<typeof elFor>, words: Record<string, string | undefined>, step: Pick<StepView, "why" | "line">, warning?: HTMLElement): HTMLElement => {
  const card = el("div", undefined, "line-card");
  card.append(el("p", step.why));
  if (warning) card.append(warning);
  if (step.line === null) card.append(el("span", words.noLine ?? "", "no-line"));
  else {
    card.append(...copyLine(el, words, step.line));
  }
  return card;
};

// Copy `text` (P1758): the clipboard first. Where it is refused or missing, as in a card's frame without the clipboard permission,
// `select` selects the text and the browser's older copy command copies the selection; that counts only when its copy event fired,
// as the command answers true even when nothing was copied. True when the text was copied. Call it from the press, which allows the command.
export async function copyText(doc: Pick<Document, "execCommand" | "addEventListener" | "removeEventListener"> | null | undefined,
  text: string, select: () => void): Promise<boolean> {
  try {
    if (navigator.clipboard) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch {
    // refused: the older command below
  }
  select();
  if (typeof doc?.execCommand !== "function") return false;
  let fired = false;
  const heard = (): void => void (fired = true);
  doc.addEventListener("copy", heard);
  try {
    doc.execCommand("copy");
  } catch {
    // no such command: not copied
  } finally {
    doc.removeEventListener("copy", heard);
  }
  return fired;
}

const COPY_SAID_MS = 2000; // how long the button says "Copied." (P1758)

// A line to copy (P1257, taken out of `lineCard`): the `<code>` line and its Copy button, which puts the line on the clipboard.
export const copyLine = (el: ReturnType<typeof elFor>, words: Record<string, string | undefined>, line: string): HTMLElement[] => {
  const copy = el("button", words.copy ?? "Copy");
  const code = el("code", line);
  copy.type = "button";
  let moment: ReturnType<typeof setTimeout> | undefined; // one moment at a time: a second click starts it again
  const said = (told: string | undefined): void => { // the answer is on the button itself, and the button's own word comes back
    copy.textContent = told ?? "";
    clearTimeout(moment);
    moment = setTimeout(() => void (copy.textContent = words.copy ?? "Copy"), COPY_SAID_MS);
  };
  copy.addEventListener("click", () => {
    // where it cannot copy, the line is selected for a hand copy (as tell_copy's select)
    const select = (): void => code.ownerDocument?.defaultView?.getSelection()?.selectAllChildren(code);
    void copyText(code.ownerDocument, line, select).then((copied) => said(copied ? words.copied ?? "Copied." : words.copyFailed));
  });
  return [code, copy];
};
