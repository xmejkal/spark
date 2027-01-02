// The Mover of a breadboard (P1637): what a person grabs is a part by one of its pins, or a jumper by one of its ends, and a drop is the one hole
// that pin or end goes to. The grab points are the scene's own (a part's pins, a join's holes) placed by the hole snap; no geometry is made here.
// A jumper's end may be dropped on any hole: spark decides the row (a move out of it is refused), the scene lists the holes it may take (`allowed`), and the keyboard steps to the next hole within 45 degrees of the arrow.
// story: story-move-parts-on-the-board
import type { BoardMover } from "./board_drag";
import type { PlaceSnap, Pt } from "./drag";
import type { Pad } from "./faces";
import { type Scene } from "./scene";

export type Grab =
  | { kind: "pin"; part: string; pin: string; hole: string; words: string }
  | { kind: "end"; step: number; ends: string[]; hole: string; other: string; words: string; allowed: string[] };

export class BreadboardMover implements BoardMover<Grab> {
  private allGrabs: Grab[];

  constructor(scene: Scene, private snap: PlaceSnap) {
    const pins: Grab[] = (scene.parts ?? []).filter((p) => p.moves_with === undefined).flatMap((p) => // a part that only moves with another has no grab (P1646)
      p.pins.map((q): Grab => ({ kind: "pin", part: p.id, pin: q.pin, hole: q.hole, words: p.words ?? p.id })),
    );
    const ends: Grab[] = (scene.joins ?? []).flatMap((j) =>
      j.holes.length === 2
        ? j.holes.map((hole, i): Grab => ({ kind: "end", step: j.step, ends: j.ends, hole, other: j.holes[1 - i], words: j.ends.join(" to "), allowed: j.allowed_holes?.[i] ?? [] }))
        : [],
    );
    this.allGrabs = [...pins, ...ends];
  }

  // The grabs whose hole the snap knows, read each time: a breadboard's holes can arrive after the picture (P1708).
  private get grabs(): Grab[] {
    return this.allGrabs.filter((g) => this.snap.get(g.hole) !== null);
  }

  all(): Grab[] {
    return this.grabs;
  }

  // The part's first pin: the keyboard picks a part, and the part is moved by one pin.
  ofPart(id: string): Grab | null {
    return this.grabs.find((g) => g.kind === "pin" && g.part === id) ?? null;
  }

  // The grab point nearest to (x, y) within r: a pin before a jumper's end.
  grabAt(x: number, y: number, r: number): Grab | null {
    let found: Grab | null = null;
    let best = r;
    for (const g of this.grabs) {
      const [px, py] = this.at(g);
      const d = Math.hypot(px - x, py - y);
      if (d < best || (d === best && g.kind === "pin" && found?.kind === "end")) {
        best = d;
        found = g;
      }
    }
    return found;
  }

  private at = (g: Grab): Pt => (this.snap.get(g.hole) as Pad).at;

  key = (g: Grab): string => (g.kind === "pin" ? `${g.part} ${g.pin}` : `${g.step} ${g.hole}`);
  label = (g: Grab): string => g.words;
  // The rubber band runs from what stays: the part's pin hole, or the jumper's other end.
  anchors = (g: Grab): Pt[] => [g.kind === "pin" ? this.at(g) : (this.snap.get(g.other)?.at ?? this.at(g))];
  home = (g: Grab): Pt => this.at(g);
  halo = (g: Grab): Pt[] => [this.at(g), this.at(g)];
  own = (g: Grab): string[] => [g.hole];
  allowed = (g: Grab): string[] => (g.kind === "end" ? g.allowed : []); // a pin's legal holes come from its whole footprint: no lit holes for it yet
  start = (g: Grab): string => g.hole;
  values = (g: Grab, hole: string): Record<string, unknown> =>
    g.kind === "pin" ? { part: g.part, pin: g.pin, hole } : { join: g.ends, holes: [hole, g.other] };
  after = (): Pt[] | null => null;

  holding = (g: Grab, template: string, hole: string): string =>
    g.kind === "pin" ? template.replace("{part}", g.part).replace("{pin}", g.pin).replace("{hole}", hole) : template.replace("{hole}", hole);

  step(g: Grab, from: Pad, dx: number, dy: number, n: number): Pad {
    return this.snap.cone(from, dx, dy, n);
  }
}
