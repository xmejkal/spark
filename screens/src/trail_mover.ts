// The Mover of a perfboard trail (P1636): what a person grabs on the back face is a trail, and a drop is its one through-pad. The trails are the
// picture's own `g.trail[data-ends]` (a jumper is a `g.jumper` and never grabbed), each matched by its step to the scene's join, whose holes
// are placed by the back face's pads. The words of a trail are its `data-ends`, as Python wrote them.
// story: story-solder-on-a-perfboard
import type { BoardMover } from "./board_drag";
import type { Place, PlaceSnap, Pt } from "./drag";
import { type Join } from "./scene";

export interface Trail {
  step: number;
  ends: string[];
  holes: string[];
  points: Pt[];
  subject: string; // the picture's data-ends
}

const segment = (p: Pt, a: Pt, b: Pt): number => {
  const [dx, dy] = [b[0] - a[0], b[1] - a[1]];
  const len = dx * dx + dy * dy;
  const t = len === 0 ? 0 : Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / len));
  return Math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy));
};

export class TrailMover implements BoardMover<Trail> {
  readonly trails: Trail[];

  // `subjects` maps a step to the data-ends of the picture's `g.trail` of that step: a join with no entry is no trail. `shown` says whether a
  // trail's step is on screen now: a trail the step has not drawn yet is not there to grab.
  constructor(joins: Join[], private snap: PlaceSnap, subjects: Map<number, string>, private shown: (step: number) => boolean = () => true) {
    this.trails = joins.flatMap((j) => {
      const subject = subjects.get(j.step);
      const points = j.holes.map((h) => snap.get(h)?.at).filter((p): p is Pt => p !== undefined);
      return subject === undefined || points.length === 0 ? [] : [{ step: j.step, ends: j.ends, holes: j.holes, points, subject }];
    });
  }

  all(): Trail[] {
    return this.trails.filter((t) => this.shown(t.step));
  }

  // The trail with the nearest segment, within r of (x, y).
  grabAt(x: number, y: number, r: number): Trail | null {
    let found: Trail | null = null;
    let best = r;
    for (const t of this.all()) {
      for (let i = 0; i < Math.max(1, t.points.length - 1); i++) {
        const d = segment([x, y], t.points[i], t.points[i + 1] ?? t.points[i]);
        if (d <= best) {
          best = d;
          found = t;
        }
      }
    }
    return found;
  }

  key = (t: Trail): string => String(t.step);
  label = (t: Trail): string => t.subject;
  anchors = (t: Trail): Pt[] => [t.points[0], t.points[t.points.length - 1]];
  halo = (t: Trail): Pt[] => t.points;
  home = (t: Trail): Pt => t.points[0];
  own = (t: Trail): string[] => t.holes;
  start = (t: Trail): string => t.holes[Math.floor(t.holes.length / 2)];
  values = (t: Trail, hole: string): Record<string, unknown> => ({ join: t.ends, through: hole });

  // The back face is one even grid, so a key goes a pitch and not to the nearest pad that way.
  step = (_t: Trail, from: Place, dx: number, dy: number, n: number): Place => this.snap.step(from, dx, dy, n);

  // The faint path: the answer's scene holds the same trail (the same ends) with its holes after the move.
  after(t: Trail, envelope: Record<string, unknown>): Pt[] | null {
    const data = envelope.data as { scene?: { joins?: Join[] | null } } | null | undefined;
    const joined = data?.scene?.joins?.find((j) => j.ends.length === t.ends.length && j.ends.every((e, i) => e === t.ends[i]));
    const points = joined?.holes.map((h) => this.snap.get(h)?.at).filter((p): p is Pt => p !== undefined) ?? [];
    return points.length > 1 ? points : null;
  }
}
