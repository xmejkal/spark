// The 2D / 3D switch over the board (P1889): which drawing of the one scene the page shows. The 3D view draws a breadboard with a kept layout
// (a written preview's marks stay in the plate, as 2D shows them); for an unkept move and elsewhere the switch stays in sight with 3D greyed out and the shell's reason. No DOM is needed:
// each part is anything with the few fields used here, and the renderer is a dependency (viewer_3d.ts's Renderer3d).
// story: story-turn-the-board-in-3d
import { type Board3d, board3dOf } from "./board_3d";
import type { Preview } from "./move_envelope";
import type { Scene } from "./scene";
import type { Renderer3d, View3d } from "./viewer_3d";

// How far Turn left and Turn right turn the board, in degrees, and how much nearer Zoom in brings it: a look, no size.
const TURN_DEGREES = 30;
const ZOOM_STEP = 0.8;

interface Button {
  onclick: ((ev: never) => unknown) | null; // `never`, so a real HTMLButtonElement fits and a plain object does too (faces.ts)
  focus(): void;
  setAttribute(name: string, value: string): void;
  getAttribute(name: string): string | null;
}
interface Box {
  hidden: boolean | string;
  textContent: string | null;
}
// The shell's parts: the switch (#switch3d, its reasons as data-*), its two buttons, the reason line; the stage (#stage3d) with the view (canvas,
// tools, caption) and the no-3D state (#no3d) with its Show 2D button; and the body, whose data-view3d="on" hides the 2D parts (viewer.css).
export interface Switch3d {
  body: { setAttribute(name: string, value: string): void; removeAttribute(name: string): void };
  control: { hidden: boolean | string; dataset: { breadboardOnly?: string; preview?: string } };
  off: Button;
  on: Button;
  reason: Box;
  stage: Box;
  view: Box;
  caption: Box & { dataset: CaptionWords };
  none: Box;
  back: Button;
  left: Button;
  right: Button;
  above: Button;
  reset: Button;
  nearer: Button;
  farther: Button;
}

// The caption's words, the shell's (#caption3d's data-*): how to turn and zoom it, the parts whose family spark assumed (as the 2D sheet says),
// and what lies flat for want of a size (P1891): the board with no thickness, the wires always. The parts that lie flat are named in the core's
// own words, the scene's body_notes (P2037), which leave out the dev board, and so are the board's sizes that nobody verified (its relief's words). A sentence with no part is left out. Each part goes by the sheet's name for it.
export interface CaptionWords {
  turn?: string;
  assumed?: string; // with {parts}
  flatBoard?: string; // when the scene gives the board no thickness or no outline, so it lies flat (P1892)
  flatWires?: string; // when the step shows a wire
}
export function captionOf(board: Board3d, words: CaptionWords, wires: boolean): string {
  const listed = (sentence: string | undefined, names: string[]) => (names.length && sentence ? sentence.replace("{parts}", names.join(", ")) : "");
  const named = (ids: string[]) => board.parts.filter((part) => ids.includes(part.id)).map((part) => part.name); // only the parts shown at the step
  const unloaded = board.parts.filter((part) => part.made && !part.look).map((part) => part.id); // the core gave a body, this screen has no look: its own notes would lie
  const flat = [...board.notes.map((note) => listed(note.words, named(note.parts.filter((id) => !unloaded.includes(id))))), listed(board.flatNote ?? undefined, named(unloaded))];
  const assumed = board.parts.filter((part) => part.look && part.assumed).map((part) => part.name);
  const ofBoard = board.thickness === null || board.outline === null ? [words.flatBoard] : board.relief ? [board.relief.words, board.note] : []; // the table under a real body is plain, so the sheet's note is said here
  return [words.turn, ...flat, listed(words.assumed, assumed), ...ofBoard, wires ? words.flatWires : undefined].filter(Boolean).join(" ");
}

const pressed = (b: Button): boolean => b.getAttribute("aria-pressed") === "true";

const press = (parts: Switch3d, on: boolean): void => {
  parts.on.setAttribute("aria-pressed", String(on));
  parts.off.setAttribute("aria-pressed", String(!on));
};

// The no-3D state in place of the view: a window with no WebGL2, a plate the browser refused, or a context lost while it showed (screen.ts).
export function cannot3d(parts: Pick<Switch3d, "view" | "none">): void {
  parts.view.hidden = true;
  parts.none.hidden = false;
}

// Back to 2D: the 3D board is cleared (when it was on) and the page shows its 2D parts again. A refusal calls it too (screen.ts).
export function leave3d(parts: Switch3d, renderer: Renderer3d): void {
  if (pressed(parts.on)) renderer.clear();
  press(parts, false);
  parts.body.removeAttribute("data-view3d");
  parts.stage.hidden = true;
  parts.none.hidden = true;
}

// Wire the switch to a newly drawn scene. A 3D view that was on stays on and draws the new scene, unless this scene has no 3D: then it goes back
// to 2D. onclick, not addEventListener, so the next wiring replaces the handlers of the last scene. `view` is the step's view now (P1948); the
// returned `follow` draws it again when the step changes: only with 3D on and its mesh built (never while a show is pending).
// `switched` is called after the view changed between 2D and 3D (P1953: the pick's ring and the readout are drawn for the view that is on).
export function wireSwitch3d(parts: Switch3d, scene: Scene, preview: Preview | null, renderer: Renderer3d, canDraw: () => boolean, view: () => View3d, switched: () => void = () => {}): () => void {
  let board: Board3d | null;
  try {
    board = board3dOf(scene);
  } catch {
    board = null; // a part's pin that names no hole: 2D draws what it can, 3D draws nothing
  }
  const drawable = board !== null;
  if (board) parts.caption.textContent = captionOf(board, parts.caption.dataset, (scene.joins ?? []).length > 0);
  const was = pressed(parts.on);
  const why = preview && !preview.written ? parts.control.dataset.preview : drawable ? undefined : parts.control.dataset.breadboardOnly;
  parts.control.hidden = false;
  parts.on.setAttribute("aria-disabled", String(why !== undefined)); // aria-disabled only: 3D stays in the tab order and says why it is off
  parts.reason.hidden = why === undefined;
  parts.reason.textContent = why ?? "";

  const flat = (): void => {
    leave3d(parts, renderer);
    switched();
  };
  const cannot = (): void => cannot3d(parts);
  let pending = 0; // the shows still pending (a press, a leave and a press again overlap): the step is drawn when each ends, never while one is
  // The step: the caption names only the parts placed by it, then the renderer draws the plate and lights the meshes.
  const look = async (): Promise<void> => {
    const now = view();
    if (board) parts.caption.textContent = captionOf({ ...board, parts: board.parts.filter((part) => now.step.parts.includes(part.id)) }, parts.caption.dataset, now.step.wires.length > 0);
    await renderer.step(now);
  };
  // The view that is up, drawn again: the step's caption and plate (a stepped view, a model that failed)
  const follow = (): void => {
    if (!pressed(parts.on) || pending > 0 || parts.view.hidden === true) return;
    look().catch(cannot);
  };
  // A part whose kept model did not load lies flat: it has no look now, so flat_note names it (P2037 PR 2b-2)
  const failed = (id: string): void => {
    if (board) board = { ...board, parts: board.parts.map((part) => (part.id === id ? { ...part, look: null } : part)) };
    follow();
  };
  const deep = async (): Promise<void> => {
    if (board) board = board3dOf(scene); // a failure of the last show is not this one's: the viewer asks for the model again
    press(parts, true);
    parts.body.setAttribute("data-view3d", "on");
    switched();
    parts.stage.hidden = false;
    if (!canDraw()) return cannot();
    parts.none.hidden = true;
    parts.view.hidden = false;
    pending++;
    try {
      try {
        await renderer.show(scene, failed);
      } finally {
        pending--;
      }
      if (pending === 0 && pressed(parts.on)) await look(); // 2D may have been pressed while the show was pending; the last of overlapping shows draws
    } catch {
      cannot(); // a browser that taints the plate's canvas (Safari, not checked) or a lost context
    }
  };
  parts.on.onclick = () => (parts.on.getAttribute("aria-disabled") === "true" ? undefined : deep());
  parts.off.onclick = flat;
  parts.back.onclick = () => {
    flat();
    parts.off.focus(); // Show 2D hides itself, so the focus goes to the 2D button, the switch's own
  };
  parts.left.onclick = () => renderer.turn(TURN_DEGREES);
  parts.right.onclick = () => renderer.turn(-TURN_DEGREES);
  parts.above.onclick = () => renderer.fromAbove();
  parts.reset.onclick = () => renderer.reset();
  parts.nearer.onclick = () => renderer.zoom(ZOOM_STEP);
  parts.farther.onclick = () => renderer.zoom(1 / ZOOM_STEP);
  if (was && why === undefined) void deep();
  else if (was) flat();
  return follow;
}
