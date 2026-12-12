// The pick in the 3D view (P1953), with no DOM: a mouse or a pen over the canvas hovers the part under it, and a tap or a click on a part picks it, through
// the picker that 2D uses (picker.ts), so the words, the pick bar and Claude's context are 2D's. A drag or a pinch that turns the board picks nothing.
// onclick and the like, not addEventListener, so the next wiring replaces the handlers of the last scene (as switch_3d.ts does).
import type { Picker } from "./picker";

// How far a press may move and still be a tap: a look, not a size.
export const TAP_PX = 5;

interface PointerLike {
  pointerId: number;
  pointerType: string;
  isPrimary?: boolean;
  buttons: number;
  clientX: number;
  clientY: number;
}
export interface Target3d {
  onpointerdown: ((e: PointerLike) => void) | null;
  onpointerup: ((e: PointerLike) => void) | null;
  onpointercancel: ((e: PointerLike) => void) | null;
  onpointermove: ((e: PointerLike) => void) | null;
  onpointerleave: ((e: PointerLike) => void) | null;
  onclick: ((e: PointerLike) => void) | null;
}

export function wirePick3d(target: Target3d, partAt: (x: number, y: number) => string | null, picker: { choose: Picker["choose"]; hover: Picker["hover"] }): void {
  const down = new Set<number>();
  let pinch = false; // a second pointer came while the gesture lasted: a pinch, no tap
  let start: [number, number] = [0, 0];
  let over: string | null = null;
  target.onpointerdown = (e) => {
    if (e.isPrimary) down.clear(); // a lost pointerup must not block the later taps
    if (down.size === 0) [pinch, start] = [false, [e.clientX, e.clientY]];
    down.add(e.pointerId);
    if (down.size > 1) pinch = true;
  };
  target.onpointerup = target.onpointercancel = (e) => void down.delete(e.pointerId);
  target.onclick = (e) => {
    if (!pinch && Math.hypot(e.clientX - start[0], e.clientY - start[1]) < TAP_PX) picker.choose(partAt(e.clientX, e.clientY));
  };
  target.onpointermove = (e) => {
    if (e.buttons !== 0) return; // a turn is on
    const id = partAt(e.clientX, e.clientY);
    if (id === over) return;
    over = id;
    picker.hover(id, e.pointerType);
  };
  target.onpointerleave = (e) => {
    over = null;
    picker.hover(null, e.pointerType);
  };
}
