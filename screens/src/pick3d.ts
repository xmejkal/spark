// What a pointer over a 3D drawing means, with no DOM and no three.js: a tap or a click picks the part under it, a drag that turns the thing and a
// pinch pick nothing, and a mouse or a pen that rests over a part hovers it, for an app that asks. First built for Spark's boards, and moved here from it.
export const TAP_PX = 5; // how far a press may move and still be a tap

export interface Press {
  clientX: number;
  clientY: number;
  pointerId: number;
  pointerType: string;
  buttons: number;
  isPrimary?: boolean;
  shiftKey?: boolean;
  metaKey?: boolean;
  ctrlKey?: boolean;
}
export type Target3d = Pick<HTMLElement, "onpointerdown" | "onpointerup" | "onpointercancel" | "onpointermove" | "onpointerleave" | "onclick">;

// It sets the target's own handlers, so a next wiring replaces the last. `hover` hears each part once, and null when the pointer left it; without it the
// target's move and leave stay the caller's.
export function wirePick3d(target: Target3d, partAt: (x: number, y: number) => string | null, choose: (id: string | null, e: Press) => void, hover?: (id: string | null, pointerType: string) => void): void {
  const down = new Set<number>();
  let pinch = false, start: [number, number] = [0, 0], over: string | null = null;
  target.onpointerdown = (e: Press) => {
    if (e.isPrimary) down.clear(); // a lost pointerup must not block the later taps
    if (down.size === 0) [pinch, start] = [false, [e.clientX, e.clientY]];
    down.add(e.pointerId);
    pinch ||= down.size > 1;
  };
  target.onpointerup = target.onpointercancel = (e: Press) => void down.delete(e.pointerId);
  target.onclick = (e: Press) => {
    if (!pinch && Math.hypot(e.clientX - start[0], e.clientY - start[1]) < TAP_PX) choose(partAt(e.clientX, e.clientY), e);
  };
  if (!hover) return;
  target.onpointermove = (e: Press) => {
    if (e.buttons !== 0) return; // a turn is on
    const id = partAt(e.clientX, e.clientY);
    if (id === over) return;
    over = id;
    hover(id, e.pointerType);
  };
  target.onpointerleave = (e: Press) => {
    over = null;
    hover(null, e.pointerType);
  };
}
