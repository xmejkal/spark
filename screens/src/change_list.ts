// The change list of a move's preview (P1705): one button per change, in Python's groups ("Moved 1", "Fitted 3", "Wires 5"), under the board. The pure half
// (`changeRows`) turns Python's `groups` into rows and counts, sorts and writes nothing; the DOM half (`wireChangeList`) draws the buttons and looks at one
// change at a time: a click or Enter on its button sets `data-looking` on the marks and dims the other changes (the page's CSS), and the parts at the
// ends of a looked wire stay at full strength. Again, Esc or a click on the empty board gives back all of them. What is looked at is view state, never
// a record; it reaches Claude as one line through the ContextSink, as a pick does.
import { type ContextSink, pickLine } from "./context_sink";
import type { Preview } from "./envelope";
import { INK } from "./preview_marks";

export interface ChangeRow {
  index: number; // the change's place among all the members, in order: its marks' class `change-<index>`
  label: string; // the button's text: a part's id and Python's tag, a join's subject (its words up to the colon)
  words: string; // Python's sentence of what changed
  because: string | null;
  color: string | null; // a join's wire color for its dot (ink when Python names none); a part has none
  step: number | null; // a join's step number; a part has none
  part: string | null;
  parts: string[]; // the parts at a join's ends
}
export interface ChangeGroupRows {
  label: string;
  members: ChangeRow[];
}

// The rows of a preview, in the order of Python's `groups` (an older preview has none: no rows).
export function changeRows(preview: Preview): ChangeGroupRows[] {
  let index = 0;
  return (preview.groups ?? []).map((group) => ({
    label: group.words,
    members: group.members.map((member): ChangeRow => {
      if ("part" in member) {
        const part = preview.parts.find((p) => p.id === member.part)!; // envelope.ts refuses a member the preview does not hold
        return { index: index++, label: `${part.id} ${part.tag}`, words: part.words ?? "", because: part.because ?? null, color: null, step: null, part: part.id, parts: [] };
      }
      const join = preview.joins.find((j) => j.step === member.step)!;
      const words = join.words ?? "";
      return { index: index++, label: words.split(": ")[0], words, because: join.because ?? null, color: join.color ?? INK, step: join.step, part: null, parts: join.parts ?? [] };
    }),
  }));
}

// What the DOM half needs of the elements: the real ones, or a test's.
export interface ChangeListHost {
  list: HTMLElement; // `#changes`: its data-label ("Changes:"), data-looking-label ("Looking at:") and data-hint (how to go back)
  marks: Element; // the marks group, whose `.change-<i>` groups are dimmed
  sheet: HTMLElement; // a click on the empty board goes back to all (its one onclick: a redraw replaces it)
  sink?: ContextSink;
}
export interface ChangeList {
  look(index: number | null): void;
  clear(): void;
}

const element = (doc: Document, name: string, attrs: Record<string, string> = {}, text?: string): HTMLElement => {
  const el = doc.createElement(name);
  for (const [key, value] of Object.entries(attrs)) el.setAttribute(key, value);
  if (text !== undefined) el.textContent = text;
  return el;
};

// Draw the list into `host.list` (emptied first) and return its controls. A preview with no rows hides the list.
export function wireChangeList(doc: Document, host: ChangeListHost, preview: Preview): ChangeList {
  const groups = changeRows(preview);
  const rows = groups.flatMap((g) => g.members);
  const { list } = host;
  list.replaceChildren();
  list.dataset.empty = rows.length === 0 ? "true" : "false";
  const buttons: HTMLElement[] = [];
  const said = element(doc, "p", { class: "looking" });
  let looked: number | null = null;

  const look = (index: number | null): void => {
    const was = looked;
    looked = index;
    const row = index === null ? null : rows[index];
    if (row) host.marks.setAttribute("data-looking", String(index));
    else host.marks.removeAttribute("data-looking");
    const lit = new Set<number>(row ? [row.index, ...rows.filter((r) => r.part !== null && row.parts.includes(r.part)).map((r) => r.index)] : []);
    for (const r of rows) host.marks.querySelector(`.change-${r.index}`)?.classList.toggle("looked", lit.has(r.index));
    buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(i === index)));
    said.replaceChildren(...(row ? [element(doc, "strong", {}, row.words), ...(row.because ? [element(doc, "span", { class: "because" }, row.because)] : []), element(doc, "span", { class: "hint" }, list.dataset.hint ?? "")] : []));
    if (host.sink && (row || was !== null)) host.sink.tell(row ? pickLine(list.dataset.lookingLabel ?? "", row.words) : "");
  };
  const toggle = (index: number): void => look(looked === index ? null : index);

  const body = element(doc, "div", { class: "change-groups" });
  for (const group of groups) {
    const details = element(doc, "details", { open: "" });
    details.appendChild(element(doc, "summary", {}, group.label));
    for (const row of group.members) {
      const button = element(doc, "button", { type: "button", "aria-pressed": "false", ...(row.because ? { title: row.because } : {}) });
      if (row.color !== null) {
        const dot = element(doc, "i", { class: "dot" });
        dot.style.background = row.color;
        button.appendChild(dot);
      }
      if (row.step !== null) button.appendChild(element(doc, "b", { class: "step" }, String(row.step)));
      button.appendChild(element(doc, "span", {}, row.label));
      button.addEventListener("click", () => toggle(row.index));
      buttons.push(button);
      details.appendChild(button);
    }
    body.appendChild(details);
  }
  list.append(element(doc, "span", { class: "label" }, list.dataset.label ?? ""), body, said);
  host.sheet.onclick = () => look(null);
  return { look, clear: () => look(null) };
}
