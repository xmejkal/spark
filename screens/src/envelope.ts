// What an envelope that did not run says, in the words Python wrote: every finding's sentence and its fix, in the
// envelope's own order (its `problems`, then its `unchecked`, as its keys come, each list in its order). Nothing ranks a
// problem over an unchecked: the App shows what the envelope holds. The App shows these when a call is an error, never a
// blank frame. Null when the envelope holds no finding.
type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);
const FINDING_KEYS = ["problems", "unchecked"];

// The `code` of the first finding that has one (a refusal's own word, `write_running`), or null.
export function findingCode(envelope: unknown): string | null {
  if (!isObj(envelope)) return null;
  for (const key of FINDING_KEYS) {
    const found = envelope[key];
    for (const item of Array.isArray(found) ? found : []) if (isObj(item) && typeof item.code === "string") return item.code;
  }
  return null;
}

// One finding as its lines: the sentence, and the fix when it has one that the sentence does not already end with (P1656, P1809). Null with no sentence.
export function findingLines(item: unknown): [string] | [string, string] | null {
  if (!isObj(item) || typeof item.sentence !== "string") return null;
  return typeof item.fix === "string" && item.fix.trim() && !item.sentence.toLowerCase().endsWith(": " + item.fix.toLowerCase()) ? [item.sentence, item.fix] : [item.sentence];
}

const stopped = (text: string): string => (/[.!?]$/.test(text) ? text : `${text}.`);

export function findingWords(envelope: unknown): string | null {
  if (!isObj(envelope)) return null;
  const lines: string[] = [];
  for (const key of Object.keys(envelope).filter((k) => FINDING_KEYS.includes(k))) {
    const found = envelope[key];
    if (!Array.isArray(found)) continue;
    for (const item of found) {
      const [sentence, fix] = findingLines(item) ?? [];
      if (sentence !== undefined) lines.push(fix === undefined ? sentence : `${stopped(sentence)} ${stopped(fix.charAt(0).toUpperCase() + fix.slice(1))}`); // two sentences (P1656), each with its stop (P1854)
    }
  }
  return lines.length === 0 ? null : lines.join("\n");
}
