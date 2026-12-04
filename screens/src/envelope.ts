// What an envelope that did not run says, in the words Python wrote: every finding's sentence and its fix, in the
// envelope's own order (its `problems`, then its `unchecked`, as its keys come, each list in its order). Nothing ranks a
// problem over an unchecked: the App shows what the envelope holds. The App shows these when a call is an error, never a
// blank frame. Null when the envelope holds no finding.
type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);
const FINDING_KEYS = ["problems", "unchecked"];

export function findingWords(envelope: unknown): string | null {
  if (!isObj(envelope)) return null;
  const lines: string[] = [];
  for (const key of Object.keys(envelope).filter((k) => FINDING_KEYS.includes(k))) {
    const found = envelope[key];
    if (!Array.isArray(found)) continue;
    for (const item of found) {
      if (isObj(item) && typeof item.sentence === "string") {
        lines.push(typeof item.fix === "string" ? `${item.sentence} ${item.fix}` : item.sentence);
      }
    }
  }
  return lines.length === 0 ? null : lines.join("\n");
}

// An edit-layout answer (the move preview) that is not ok: the place check refused the move. Its plan is the old one, so the App
// shows the finding's words and no picture. Any other answer is drawn as before.
export function isRefusedMove(envelope: unknown): boolean {
  return isObj(envelope) && envelope.op === "edit-layout" && envelope.status !== "ok";
}
