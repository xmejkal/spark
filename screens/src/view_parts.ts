// The small parts that the tools' own views share (P1690, P1691): reading an answer's data rows by key and making an element.
import type { EnvelopeView } from "./envelope_view";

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
