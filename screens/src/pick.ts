// The pick of a part, with no DOM (P1483): which parts can be picked at a step, which one is picked, and the words that go
// with it. The words are Python's (`parts[].words`); nothing here writes a sentence.
import { isShown } from "./player";
import type { Scene } from "./scene";

export class Pick {
  picked: string | null = null;

  // `usable` is the caller's own test of a part (the DOM refuses a part in a face that is hidden from a screen reader).
  constructor(
    private scene: Scene,
    private usable: (id: string) => boolean = () => true,
  ) {}

  // The ids that step n lets a person pick: the scene's order, each part with words that the step shows.
  order(n: number): string[] {
    return (this.scene.parts ?? [])
      .filter((p) => p.words !== undefined && isShown(this.scene, n, p.id) && this.usable(p.id))
      .map((p) => p.id);
  }

  words(): string | null {
    return (this.scene.parts ?? []).find((p) => p.id === this.picked)?.words ?? null;
  }

  // Pick `id` when step n lets it; true when the pick changed. Picking the picked part again changes nothing.
  choose(id: string, n: number): boolean {
    if (!this.order(n).includes(id) || id === this.picked) return false;
    this.picked = id;
    return true;
  }

  // The arrows: pick the part d away in the order, round the ends. From no pick, +1 is the first part and -1 the last.
  move(d: number, n: number): string | null {
    const order = this.order(n);
    if (order.length === 0) return null;
    const at = this.picked === null ? -1 : order.indexOf(this.picked);
    const to = at === -1 ? (d > 0 ? 0 : order.length - 1) : (((at + d) % order.length) + order.length) % order.length;
    this.picked = order[to];
    return this.picked;
  }

  // After a step change: a pick the step no longer shows is cleared, so nobody is told of a part the person cannot see.
  // True when it was cleared.
  reconcile(n: number): boolean {
    if (this.picked === null || this.order(n).includes(this.picked)) return false;
    this.picked = null;
    return true;
  }
}
