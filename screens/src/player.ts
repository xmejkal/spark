// The walk through a scene's steps: pure functions, no DOM. The steps are the scene's, from step 1 (the board),
// never the SVG's data-step numbers.
import type { Scene } from "./scene";

// The numbers to show at step n: those <= n. Steps need not start at 1.
export function shown(numbers: number[], n: number): number[] {
  return numbers.filter((x) => x <= n);
}

const numbers = (scene: Scene): number[] => scene.steps.map((s) => s.number).sort((a, b) => a - b);

// The step a walk opens on: the scene's first, or null when it has none.
export function firstStep(scene: Scene): number | null {
  return numbers(scene)[0] ?? null;
}

// The step a walk ends on: the scene's last, or null when it has none.
export function lastStep(scene: Scene): number | null {
  return numbers(scene).at(-1) ?? null;
}

// The step d steps away from n, kept inside the scene's steps.
export function stepFrom(scene: Scene, n: number, d: number): number {
  const all = numbers(scene);
  const at = Math.max(0, all.indexOf(n));
  return all[Math.min(all.length - 1, Math.max(0, at + d))];
}

// The ids of the parts that step n shows (the scene's own `step` field of each part, not the SVG's data-step): each part whose step is <= n. A part with no step shows at no step.
export function partsAt(scene: Scene, n: number): string[] {
  return (scene.parts ?? []).filter((p) => p.step !== null && p.step <= n).map((p) => p.id);
}

// The steps of the joins that step n shows (the scene's own `step` field of each join).
export function joinsAt(scene: Scene, n: number): number[] {
  return shown((scene.joins ?? []).map((j) => j.step), n);
}

// Step n's words, as Python wrote them, or null when the scene has no step n.
export function wordsAt(scene: Scene, n: number): string | null {
  return scene.steps.find((s) => s.number === n)?.words ?? null;
}

// The step line above the words: "Step N of M".
export function stepLine(n: number, last: number): string {
  return `Step ${n} of ${last}`;
}
