// The small parts that the tools' own views share (P1690, P1691): reading an answer's data rows by key and making an element.
import type { EnvelopeView, StepView } from "./envelope_view";

export type Obj = Record<string, unknown>;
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

// `el(tag, text, class)`: an element whose text goes in by `textContent`, never as markup.
export const elFor = (doc: Document) => <K extends keyof HTMLElementTagNameMap>(tag: K, content?: string, cls?: string): HTMLElementTagNameMap[K] => {
  const made = doc.createElement(tag);
  if (content !== undefined) made.textContent = content;
  if (cls) made.className = cls;
  return made;
};

// ok is done; skipped is amber and is no pass; anything else (could-not-run, problems) is failed.
export const stageClass = (status: string): string => (status === "ok" ? "done" : status === "skipped" ? "skipped" : "failed");

// One chip for each row of an answer's `stages` (build's and deploy's, P1692): its name and detail, and for a status that is not ok the status and the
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
export const lineCard = (el: ReturnType<typeof elFor>, words: Record<string, string | undefined>, step: StepView, warning?: HTMLElement): HTMLElement => {
  const card = el("div", undefined, "line-card");
  card.append(el("p", step.why));
  if (warning) card.append(warning);
  if (step.line === null) card.append(el("span", words.noLine ?? "", "no-line"));
  else {
    const line = step.line;
    const copy = el("button", words.copy ?? "Copy");
    copy.type = "button";
    copy.addEventListener("click", () => void navigator.clipboard?.writeText(line));
    card.append(el("code", line), copy);
  }
  return card;
};
