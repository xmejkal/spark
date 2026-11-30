// What an envelope that did not run says, in the words Python wrote: the first finding's sentence and its fix. The App
// shows these when a call is an error, never a blank frame. Null when the envelope holds no finding.
type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);

export function findingWords(envelope: unknown): string | null {
  if (!isObj(envelope)) return null;
  for (const key of ["problems", "unchecked"]) {
    const found = envelope[key];
    const first = Array.isArray(found) ? found.find(isObj) : undefined;
    if (first !== undefined && typeof first.sentence === "string") {
      return typeof first.fix === "string" ? `${first.sentence} ${first.fix}` : first.sentence;
    }
  }
  return null;
}
