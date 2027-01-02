// What the History line needs (P1629 #2313), as pure functions: the history block of an answer, its words, why a button cannot run and the
// values of a press. The App writes no sentence: the words are Python's `last` and `redo_last`, and the reasons are the shell's `data-*`.
// story: story-move-parts-on-the-board
import type { History } from "./scene";

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);
const isStr = (v: unknown): v is string => typeof v === "string";

// The history block of any answer that carries one (show-layout's data is the scene, an edit's, undo's and redo's data hold it), or null.
export function historyOf(envelope: unknown): History | null {
  const data = isObj(envelope) && isObj(envelope.data) ? envelope.data : null;
  const h = data !== null && isObj(data.history) ? data.history : null;
  if (h === null) return null;
  const ok = (h.last === null || isStr(h.last)) && (h.redo_last === null || isStr(h.redo_last)) && Number.isInteger(h.undo) && Number.isInteger(h.redo);
  return ok ? (h as unknown as History) : null;
}

// The line's words: what an undo takes back and what a redo brings back, as Python wrote them; null when it has neither.
export function historyWords(history: History): string | null {
  const words = [history.last, history.redo_last].filter((w): w is string => w !== null);
  return words.length === 0 ? null : words.join(" · ");
}

export type Blocked = "none" | "proof" | "listing" | null; // why a button cannot run, as the key of the shell's data-*; null: it can

// A button runs only with an edit to step (`count`) and a fingerprint to guard the press (an answer over a finding carries none). A `listing`
// view (every hole) is no board that a press plans, so it has its own reason (P1621).
export function blocked(count: number, fingerprint: string | null, listing = false): Blocked {
  return count === 0 ? "none" : listing ? "listing" : fingerprint === null ? "proof" : null;
}

// The values of a press: the board's own project, surface and settings, and `seen` the fingerprint of the board on screen. Null with none of them.
export function stepValues(project: unknown, surface: string, settings: Record<string, unknown>, fingerprint: string | null): Obj | null {
  return typeof project === "string" && fingerprint !== null ? { project, surface, ...settings, seen: fingerprint } : null;
}
