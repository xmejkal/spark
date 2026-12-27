// What a person reads in place of what the code names (need-cards-look-good): a tool's title, a key, an answer's data and a
// yes card's values, each in words. The raw ids and JSON stay under Details.
import type { DataRow } from "./envelope_view";

const LABEL_META = "spark/label"; // the same key as yes_card.ts's LABEL_META, kept here so that this file imports no view

export interface Row { label: string; text?: string; list?: string[] }

/** A code name in words: `next_step`, `next-step` and `nextStep` are all "Next step". */
export function wordsOf(name: string): string {
  const words = name.replace(/([a-z0-9])([A-Z])/g, "$1 $2").replace(/[_\-.]+/g, " ").trim().toLowerCase();
  return words.charAt(0).toUpperCase() + words.slice(1);
}

/** A tool's title: the maker's label, else its name in words. */
export function titleOf(tool: { name: string; _meta?: Record<string, unknown> }): string {
  const label = tool._meta?.[LABEL_META];
  return typeof label === "string" && label ? label.charAt(0).toUpperCase() + label.slice(1) : wordsOf(tool.name);
}

const NAMES = ["title", "name", "label", "words", "summary", "text"];
type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);

function scalar(value: unknown): string | null {
  if (typeof value === "boolean") return value ? "yes" : "no";
  if (typeof value === "string" || typeof value === "number") return String(value);
  if (value === null || value === undefined) return "";
  return null;
}

// One item of a list: a scalar as it is, an object by its name field, else by its first words.
function itemOf(item: unknown): string {
  const plain = scalar(item);
  if (plain !== null) return plain;
  if (isObj(item)) {
    const named = NAMES.map((key) => item[key]).find((v) => typeof v === "string" && v);
    if (typeof named === "string") return named;
    const first = Object.values(item).find((v) => typeof v === "string" && v);
    if (typeof first === "string") return first;
  }
  return JSON.stringify(item); // shortcut: deep shapes still read as JSON; a card of its own draws them better
}

/** An answer's data as rows a person reads: a value as words, a list as its items, an object as its fields. `outside_text` is
 * left out: it speaks to an AI that reads the answer. */
export function answerRows(data: readonly DataRow[]): Row[] {
  return data.filter(({ key }) => key !== "outside_text").map(({ key, value }) => {
    const label = wordsOf(key);
    const plain = scalar(value);
    if (plain !== null) return { label, text: plain };
    if (Array.isArray(value)) {
      if (value.length === 0) return { label, text: "none" };
      if (value.every((v) => scalar(v) !== null)) return { label, text: value.map((v) => scalar(v)).join(", ") };
      return { label, list: value.map(itemOf) };
    }
    return { label, list: Object.entries(value as Obj).map(([k, v]) => `${wordsOf(k)}: ${itemOf(v)}`) };
  });
}

/** The values a yes card asks about, each under its field's label; an empty value is left out. */
export function valueRows(fields: ReadonlyArray<{ name: string; label: string }>, values: Record<string, unknown>): Row[] {
  const rows: Row[] = [];
  for (const [name, value] of Object.entries(values)) {
    const text = scalar(value) ?? itemOf(value);
    if (text === "" || value === false) continue;
    const label = fields.find((field) => field.name === name)?.label;
    rows.push({ label: label ? label.charAt(0).toUpperCase() + label.slice(1) : wordsOf(name), text });
  }
  return rows;
}
