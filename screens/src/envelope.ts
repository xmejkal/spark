// What an envelope that did not run says, in the words Python wrote: every finding's sentence and its fix, in the
// envelope's own order (its `problems`, then its `unchecked`, as its keys come, each list in its order). Nothing ranks a
// problem over an unchecked: the App shows what the envelope holds. The App shows these when a call is an error, never a
// blank frame. Null when the envelope holds no finding.
import { EDIT_OPS, SceneError } from "./scene";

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
  return typeof item.fix === "string" && !item.sentence.toLowerCase().endsWith(": " + item.fix.toLowerCase()) ? [item.sentence, item.fix] : [item.sentence];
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

// What Claude is told of a move that answered ok: edit-layout's `data.tell`, as Python wrote it. Null when there is none (a refused move's is null).
export function tellOf(envelope: unknown): string | null {
  const data = isObj(envelope) && isObj(envelope.data) ? envelope.data : null;
  return data !== null && typeof data.tell === "string" && data.tell !== "" ? data.tell : null;
}

// An edit-layout (or undo or redo) answer that is not ok: the place check refused the move. Its plan is the old one, so the App
// shows the finding's words and no picture. Any other answer is drawn as before.
export function isRefusedMove(envelope: unknown): boolean {
  return isObj(envelope) && EDIT_OPS.includes(envelope.op as string) && envelope.status !== "ok";
}

// A show-layout answer that says the scene the App holds is current (P1579): ok, and no scene in it. Python says so (`--seen`); the App
// compares nothing.
export function isCurrent(envelope: unknown): boolean {
  return isObj(envelope) && envelope.op === "show-layout" && envelope.status === "ok" && envelope.data === null;
}

// The marks of a move on the finished board (P1504): edit-layout's `data.preview`, as Python wrote it. A box is [x, y, w, h] and a way a
// list of [x, y], in the picture's units; `ghost` is the part's own group from the picture before the edit; a tag is Python's word.
export type Box = [number, number, number, number];
export type Way = [number, number][];
export interface PartMark {
  id: string;
  tag: string;
  tag_at?: [number, number]; // where Python puts the tag (the start of its baseline), clear of the parts, the ways and the other tags (P1591)
  tag_extent?: [number, number]; // the size of the tag's words: Python's, the viewer pads it into the pill
  turned: boolean;
  before_box: Box | null;
  after_box: Box | null;
  arrow?: [[number, number], [number, number]] | null; // from the old holes box's centre to the new one's, null under 8 units (P1697): Python's, the App only draws it
  ghost: string | null;
  rank?: number; // the change list's (P1705), all Python's: 1 the edit's own, 2 a rider, 3 rewired or re-routed, 4 moved to fit, 5 not drawn
  subject?: string; // the change list's label: a part's id or a join's ends
  words?: string; // what changed, holes before and after
  because?: string | null; // why a change that follows another moves
}
export interface JoinMark {
  step: number;
  tag: string;
  tag_at?: [number, number];
  tag_extent?: [number, number];
  kind?: string; // the join's own kind as the scene gives it (a jumper, a bridge, a bare-wire): a trail is drawn as a trail (P1642)
  color?: string | null; // the hex of the wire in the picture (P1697): Python's, so the App reads none back from the picture
  moved?: [boolean, boolean]; // whether the first and the last end of the new way moved: the App rings a moved end and compares no point
  way_before: Way | null;
  way_after: Way | null;
  rank?: number;
  subject?: string;
  words?: string;
  because?: string | null;
  parts?: string[]; // the part ids at its two ends
}
// One group of the change list (P1705): Python's words ("Moved 1") and its members in order, each a part by id or a join by step.
export interface ChangeGroup {
  words: string;
  members: ({ part: string } | { step: number })[];
}
export interface Preview {
  words: string;
  written: boolean; // the move is kept (a write), not only shown (a dry run)
  pitch?: number; // the surface's own gap between two holes, in the picture's units: the width of a trail's mark is a share of it
  tag_size?: number; // the font size of every tag, in the picture's units: Python's, written once; a preview written before it has none (the App then uses its default)
  parts: PartMark[];
  joins: JoinMark[];
  groups?: ChangeGroup[]; // the change list, in Python's order; an older preview has none
}

const isNum = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const isStr = (v: unknown): v is string => typeof v === "string";
const okBox = (v: unknown): boolean => v === null || (Array.isArray(v) && v.length === 4 && v.every(isNum));
const okWay = (v: unknown): boolean => v === null || (Array.isArray(v) && v.every((p) => Array.isArray(p) && p.length === 2 && p.every(isNum)));
const okAt = (v: unknown): boolean => v === undefined || (Array.isArray(v) && v.length === 2 && v.every(isNum));
const okPair = (v: unknown): boolean => Array.isArray(v) && v.length === 2 && v.every(isNum);
const okArrow = (v: unknown): boolean => v === undefined || v === null || (Array.isArray(v) && v.length === 2 && v.every(okPair));
const okRank = (v: unknown): boolean => v === undefined || (Number.isInteger(v) && (v as number) >= 1 && (v as number) <= 5);
const okWhy = (v: unknown): boolean => v === undefined || v === null || isStr(v);
const okListed = (v: Obj): boolean => okRank(v.rank) && (v.subject === undefined || isStr(v.subject)) && (v.words === undefined || isStr(v.words)) && okWhy(v.because);
const okPartMark = (v: unknown): boolean =>
  isObj(v) && okListed(v) && okArrow(v.arrow) && isStr(v.id) && isStr(v.tag) && okAt(v.tag_at) && okAt(v.tag_extent) && typeof v.turned === "boolean" && okBox(v.before_box) && okBox(v.after_box) && (v.ghost === null || isStr(v.ghost));
const okJoinMark = (v: unknown): boolean => isObj(v) && okListed(v) &&
  (v.parts === undefined || (Array.isArray(v.parts) && v.parts.every(isStr))) && Number.isInteger(v.step) && isStr(v.tag) && okAt(v.tag_at) && okAt(v.tag_extent) && (v.kind === undefined || isStr(v.kind)) && (v.color === undefined || v.color === null || isStr(v.color)) &&
  (v.moved === undefined || (Array.isArray(v.moved) && v.moved.length === 2 && v.moved.every((m) => typeof m === "boolean"))) && okWay(v.way_before) && okWay(v.way_after);

// A group's members each name a part or a join the preview holds, so the list can trust them.
const okGroups = (v: unknown, parts: PartMark[], joins: JoinMark[]): boolean =>
  v === undefined || (Array.isArray(v) && v.every((g) => isObj(g) && isStr(g.words) && Array.isArray(g.members) &&
    g.members.every((m) => isObj(m) && (isStr(m.part) ? parts.some((p) => p.id === m.part) : joins.some((j) => j.step === m.step)))));

// The preview of an edit-layout answer, or null when it has none (a show-layout answer, a refused move, a run with no picture). A preview
// that does not fit is a SceneError, never guessed.
export function previewOf(answer: unknown): Preview | null {
  if (!isObj(answer) || !EDIT_OPS.includes(answer.op as string) || !isObj(answer.data)) return null;
  const found = answer.data.preview;
  if (found === null || found === undefined) return null;
  if (!isObj(found) || !isStr(found.words)) throw new SceneError("The preview's words are not text.");
  if (typeof found.written !== "boolean") throw new SceneError("The preview does not say whether the move is kept.");
  if (found.pitch !== undefined && !(isNum(found.pitch) && found.pitch > 0)) throw new SceneError("The preview's pitch is not a number above 0.");
  if (found.tag_size !== undefined && !(isNum(found.tag_size) && found.tag_size > 0)) throw new SceneError("The preview's tag size is not a number above 0.");
  if (!Array.isArray(found.parts) || !found.parts.every(okPartMark)) throw new SceneError("The preview's parts do not fit.");
  if (!Array.isArray(found.joins) || !found.joins.every(okJoinMark)) throw new SceneError("The preview's joins do not fit.");
  if (!okGroups(found.groups, found.parts as PartMark[], found.joins as JoinMark[])) throw new SceneError("The preview's change list does not fit.");
  return found as unknown as Preview;
}
