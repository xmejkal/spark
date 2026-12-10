// What the Keep button of a shown preview needs, as pure functions (P1577 #2240): the values of the write and how its answer is read. The App
// writes no sentence: a words string is a finding of Python's, and null says there is none.
import { findingLines, findingWords } from "./envelope";
import type { EnvelopeView } from "./envelope_view";
import type { RunResult } from "./operation_runner";

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);

// The fingerprint of the inputs the preview was planned on (edit-layout's `data.fingerprint`, P1579's), or null when the answer carries none.
export function fingerprintOf(envelope: unknown): string | null {
  const data = isObj(envelope) && isObj(envelope.data) ? envelope.data : null;
  return data !== null && typeof data.fingerprint === "string" && data.fingerprint !== "" ? data.fingerprint : null;
}

// The write's values: the preview call's own, with no dry run, and `seen` the preview's fingerprint, so Python keeps nothing when the layout
// changed since. Null with no fingerprint: nothing proves the preview is the layout's.
export function keepValues(values: Obj, fingerprint: string | null): Obj | null {
  if (fingerprint === null) return null;
  const { dry_run: _dry, ...rest } = values;
  return { ...rest, seen: fingerprint };
}

// The refusal of a write whose preview changed (P1696): `changed_since_preview` of records_codes.py, which a test keeps in step. edit-layout's `scene_changed` is not here:
// its Keep goes through app_draw.ts and stays as it is.
export const STALE_CODES: readonly string[] = ["changed_since_preview"];

// The new preview with the refusal's lines beside its own findings: Python wrote both, and the page draws the refusal as a red strip above the preview.
export function withRefusal(preview: EnvelopeView, refusal: readonly string[] | null): EnvelopeView {
  // the fix line says "Press Keep": a preview that has problems draws no Keep, so it keeps the sentence only
  return refusal === null ? preview : { ...preview, refused: preview.status === "ok" ? refusal : refusal.slice(0, 1) };
}

// A refused write's words as two lines, Python's own (P1809): the first problem's sentence and, under it, its fix. Null when no problem holds a sentence.
export function refusalLines(envelope: unknown): string[] | null {
  const found = isObj(envelope) && Array.isArray(envelope.problems) ? envelope.problems.map(findingLines).find((lines) => lines !== null) : null;
  return found ? found.filter((line) => line !== "") : null; // an empty fix is no line
}

export type WriteOutcome =
  | { kind: "written"; envelope: Obj } // the edit is written: its envelope is drawn as a kept move
  | { kind: "refused"; words: string | null; code: string | null } // Python ran and refused (scene_changed, or the place check): nothing was written
  | { kind: "failed"; words: string | null }; // the run did not happen or could not run: words only when Python gave a finding

export function writeOutcome(ran: RunResult): WriteOutcome {
  if (!ran.ok) return { kind: "failed", words: ran.finding };
  const written = isObj(ran.structured.data) && ran.structured.data.written === true;
  if (ran.structured.status === "ok") return written ? { kind: "written", envelope: ran.structured } : { kind: "failed", words: null };
  const found = Array.isArray(ran.structured.problems) ? ran.structured.problems[0] : null;
  return { kind: "refused", words: findingWords(ran.structured), code: isObj(found) && typeof found.code === "string" ? found.code : null };
}
