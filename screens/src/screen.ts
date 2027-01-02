// The one walk of both shells (the dev page and the MCP App): draw the scene, then Back, Next and the arrow keys from
// step 1, and the pick of a part (picker.ts). Every step's words and every part's words are the scene's; a shell writes
// none of its own. A shell holds the ids sheet (with its data-pick-label), words, step, readout (with its data-label),
// back and next, and the faces control (the top row's #faces with its three buttons).
// story: story-wire-from-the-sheet
import type { Preview } from "./move_envelope";
import { wireFaces } from "./faces";
import { type DragHost, type DragShell, wireDrag } from "./drag_view";
import { wireTellCopy } from "./tell_copy";
import { step3dAt } from "./board_3d";
import { type ModelLoad, modelOf } from "./model_3d";
import { firstStep, isShown, joinsAt, lastStep, marksShown, openingStep, UNKEPT_LABEL, stepFrom, stepLine, veilAt, walkWords, navAt } from "./player";
import type { Scene } from "./scene";
import { type ContextSink } from "./context_sink";
import { writeReadout } from "./pick_line";
import type { OperationRunner } from "./operation_runner";
import { inRadiogroup, type Part, pickLine, tellPick, wirePicker } from "./picker";
import { wirePick3d } from "./pick3d";
import { type ChangeFocus, escapeLooks, wireChangeList } from "./change_list";
import { drawMarks } from "./preview_marks";
import { drawVeil } from "./step_veil";
import { cannot3d, leave3d, type Switch3d, wireSwitch3d } from "./switch_3d";
import { type Renderer3d, ThreeBoardRenderer } from "./viewer_3d";
import { mount, show } from "./viewer";
import { wireNames } from "./part_names";
import { type FocusParts, wireFocus } from "./view_focus";
import { WordsBox } from "./words_box";

const byId = (doc: Document, id: string): HTMLElement => doc.getElementById(id) as HTMLElement;

// P1889: the one 3D renderer of the page, made on the first press of 3D, so a window that never draws 3D makes no WebGL context.
// WebGL2 is probed once; a context the browser takes away later shows the no-3D state, and 3D stays off for the page's life.
let three: ThreeBoardRenderer | null = null;
let webgl2: boolean | null = null;
// P2037 PR 2b-2: the loader of the kept models of this host's project: only a host that can run a tool has it, and a host that does not run `show-model-base64`
// (Claude Desktop's App) gives no model, so the part lies flat. One per runner and project, so a redraw asks the host for no file twice.
let models: { runner: OperationRunner; project: string; load: ModelLoad } | null = null;
// The project is "" on the `--web` page (the server fills in its one project), so only a missing project (a host with no project to give) gives no loader.
export const modelsOf = (host: Host): ModelLoad | undefined => {
  const project = host.drag?.project();
  if (!host.runner?.available() || typeof project !== "string") return undefined;
  if (models?.runner !== host.runner || models.project !== project) models = { runner: host.runner, project, load: modelOf(host.runner, project) };
  return models.load;
};
// The part under a point of the window in the 3D view, for a feedback note (P2135).
export const partAt3d = (x: number, y: number): string | null => three?.partAt(x, y) ?? null;
export const redraw3d = (): void => three?.redraw();
const renderer3d = (doc: Document, host: Host = {}): Renderer3d => ({
  show: (scene, failed) => {
    const holder = byId(doc, "canvas3d");
    three ??= new ThreeBoardRenderer(holder, holder.dataset.label ?? "", () => {
      webgl2 = false;
      const parts = parts3d(doc);
      if (parts) cannot3d(parts);
    });
    return three.show(scene, failed, modelsOf(host));
  },
  step: async (view) => void (await three?.step(view)),
  turn: (degrees) => three?.turn(degrees),
  fromAbove: () => three?.fromAbove(),
  reset: () => three?.reset(),
  zoom: (factor) => three?.zoom(factor),
  clear: () => three?.clear(),
  partAt: partAt3d,
});
// The shell's 3D parts (switch_3d.ts), or null for a shell that has no 3D switch.
const parts3d = (doc: Document): Switch3d | null => {
  const control = doc.getElementById("switch3d");
  if (!control) return null;
  const button = (selector: string) => control.querySelector(selector) as HTMLButtonElement;
  const own = (id: string) => byId(doc, id) as HTMLButtonElement;
  return {
    body: doc.body, control: control as unknown as Switch3d["control"], off: button('[data-view3d="off"]'), on: button('[data-view3d="on"]'),
    reason: byId(doc, "reason3d"), stage: byId(doc, "stage3d"), view: byId(doc, "view3d"), caption: byId(doc, "caption3d"), none: byId(doc, "no3d"),
    back: own("back3d"), left: own("left3d"), right: own("right3d"), above: own("above3d"), reset: own("reset3d"), nearer: own("nearer3d"), farther: own("farther3d"),
  };
};
// P1949: the shell's step-view group (#focus, view_focus.ts), or null for a shell that has none.
const partsFocus = (doc: Document): FocusParts | null => {
  const control = doc.getElementById("focus");
  if (!control) return null;
  const button = (selector: string) => control.querySelector(selector) as HTMLButtonElement;
  return { control: control as unknown as FocusParts["control"], step: button('[data-focus="step"]'), whole: button('[data-focus="whole"]'), reason: byId(doc, "reasonFocus") };
};
// sessionStorage can throw before it is read (the App's frame): wireFocus holds the throw too, and so does this
const storageOf = (doc: Document): Pick<Storage, "getItem" | "setItem"> => ({
  getItem: (key) => (doc.defaultView as Window).sessionStorage.getItem(key),
  setItem: (key, value) => (doc.defaultView as Window).sessionStorage.setItem(key, value),
});
const canDraw3d = (doc: Document) => (): boolean => (webgl2 ??= doc.createElement("canvas").getContext("webgl2") !== null);

// One height for the words box: the tallest step's at the box's width, measured in an offscreen copy of the box, on load
// and again on each width change.
export function fitWords(doc: Document, words: HTMLElement, scene: Scene): void {
  const ghost = words.cloneNode(false) as HTMLElement;
  ghost.removeAttribute("id"); // the class stays: the words' font and line height are the class's, so the ghost lays out as the box does
  ghost.style.cssText = "position:absolute;visibility:hidden;left:0;height:auto;min-height:0;";
  const box = new WordsBox(
    [...scene.steps.map((s) => s.words), scene.finished_words ?? ""],
    (text, width) => {
      ghost.style.width = width + "px";
      ghost.textContent = text;
      doc.body.appendChild(ghost);
      const height = ghost.offsetHeight;
      ghost.remove();
      return height;
    },
  );
  const fit = (): void => {
    const height = box.heightAt(words.clientWidth);
    if (height !== null) words.style.height = height + "px";
  };
  fit();
  const Observer = (doc.defaultView as (Window & typeof globalThis) | null)?.ResizeObserver;
  if (Observer) new Observer(fit).observe(words);
}

// What a host gives the walk: a sink that hears each pick, and the way Tell Claude sends a message. The dev page has no host, so
// it gives none: no pick is told, and the Tell Claude button hides. `runner` runs an Operation of spark (P1575); the kept-board toggle (P1592) reads it,
// and P1577's buttons will; where it is not available() a button falls back to Tell Claude, which needs no server tool.
export interface Host {
  sink?: ContextSink;
  send?: (text: string) => Promise<boolean>;
  runner?: OperationRunner;
  drag?: DragHost; // P1636: what a trail's drag needs of the host; with a runner that is available() and a picture with a back face, the drag is wired
}

// What a step shows of a move's preview (P1504, P1594): the marks on the last step only. A move that is not kept yet says so on every step, with the
// line "Preview · step N of M" and the strip, because the picture is the unkept layout on any step, Back or not. A kept move (a write) shows its marks
// and its strip (Python's words, preview.words) on the last step, and a plain line and no strip before it. A scene with no preview has no marks, no strip and a plain line.
export function showPreview(doc: Document, marks: { style: { display: string } } | null, preview: Preview | null, n: number, last: number): void {
  const unkept = preview !== null && !preview.written;
  const onLast = preview !== null && marksShown(n, last);
  if (marks) marks.style.display = onLast ? "" : "none";
  const strip = doc.getElementById("strip");
  if (strip) strip.hidden = !(unkept || onLast);
  const changes = doc.getElementById("changes"); // P1705: the change list stands where the marks do, and only when Python gave a list
  if (changes) changes.hidden = !(onLast && (preview?.groups?.length ?? 0) > 0);
  byId(doc, "step").textContent = stepLine(n, last, unkept);
}

// A refused drop's words in the strip at the top, in red, until the next action (P1746); null gives the strip back to the preview's words as `open` put them.
export function refuseStrip(doc: Document, text: string | null, preview: Preview | null, marks: { style: { display: string } } | null, n: number, last: number): void {
  const strip = doc.getElementById("strip");
  if (!strip) return;
  if (text !== null) {
    strip.textContent = text;
    strip.dataset.state = "refused";
    strip.hidden = false;
  } else if (strip.dataset.state === "refused") {
    strip.dataset.state = "";
    strip.textContent = preview ? preview.words : "";
    showPreview(doc, marks, preview, n, last);
  }
}

// P1717: the line under the picture for the jumpers not drawn: the scene's own sentence, or hidden when it has none. Only a new picture changes it, a refusal leaves it.
export function showUndrawn(doc: Document, text: string | null): void {
  const line = doc.getElementById("undrawn");
  if (!line) return;
  line.textContent = text ?? "";
  line.hidden = text === null;
}

// The board's title (P1545) at the top row's left; no title hides the h1 (a perfboard's comes with its own card).
export function showTitle(doc: Document, title: string | null): void {
  const h1 = doc.getElementById("title"); // a shell with no title shows none
  if (!h1) return;
  h1.textContent = h1.title = title ?? "";
  h1.hidden = title === null;
}

// The shell's words for the drag of this kind of board (data-* on #sheet, the breadboard's with a `hole` before them: it says hole where a trail says pad).
// A breadboard that shows a move's preview adds the words that a new move replaces it.
export function dragShell(sheet: HTMLElement, breadboard: boolean, previewing: boolean): DragShell {
  const word = (name: string): string => sheet.dataset[breadboard ? `hole${name[0].toUpperCase()}${name.slice(1)}` : name] ?? "";
  const again = breadboard && previewing ? word("againLabel") : "";
  return {
    grab: [word("grabLabel"), again].filter((x) => x !== "").join(" "),
    enter: word("enterLabel"),
    back: breadboard ? word("lastLabel") : word("backLabel"),
    checking: word("checkingLabel"),
    failed: word("failedLabel"),
    holding: breadboard ? word("holdingLabel") : undefined,
  };
}

// The line a breadboard's readout holds at rest (the PO's words on the artboard): the shell's grab label and enter label.
export const restHint = (sheet: HTMLElement): string => {
  const shell = dragShell(sheet, true, false);
  return [shell.grab, shell.enter].filter((x) => x !== "").join(" ");
};

// The readout's line with no hover: on the last step of a breadboard with a drag, the hint when nothing is picked, and the pick's line with the enter hint after it.
// In 3D (P1953) a drag turns the board and Enter moves nothing, so the line is the pick's alone.
export const atRest = (pick: string, hint: string, enter: string, onLast: boolean, in3d = false): string =>
  !onLast || in3d ? pick : pick === "" ? hint : enter === "" ? pick : `${pick}${/[.!?]$/.test(pick) ? "" : "."} ${enter}`; // P1651: the part's words end without a stop

// The enter hint of a pick's line: none for a part that only moves with another (its words say why, and Enter would do nothing; P1646).
export const enterFor = (scene: Scene, picked: string | null, enter: string): string => (movesWith(scene, picked) ? "" : enter);

// Whether a part only moves with another one.
export const movesWith = (scene: Scene, id: string | null): boolean => (scene.parts ?? []).some((p) => p.id === id && p.moves_with !== undefined);

// The scene's parts as the picker reads them at step n: one that the step does not show yet cannot be picked.
export const partsAt = (scene: Scene, n: number): Part[] =>
  (scene.parts ?? []).map((p) => ({ id: p.id, words: p.words, hidden: !isShown(scene, n, p.id) }));

// Draw `scene` in the shell and open on its first step, or, with the `preview` of a move (P1504, a scene fact, never a host's), on its last: the
// finished board, with the marks and the strip of Python's words over it, on that step only (Back walks: the earlier steps show no marks, but an unkept move keeps its strip and its Preview line).
// A redraw (P1579) opens on `stay`, the step the person was at, when the new scene still holds it. Returns the step the walk is at now.
// The step function's `walked` says if the person moved through the steps; a redraw hands it back in as `walkedBefore` (P1854).
// Throws a SceneError when the scene cannot be drawn.
export type Walk = (() => number) & { walked?: () => boolean };
export function open(scene: Scene, doc: Document, host: Host = {}, preview: Preview | null = null, stay: number | null = null, keep = false, walkedBefore = false): Walk {
  const words = byId(doc, "words");
  // a draw that throws below (an unsafe picture, bad marks) has no old label or strip to refuse over: refuse reads the step line (P1595)
  const oldStrip = doc.getElementById("strip");
  if (oldStrip) oldStrip.hidden = true;
  const oldChanges = doc.getElementById("changes");
  if (oldChanges) {
    oldChanges.hidden = true;
    oldChanges.replaceChildren();
  }
  const oldStep = doc.getElementById("step");
  if (oldStep) oldStep.textContent = "";
  const control = byId(doc, "faces");
  const faceWas = control.querySelector<HTMLButtonElement>('button[aria-pressed="true"]')?.dataset.face ?? ""; // P1636: a redraw keeps the face the person is on
  const sheet = byId(doc, "sheet");
  sheet.onkeydown = null; // the last picture's drag, if any, is gone
  for (const name of ["tabindex", "role", "aria-label"]) sheet.removeAttribute(name);
  const mounted = mount(sheet, scene, words.dataset.unsafe); // the refusal's words are the shell's own
  showTitle(doc, scene.surface.title);
  showUndrawn(doc, scene.undrawn);
  const first = firstStep(scene);
  if (first === null) throw new Error("The scene has no steps.");
  const last = lastStep(scene) ?? first;
  const start: number = first; // narrowed here, so render() keeps it a number
  const marks = preview ? drawMarks(mounted.svg, preview, words.dataset.unsafe ?? "", mounted.parts) : null;
  const changes = doc.getElementById("changes"); // a shell with none shows the marks only
  const looking: ChangeFocus | null = preview && marks && changes ? wireChangeList(doc, { list: changes, marks, sheet, sink: host.sink }, preview) : null;
  const strip = doc.getElementById("strip"); // a shell with no strip shows the marks only
  if (strip) strip.textContent = preview ? preview.words : ""; // render() shows it where the marks show
  let n = openingStep(scene, preview !== null, stay, keep) ?? first;
  let walked = walkedBefore; // P1854: until Back, Next, an arrow or "Wire it step by step", a board on its last step says it is complete
  words.classList.remove("refused");
  let faceChanged = (_name: string): void => {};
  let stepped = (): void => {}; // a trail drag in the air ends with the step
  let dragSays = false; // the readout holds a trail drag's words
  let dragHeld = (): boolean => false; // the drag holds a part: the picker leaves it the arrows
  wireFaces(control, [...control.querySelectorAll<HTMLButtonElement>("button")], mounted, faceWas, (name) => faceChanged(name));
  const switch3d = parts3d(doc);
  let switched = (): void => {}; // P1953: set below, once the picker exists; wireSwitch3d can call it at once
  const renderer = renderer3d(doc, host);
  let wholeBoard = (): boolean => false; // P1949: wired below, once paint exists
  // P1948: the 3D view follows the step; the view reads the step and the mounted picture as they are when it is drawn
  const follow3d = switch3d
    ? wireSwitch3d(switch3d, scene, preview, renderer, canDraw3d(doc), () => ({
        step: step3dAt(scene, n, preview !== null, last),
        picture: mounted.svg,
        line: stepLine(n, last, preview !== null && !preview.written),
        dim: !wholeBoard(),
      }), () => switched())
    : () => {};
  const readout = byId(doc, "readout");
  const label = readout.dataset.label ?? "";
  let line = "";
  let enterHint = ""; // and ends a pick's line, there
  let rest = ""; // a breadboard whose drag is wired says on its last step how to move something, while nothing is hovered, picked or held
  const shownLine = (): string => atRest(line, rest, enterFor(scene, picker.pick.picked, enterHint), n === last, doc.body.dataset.view3d === "on");
  const picked = wireTellCopy(byId(doc, "pickbar"), byId(doc, "tell") as HTMLButtonElement, byId(doc, "copy") as HTMLButtonElement, byId(doc, "told"), {
    line: () => line,
    send: host.send,
    write: (text) => (doc.defaultView as Window).navigator.clipboard.writeText(text),
    select: () => (doc.defaultView as Window).getSelection()?.selectAllChildren(readout),
  });
  const picker = wirePicker(mounted.svg, () => partsAt(scene, n), {
    label: byId(doc, "sheet").dataset.pickLabel,
    held: () => dragHeld(),
    dots: (id) => movesWith(scene, id), // its pin dot has no grab, so its hover says why (P1646)
    hovered: (words) => {
      if (!dragSays) writeReadout(readout, words === null ? shownLine() : line, words); // a drag's words (or its hint) are not a hover's to clear
    },
    changed: (words) => {
      line = pickLine(label, words);
      writeReadout(readout, shownLine(), null, true); // a new pick is read aloud, even right after a hover
      picked();
      if (host.sink) tellPick(host.sink, label, words);
    },
  });
  readout.classList.remove("refused");
  writeReadout(readout, "", null); // a new picture has no pick: no old readout, and no buttons (picked() hides the bar)
  picked();
  control.onclick = () => picker.refresh(); // a face change hides parts from a screen reader
  if (switch3d) {
    wirePick3d(byId(doc, "canvas3d"), renderer.partAt, picker.choose, picker.hover);
    switched = () => {
      picker.refresh(); // a pick made in 3D gets its ring in 2D
      writeReadout(readout, shownLine(), null);
    };
  }
  const shown = control.querySelector<HTMLButtonElement>('button[aria-pressed="true"]')?.dataset.face ?? "";
  if (host.drag && host.runner?.available()) {
    const dragged = wireDrag({
      svg: mounted.svg, mounted, scene, sheet, runner: host.runner, host: host.drag, shown: (step) => joinsAt(scene, n).includes(step),
      onLast: () => n === last,
      strip: (text) => refuseStrip(doc, text, preview, marks, n, last),
      picked: () => picker.pick.picked,
      shell: dragShell(sheet, scene.surface.kind === "breadboard", preview !== null),
      say: (text, loud, refused) => {
        readout.classList.toggle("refused", refused);
        dragSays = text !== null;
        if (text === null) writeReadout(readout, shownLine(), null);
        else {
          readout.setAttribute("aria-live", loud ? "polite" : "off");
          readout.textContent = text;
        }
      },
    });
    if (dragged) {
      faceChanged = dragged.face;
      stepped = dragged.stepped;
      dragHeld = dragged.held;
    }
    faceChanged(shown);
    if (dragged && scene.surface.kind === "breadboard") {
      rest = restHint(sheet);
      enterHint = dragShell(sheet, true, false).enter;
      writeReadout(readout, shownLine(), null);
    }
  }

  // P1949: the veil, the 3D view and the step-view group, which a press of its buttons draws again without a step change (no stepped(), no preview strip, no readout)
  const focusParts = partsFocus(doc);
  const focus = focusParts ? wireFocus(focusParts, storageOf(doc), () => paint()) : null;
  wholeBoard = () => focus?.whole() ?? false;
  const names = doc.getElementById("names") as HTMLButtonElement | null;
  if (names) wireNames(names, mounted.svg, storageOf(doc), () => paint());
  function paint(): void {
    const spotlight = veilAt(scene, n, preview !== null, last);
    drawVeil(mounted, scene.holes, spotlight, n, words.dataset.unsafe ?? "", !wholeBoard()); // P1549: the veil; a preview's marks show on the last step, which has none
    focus?.paint(spotlight !== null);
    follow3d(); // after the veil, so the plate is the 2D picture of this step
  }
  function render(): void {
    show(mounted, scene, n);
    showPreview(doc, marks, preview, n, last);
    paint();
    picker.refresh();
    stepped();
    writeReadout(readout, shownLine(), null); // a step change leaves no old hover line
    words.textContent = walkWords(scene, n, preview === null && !walked);
    const nav = navAt(n, start, last); // P1768: a refusal disabled all three, so each draw sets every one again
    (byId(doc, "back") as HTMLButtonElement).disabled = nav.back.disabled;
    (byId(doc, "next") as HTMLButtonElement).disabled = nav.next.disabled;
    const steps = byId(doc, "steps") as HTMLButtonElement;
    steps.hidden = nav.steps.hidden;
    steps.disabled = nav.steps.disabled;
    doc.body.dataset.step = String(n);
  }
  const go = (d: number): void => {
    const to = stepFrom(scene, n, d);
    if (to === n) return; // an arrow at either end moves nothing, so it walks nothing
    walked = true;
    n = to;
    render();
  };
  byId(doc, "back").onclick = () => go(-1);
  byId(doc, "next").onclick = () => go(1);
  byId(doc, "steps").onclick = () => {
    walked = true;
    n = first;
    render();
    byId(doc, "next").focus?.(); // the button hides itself at step 1
  };
  doc.onkeydown = (e) => {
    if (e.defaultPrevented || inRadiogroup(e.target)) return; // a held or picked trail takes the arrows (P1636); the arrows inside the radiogroup move the pick, not the step
    if (escapeLooks(e)) looking?.clear(); // P1705: back to all the changes
    if (e.key === "ArrowLeft") go(-1);
    if (e.key === "ArrowRight") go(1);
  };
  fitWords(doc, words, scene);
  render();
  return Object.assign(() => n, { walked: () => walked });
}

// Put a refusal's words where the step's words go, never a blank frame.
export function refuse(doc: Document, text: string): void {
  const words = byId(doc, "words");
  words.style.height = "";
  words.textContent = text;
  words.classList.add("refused");
  const strip = doc.getElementById("strip");
  // no old move's strip over a refusal, but the unkept picture stays with its label and strip (the step line says Preview, P1595)
  if (strip && !doc.getElementById("step")?.textContent?.startsWith(UNKEPT_LABEL)) strip.hidden = true;
  if (strip?.hidden) {
    const changes = doc.getElementById("changes");
    if (changes) changes.hidden = true; // no list over a picture that is gone
  }
  byId(doc, "faces").hidden = true; // the old picture, if any, has no control over it
  const switch3d = parts3d(doc);
  if (switch3d) {
    leave3d(switch3d, renderer3d(doc)); // P1889: no 3D board over a refusal either
    switch3d.control.hidden = true;
    switch3d.reason.hidden = true;
  }
  for (const id of ["focus", "reasonFocus", "names"]) {
    const part = doc.getElementById(id);
    if (part) part.hidden = true; // P1949: the step view has no picture to act on, and no part to name
  }
  // P1621: the old walk stops, so Back, Next and the arrows draw no step's words over the refusal; a new answer's open() wires them again.
  // The pick and the keyboard drag stay (drag_view.ts, picker.ts own their keys). The focus leaves a Next that is disabled for the words.
  for (const id of ["back", "next", "steps"]) {
    const button = doc.getElementById(id) as HTMLButtonElement | null;
    if (button) button.disabled = true;
    if (button && doc.activeElement === button) {
      words.tabIndex = -1;
      words.focus?.();
    }
  }
  doc.onkeydown = null;
  // the old pick has no readout or buttons over a refusal (a shell that holds none has nothing to clear)
  const bar = doc.getElementById("pickbar");
  if (bar) bar.hidden = true;
  const readout = doc.getElementById("readout");
  if (readout) readout.textContent = "";
}
