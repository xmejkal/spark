// What a screen shows of any answer (P1688), with no DOM: the envelope's status, its findings in Python's words (`findingWords`),
// its `data` by its own keys (each with its raw `value`, so a shaped screen reads the structure), and each `next` step. A step whose
// `op` the server lists and that needs no person's own act (`needs_person`, `needs_yes`) is a button that opens that tool's screen;
// any other is its `why` and the line the server sends to paste (`renderers.copy_line`'s, or null where there is none). The mask's
// project placeholder is shown as the project's own name.
import { findingWords } from "./envelope";

// The mask's word for the project folder: `PROJECT_PLACEHOLDER` of scripts/spark/core/privacy.py, which a test keeps in step.
export const PROJECT_PLACEHOLDER = "<project>";

export interface StepView {
  op: string;
  why: string;
  line: string | null;
  button: boolean;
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
  data: DataRow[];
  steps: StepView[];
}

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);

export function viewOf(envelope: unknown, listed: readonly string[], project: string | null = null): EnvelopeView {
  const named = (text: string): string => (project === null ? text : text.split(PROJECT_PLACEHOLDER).join(project));
  const e = isObj(envelope) ? envelope : {};
  const data = isObj(e.data)
    ? Object.entries(e.data).map(([key, value]) => ({ key, value, text: named(typeof value === "string" ? value : JSON.stringify(value, null, 2)) }))
    : [];
  const steps = (Array.isArray(e.next) ? e.next : []).filter(isObj).map((step) => {
    const op = typeof step.op === "string" ? step.op : "";
    const byPerson = step.needs_person === true || step.needs_yes === true;
    return { op, why: typeof step.why === "string" ? step.why : op, line: typeof step.line === "string" ? step.line : null, button: listed.includes(op) && !byPerson };
  });
  const findings = findingWords(e);
  return { op: typeof e.op === "string" ? e.op : "", status: typeof e.status === "string" ? e.status : "", findings: findings === null ? null : named(findings), data, steps };
}
