// The small parts that the tools' own views share (P1690, P1691): reading an answer's data rows by key and making an element.
import { viewOf, type EnvelopeView, type StepView } from "./envelope_view";
import type { OperationRunner, RunResult } from "./operation_runner";

export type Obj = Record<string, unknown>;
// The shell's word of a key with a part in it: `data-effect-writes` is `wordOf(words, "effect", "writes")`.
export const wordOf = (words: Record<string, string | undefined>, key: string, part: string): string | undefined =>
  words[key + part.charAt(0).toUpperCase() + part.slice(1).replace(/-(.)/g, (_, c: string) => c.toUpperCase())];

export const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);
export const text = (v: unknown): string => (typeof v === "string" ? v : "");
/** What a press says when a write got no answer. It may have run: no "try again", which would do it twice. */
export const UNHEARD = "No answer came. Open this again to see whether it went through.";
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
  if (tag === "style") made.nonce = doc.querySelector<HTMLStyleElement>("style[nonce]")?.nonce ?? ""; // the page behind a sign-in takes only a style with its own word, and a package can put a style of its own first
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
const STAGE_WORD: Record<string, string> = { running: "now", "not tried": "", waiting: "" };
export const stageClass = (status: string): string => STAGE_CLASS[status] ?? "failed";

// One chip for each row of an answer's `stages` (P1692): its name and detail, and for a status that is not ok the status and the
// code. Every word is Python's. A stage the answer leaves out is not drawn.
export const stageChips = (el: ReturnType<typeof elFor>, rows: Obj[], chips: HTMLElement = el("ul", undefined, "stages")): HTMLElement => {
  for (const stage of rows) {
    const status = text(stage.status);
    const chip = el("li", undefined, "chip " + stageClass(status));
    chip.dataset.stageStatus = status;
    chip.append(el("span", text(stage.name), "name"), el("span", text(stage.detail), "detail"));
    const said = STAGE_WORD[status] ?? status; // the person's word for a live stage; a failure keeps Python's
    if (status !== "ok") chip.append(...(said ? [el("span", said, "status")] : []), ...(text(stage.code) ? [el("span", text(stage.code), "code")] : []));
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

// What a press may open outside the card: an https page, or a question in the Claude app, which fills it in and sends nothing. The same rule as
// `opens` in platform_base/screens/check.py.
export const opens = (url: string): boolean => url.startsWith("https://") || /^claude:\/\/claude\.ai\/new\?q=[!-"$%'-~]+$/.test(url);

// One plain mail address, so that no second one and no hidden copy goes along. The same rule as `one_address` in platform_base/screens/check.py.
const ADDRESS = /^[\w.+-]+@[\w-]+(\.[\w-]+)+$/;
/** The address (RFC 6068) that opens a new mail in the person's own mail app, filled in and not sent; "" when `to` is given and is not one plain address. */
export const mailTo = (to: string, subject: string, body: string): string =>
  to && !ADDRESS.test(to) ? "" : `mailto:${to}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body.replace(/\r?\n/g, "\r\n"))}`;

/** Tells the look what kind of thing the drawn screen shows, from the `kind` of its file: a scene of the design has a color for it. */
export const showKind = (root: HTMLElement): void => {
  const kind = root.querySelector?.<HTMLElement>("[data-kind]")?.dataset.kind ?? "";
  root.style.setProperty?.("--kind-of", /^[a-z][a-z-]*$/.test(kind) ? `var(--look-kind-${kind})` : "");
};

// A field that a card keeps over a redraw loses its focus as it moves: this puts the focus and the caret back where they were. One that is made
// again is known by its id, a field with none by its `aria-label` when no other has it, and a button or a fold by its words, while there are as many of them as before.
export function caretOf(doc: Document, root: HTMLElement): () => void {
  const field = doc.activeElement as HTMLElement | null, at = doc.getSelection?.();
  const { anchorNode, anchorOffset = 0, focusNode, focusOffset = 0 } = at ?? {};
  const words = (one: Element): string | null => one.getAttribute("aria-label") ?? one.textContent;
  const named = field && !field.id && ["input", "textarea", "select"].includes(field.localName) ? field.getAttribute("aria-label") : null;
  const same = field && ["button", "summary"].includes(field.localName) ? words(field) : named; // what it said before
  const alike = (): HTMLElement[] => (same === null ? [] : [...root.querySelectorAll<HTMLElement>(field!.localName)].filter((one) => words(one) === same && (one as HTMLInputElement).type === (field as HTMLInputElement).type));
  const before = alike(), nth = before.indexOf(field!);
  const { selectionStart: from = null, selectionEnd: to = null } = (field ?? {}) as Partial<HTMLInputElement>;
  return () => {
    if (!field?.isConnected && (nth >= 0 || field?.id)) {
      const again = alike(), byId = (one: HTMLElement): boolean => one.id === field!.id;
      const now = (nth < 0 ? [...root.querySelectorAll<HTMLElement>(field!.localName)].find(byId)
        : again.length === before.length && (named === null || again.length === 1) ? again[nth] : undefined) as HTMLInputElement | undefined; // else it can be another thing's
      now?.focus({ preventScroll: true });
      if (from !== null && now && now.selectionStart !== null) now.setSelectionRange(from, to); // a number or a date has no caret, and throws
      return;
    }
    if (!field?.isConnected || field === doc.body || field === doc.activeElement) return;
    field.focus({ preventScroll: true });
    if (field.isContentEditable && anchorNode && focusNode && field.contains(anchorNode)) at?.setBaseAndExtent(anchorNode, anchorOffset, focusNode, focusOffset);
  };
}

// An open field that a redraw wants again stays where it is: a move takes a phone's keyboard away. `staying` gives a mark for an element that is on the screen
// already, and else the element itself, and `drawAround` draws everything around the element of a mark again.
const marked = new WeakMap<Node, HTMLElement>();
export function staying(el: (tag: "i") => HTMLElement, box: HTMLElement): HTMLElement {
  if (!box.isConnected) return box;
  const mark = el("i");
  marked.set(mark, box);
  return mark;
}
const marksIn = (node: Node): Node[] => (marked.has(node) ? [node] : [...((node as Element).children ?? [])].flatMap(marksIn));
const became = new WeakMap<Node, HTMLElement>();
/** The group that is on the screen for a drawn one: the old one where it stayed for a field in it. */
export const onScreen = (box: HTMLElement): HTMLElement => became.get(box) ?? box;
// A group around the field stays too, so it takes the class, the label and the look of the new one. What it listens to stays as it was at the first draw,
// and a fold that the person opened stays open.
function looksLike(old: HTMLElement, fresh: HTMLElement): void {
  for (const name of old.getAttributeNames()) if (name !== "style" && name !== "open" && !fresh.hasAttribute(name)) old.removeAttribute(name);
  for (const name of fresh.getAttributeNames()) if (name !== "style") old.setAttribute(name, fresh.getAttribute(name)!);
  if (fresh.ontoggle) Object.assign(old, { open: (fresh as HTMLDetailsElement).open, ontoggle: fresh.ontoggle }); // it knows which folds of its answer are open
  old.style.cssText = fresh.style.cssText; // a card's rules refuse a style that comes as an attribute
  became.set(fresh, old);
}
/** Puts `fresh` in the place of all that `old` holds, but for the elements that stay and the groups around them. */
export function drawAround(old: Element, fresh: Node[]): void {
  if (!fresh.some((node) => marksIn(node).length)) return void old.replaceChildren(...fresh);
  const taken = new Set<Node>(), stayed = new Map<Node, Node>(); // what was on the screen already, and the new group whose place it takes
  const want = fresh.map((node) => {
    const boxes = marksIn(node).map((mark) => marked.get(mark)!);
    if (!boxes.length) return node;
    const box = boxes[0]!, mine = marked.has(node);
    const here = mine ? (box.parentNode === old ? box : undefined) : [...old.children].find((one) => !taken.has(one) && one !== box && one.localName === (node as Element).localName && one.contains(box));
    if (here) return taken.add(here), mine || stayed.set(here, node), here;
    if (!mine) marksIn(node).forEach((mark) => (mark as Element).replaceWith(marked.get(mark)!)); // no such group was here, so its fields move
    return mine ? box : node;
  });
  for (const node of [...old.childNodes]) if (!taken.has(node)) node.remove();
  // The one that the person is in never moves: the others go around it.
  const active = old.ownerDocument?.activeElement ?? null, kept = want.filter((node) => taken.has(node)), pivot = Math.max(0, want.indexOf(kept.find((node) => node.contains(active)) ?? kept[0]!));
  if (want[pivot]!.parentNode !== old) old.append(want[pivot]!);
  for (let i = pivot; i--; ) if (want[i]!.nextSibling !== want[i + 1]) old.insertBefore(want[i]!, want[i + 1]!);
  for (let i = pivot + 1; i < want.length; i++) if (want[i - 1]!.nextSibling !== want[i]) old.insertBefore(want[i]!, want[i - 1]!.nextSibling);
  for (const [group, node] of stayed) looksLike(group as HTMLElement, node as HTMLElement), drawAround(group as Element, [...node.childNodes]);
}
