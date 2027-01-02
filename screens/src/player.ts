// The walk through a scene's steps: pure functions, no DOM. The steps are the scene's, from step 1 (the board),
// never the SVG's data-step numbers.
// story: story-wire-from-the-sheet
import type { Scene, Spotlight } from "./scene";

// The numbers to show at step n: those <= n. Steps need not start at 1.
export function shown(numbers: number[], n: number): number[] {
  return numbers.filter((x) => x <= n);
}

const numbers = (scene: Scene): number[] => scene.steps.map((s) => s.number).sort((a, b) => a - b);

// The walk's first step: the scene's first, or null when it has none.
export function firstStep(scene: Scene): number | null {
  return numbers(scene)[0] ?? null;
}

// The step a walk ends on: the scene's last, or null when it has none.
export function lastStep(scene: Scene): number | null {
  return numbers(scene).at(-1) ?? null;
}

// The step a walk opens on (P1504, P1768): a move's preview opens on the last, the finished board; any other scene on the step
// `stay` that the person was at when it is a redraw (P1579) and the scene still holds it, else on the last too (a plain show-layout
// opens finished; the "Wire it step by step" button walks from the first).
// `keep` (P1592's press back) lets a move open on the step the person was on, not its last.
export function openingStep(scene: Scene, preview: boolean, stay: number | null = null, keep = false): number | null {
  if (preview && !keep) return lastStep(scene);
  return stay !== null && numbers(scene).includes(stay) ? stay : lastStep(scene);
}

// The walk's buttons at step n of first..last (P1768): Back and Next end the walk at its ends; "Wire it step by step" shows past
// step 1. None stays disabled from a refusal, because every draw answers all three again.
export function navAt(n: number, first: number, last: number): { back: { disabled: boolean }; next: { disabled: boolean }; steps: { hidden: boolean; disabled: boolean } } {
  return { back: { disabled: n === first }, next: { disabled: n === last }, steps: { hidden: n === first, disabled: false } };
}

// Whether a preview's marks show at step n of a walk that ends on `last`: on the last step only, never on the steps that Back walks to.
export function marksShown(n: number, last: number): boolean {
  return n === last;
}

// The step d steps away from n, kept inside the scene's steps.
export function stepFrom(scene: Scene, n: number, d: number): number {
  const all = numbers(scene);
  const at = Math.max(0, all.indexOf(n));
  return all[Math.min(all.length - 1, Math.max(0, at + d))];
}

// The ids of the parts that step n shows (the scene's own `step` fields, not the SVG's data-step): each part whose step is <= n and whose pins are every one in by n. A pin with no step is not in, so it keeps its part out. A part with no step shows at no step; a part with no pins shows by its own step.
export function partsAt(scene: Scene, n: number): string[] {
  // the pin test alone would show a part with no pins and no step (`every([])` is true), so the part's own step stays
  return (scene.parts ?? [])
    .filter((p) => p.step !== null && p.step <= n && p.pins.every((pin) => pin.step !== null && pin.step <= n))
    .map((p) => p.id);
}

// Whether one element of a part shows at step n (P1464): a pin dot (`pin` given) from its own pin's step, every other element (body, caption, pad labels) once the whole part shows. `parts` is partsAt(scene, n) when the caller has it already.
export function isShown(scene: Scene, n: number, partId: string, pin?: string, parts?: ReadonlySet<string>): boolean {
  if (pin === undefined) return (parts ?? new Set(partsAt(scene, n))).has(partId);
  const step = (scene.parts ?? []).find((p) => p.id === partId)?.pins.find((q) => q.pin === pin)?.step;
  return step !== undefined && step !== null && step <= n;
}

// The steps of the joins that step n shows (the scene's own `step` field of each join).
export function joinsAt(scene: Scene, n: number): number[] {
  return shown((scene.joins ?? []).map((j) => j.step), n);
}

// Step n's words, as Python wrote them, or null when the scene has no step n.
export function wordsAt(scene: Scene, n: number): string | null {
  return scene.steps.find((s) => s.number === n)?.words ?? null;
}

// The words under the picture at step n (P1854): on the last step of a board that was opened and not walked, Python's
// sentence that the board is complete, else the step's own.
export function walkWords(scene: Scene, n: number, opened: boolean): string | null {
  return (opened && n === lastStep(scene) && scene.finished_words) || wordsAt(scene, n);
}

// The step line above the words: "Step N of M".
// Only an unkept move (one not kept yet, a preview that is not written) says so, on every step: "Preview · step 9 of 9" (P1504, P1594). A kept move's line is plain.
export function stepLine(n: number, last: number, preview = false): string {
  return preview ? `${UNKEPT_LABEL} step ${n} of ${last}` : `Step ${n} of ${last}`;
}
export const UNKEPT_LABEL = "Preview ·";

// What step n's veil leaves open (P1549), or null when the step draws none: the first step (nothing is placed before it), a step that opens
// nothing (Python wrote no spotlight), and a preview's last step, where the marks of the move show alone.
export function veilAt(scene: Scene, n: number, preview: boolean, last: number): Spotlight | null {
  if (n === firstStep(scene) || (preview && marksShown(n, last))) return null;
  return scene.steps.find((s) => s.number === n)?.spotlight ?? null;
}
