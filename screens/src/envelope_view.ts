// What a screen shows of any answer (P1688), with no DOM: the envelope's status, its findings in Python's words (`findingWords`),
// its `data` by its own keys (each with its raw `value`, so a shaped screen reads the structure), and each `next` step. A step whose
// `op` the server lists and that the server marks `pressable` (P1738: it decides, and the page computes nothing) is a button that opens that
// tool's screen, with the step's `values`; any other is its `why` and the line the server sends to paste (`renderers.copy_line`'s, or null where there is none). The mask's
// project placeholder is shown as the project's own name.
import { findingWords } from "./envelope";

// The mask's word for the project folder: `PROJECT_PLACEHOLDER` of scripts/spark/core/privacy.py, which a test keeps in step.
export const PROJECT_PLACEHOLDER = "<project>";

export interface StepView {
  op: string;
  why: string;
  label: string; // the button's words: the server's short `label` (P1733), else the step's `why`
  line: string | null;
  button: boolean;
  values: Record<string, unknown>; // what the server parsed of the step's argv for its tool's listed arguments (P1738): the screen opens with them
  effects: string[]; // the core's effect words of the step (`deletes` for the erase), which a view warns by
  tap?: boolean; // one press may run it (a glance's button)
}
export interface DataRow {
  key: string;
  text: string;
  value: unknown;
}
export interface EnvelopeView {
  op: string;
  status: string;
  findings: string | null;
  notes: string[]; // each `subject: sentence`, or the sentence alone (P1689)
  truncated: { shown: number; total: number } | null; // the page of a paged answer; null when it is whole (P1689)
  data: DataRow[];
  steps: StepView[];
  runs?: Obj; // which code of the app made this answer (platform_base/status.py, `AtFoot`), for the foot of the screen
  language?: Obj; // the language of its words, those that the app has, and whether the same call can run again (server/calls.py)
  refused?: readonly string[] | null; // P1696, P1809: Python's two lines (the sentence and the fix) of a Keep refused as changed since the preview; this view is the new preview, and the page draws them as a red strip above it
}

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);

/** One step of an answer as the screens draw it (the home's stations hold steps of the same shape, P1770). */
export function stepOf(step: Obj, listed: readonly string[]): StepView {
  const op = typeof step.op === "string" ? step.op : "";
  const why = typeof step.why === "string" ? step.why : op;
  return { op, why, label: typeof step.label === "string" ? step.label : why, line: typeof step.line === "string" ? step.line : null,
    effects: Array.isArray(step.effects) ? step.effects.map(String) : [], values: isObj(step.values) ? step.values : {},
    button: step.pressable === true && listed.includes(op), ...(step.tap === true ? { tap: true } : {}) };
}

export function viewOf(envelope: unknown, listed: readonly string[], project: string | null = null): EnvelopeView {
  const named = (text: string): string => (project === null ? text : text.split(PROJECT_PLACEHOLDER).join(project));
  const e = isObj(envelope) ? envelope : {};
  const data = isObj(e.data)
    ? Object.entries(e.data).map(([key, value]) => ({ key, value, text: named(typeof value === "string" ? value : JSON.stringify(value, null, 2)) }))
    : [];
  const steps = (Array.isArray(e.next) ? e.next : []).filter(isObj).map((step) => stepOf(step, listed));
  const findings = findingWords(e);
  // a note is `{subject, sentence}`, or a plain sentence as the look's "kept: ..." is (P1727)
  const notes = (Array.isArray(e.notes) ? e.notes : []).filter((note) => typeof note === "string" || (isObj(note) && typeof note.sentence === "string"))
    .map((note) => (typeof note === "string" ? named(note) : named(typeof note.subject === "string" && note.subject ? `${note.subject}: ${note.sentence}` : (note.sentence as string))));
  const t = isObj(e.truncated) ? e.truncated : {};
  const truncated = typeof t.shown === "number" && typeof t.total === "number" ? { shown: t.shown, total: t.total } : null;
  return { op: typeof e.op === "string" ? e.op : "", status: typeof e.status === "string" ? e.status : "", findings: findings === null ? null : named(findings), notes, truncated, data, steps, ...(isObj(e.runs) && { runs: e.runs }), ...(isObj(e.language) && { language: e.language }) };
}
