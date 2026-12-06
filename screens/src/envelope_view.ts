// What a screen shows of any answer (P1688), with no DOM: the envelope's status, its findings in Python's words (`findingWords`),
// its `data` by its own keys, and each `next` step. A step whose `op` the server lists is a button that opens that tool's screen; any
// other is its `why` with its line to copy (a paid run, a deploy: the person runs those in their own terminal).
import { findingWords } from "./envelope";

export interface StepView {
  op: string;
  why: string;
  line: string;
  button: boolean;
}
export interface EnvelopeView {
  op: string;
  status: string;
  findings: string | null;
  data: Array<{ key: string; text: string }>;
  steps: StepView[];
}

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);
const textOf = (value: unknown): string => (typeof value === "string" ? value : JSON.stringify(value, null, 2));

export function viewOf(envelope: unknown, listed: readonly string[]): EnvelopeView {
  const e = isObj(envelope) ? envelope : {};
  const data = isObj(e.data) ? Object.entries(e.data).map(([key, value]) => ({ key, text: textOf(value) })) : [];
  const steps = (Array.isArray(e.next) ? e.next : []).filter(isObj).map((step) => {
    const op = typeof step.op === "string" ? step.op : "";
    const argv = Array.isArray(step.argv) ? step.argv.map(String) : [];
    return { op, why: typeof step.why === "string" ? step.why : op, line: [op, ...argv].join(" "), button: listed.includes(op) };
  });
  return { op: typeof e.op === "string" ? e.op : "", status: typeof e.status === "string" ? e.status : "", findings: findingWords(e), data, steps };
}
