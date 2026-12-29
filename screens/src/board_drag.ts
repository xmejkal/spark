// What a board adds to the platform's drag (drag.ts, a copy): the lines a held thing is drawn with, the Operation that a dry run calls, and how
// its answer is read. Spark's movers (trail_mover.ts, breadboard_mover.ts) are `BoardMover`s.
import { type Answer, type Mover, type Pt, readAnswer } from "./drag";
import { previewOf, tellOf } from "./move_envelope";
import type { RunResult } from "./operation_runner";

export const OPERATION = "edit-layout-preview";

export interface BoardMover<G> extends Mover<G> {
  anchors(g: G): Pt[]; // the points the rubber band runs from
  halo(g: G): Pt[]; // the line the halo runs along
  home(g: G): Pt; // where a refused drop springs back to
  allowed?(g: G): string[]; // the holes it may be dropped on: Python's list (a scene fact), never computed here (P1746)
}

// An allowed move's words are in its preview, which the view also draws while the pointer rests (P1706); a refusal is read as any other.
export function boardAnswer(r: RunResult): Answer {
  if (!r.ok || r.structured.status !== "ok") return readAnswer(r);
  try {
    const preview = previewOf(r.structured);
    return { ok: true, words: preview?.words ?? "", rest: preview, tell: tellOf(r.structured) };
  } catch {
    return { ok: true, words: "", tell: tellOf(r.structured) }; // a preview that does not fit has no words here: the drop draws or refuses it
  }
}
