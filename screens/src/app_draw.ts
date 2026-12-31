// What the App does with each answer, apart from the host and the page (P1579 review): `AppDrawer.draw` shows a tool-result or a revalidated
// scene, and says to the revalidator what is on screen. Only a show-layout scene is tracked, never a move's preview or a written edit; a
// revalidated redraw stays on the step the person is at and does not clear Claude's pick (telling Claude of a redraw is P1578's); `connectApp`
// hands the host's tool-result to `draw` and the call's arguments to the revalidator. The seams (open, refuse) are injected for a test.
import type { AppBridge } from "./mcp_app_bridge";
import type { BoardNotes } from "./board_notes";
import { contextLine } from "./pick_line";
import type { DragHost } from "./drag_view";
import { findingWords } from "./envelope";
import { isRefusedMove, previewOf, tellOf } from "./move_envelope";
import { fingerprintOf, keepValues, writeOutcome } from "./keep";
import type { WriteOutcome } from "./keep";
import { blocked, historyOf, historyWords, stepValues } from "./history_line";
import type { Blocked } from "./history_line";
import type { Preview } from "./move_envelope";
import type { ToolResult } from "./mcp_app_bridge";
import type { Tracker } from "./revalidator";
import { sceneOf } from "./scene";
import type { Hole, Scene } from "./scene";
import type { ShownBoard } from "./note_mode";
import type { Host, open as openScene, refuse as refuseScene, Walk } from "./screen";

const isObject = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null;

export interface AppDrawerDeps {
  doc: Document;
  host: Host;
  revalidator: Tracker;
  open: typeof openScene;
  refuse: typeof refuseScene;
  tell: (text: string) => void; // the pick of the old picture is gone: Claude's context keeps none
  afterDraw: () => void; // the frame's size
  kept?: HTMLElement | null; // the kept-board toggle (P1592); the dev page has none
  keep?: HTMLButtonElement | null; // Keep this move (P1577), in the same row; the dev page has none
  keepNote?: HTMLElement | null; // why Keep cannot run on this preview: the shell's sentence, shown when the preview has no fingerprint
  history?: HistoryLine | null; // Undo and Redo on a board as it stands (P1629); the dev page has none
  notes?: Pick<BoardNotes, "show"> | null; // P1980: the answer's notes over the board (board_notes.ts); a page whose journey draws them has none
  onWritten?: (envelope: unknown) => void; // P1980: a write (Keep, Undo, Redo) stands: the journey takes its notes and steps, for the board's answer is the newest
}

// The History line's elements (P1629): its words, the two buttons and the why of each when it cannot run.
export interface HistoryLine {
  line: HTMLElement;
  words: HTMLElement;
  undo: HTMLButtonElement;
  redo: HTMLButtonElement;
  undoWhy: HTMLElement;
  redoWhy: HTMLElement;
}

// The call that shows the kept board: the tool input's project and the move's own surface (never a default: a perfboard's preview
// would show the breadboard). Null when either is missing.
export function keptCall(args: Record<string, unknown>, envelope: unknown): { project: string; surface: string } | null {
  const data = isObject(envelope) && isObject(envelope.data) ? envelope.data : null;
  const surface = data !== null && isObject(data.edit) ? data.edit.surface : null;
  return typeof args.project === "string" && typeof surface === "string" ? { project: args.project, surface } : null;
}

// The switch shows on a move that is not kept yet, when the host can run a tool; the call is built when it is pressed.
// The sheet keeps the height the move's picture had while the kept board shows (its view box may be shorter), so the toggle stays under the pointer.
export const sheetHold = (height: number, kept: boolean): string => (kept ? `${height}px` : "");

export const keptShown = (envelope: unknown, available: boolean): boolean => available && previewOf(envelope)?.written === false;

// The kind settings a view is drawn with (the fingerprint hashes them): a press and a drag send the tool input's, so they plan what the picture shows.
export const KIND_SETTINGS = ["track_routing", "trail_spacing"];
const NO_FINDING = "The call failed and gave no finding.";
const NOT_KEPT = "Nothing was kept and the answer gave no finding.";
const NOT_STEPPED = "Nothing was changed and the answer gave no finding.";

export class AppDrawer {
  private drawn = false;
  private stepNow: Walk = () => 1; // the step the open walk is at, and whether the person walked it
  private epoch = 0; // each draw and each press rises it: an answer of an older one is dropped
  private args: Record<string, unknown> = {};
  // the moved board, for the press back; `values` are the call that made the preview (null: the tool input, which may come after the result)
  private held: { envelope: unknown; scene: Scene; preview: Preview | null; values: Record<string, unknown> | null } | null = null;
  private keeping = false; // a write (Keep, Undo, Redo) is out: no drag starts, no second press runs
  // the History line's board: its surface, the fingerprint a press guards with, the words and why each button cannot run (null: the line is hidden)
  private step: { surface: string; fingerprint: string | null; words: string | null; blocked: { undo: Blocked; redo: Blocked } } | null = null;
  private keptOn = false;
  private board = ""; // the shell's line of which board shows
  private holes = new Map<string, Promise<Hole[]>>(); // a surface's every hole, asked once (P1637)

  constructor(private d: AppDrawerDeps) {}

  // The host's tool input, for the kept board's call.
  use(args: Record<string, unknown>): void {
    this.args = args;
  }

  // What a feedback note says of the board (P2135): the project, the surface and the fingerprint of what is drawn, a preview's too.
  shown(): ShownBoard {
    const { project, surface } = this.args;
    const text = (v: unknown): string | null => (typeof v === "string" && v !== "" ? v : null);
    return { project: text(project), surface: this.held?.scene.surface.id ?? this.step?.surface ?? text(surface), fingerprint: this.held ? fingerprintOf(this.held.envelope) : this.step?.fingerprint ?? null };
  }

  // The host the walk gets: its sink tells the board line with each pick line.
  private host(): Host {
    const sink = this.d.host.sink;
    const host: Host = sink ? { ...this.d.host, sink: { tell: (text) => sink.tell(contextLine(this.board, text)) } } : this.d.host;
    return { ...host, drag: host.drag ?? this.drag() };
  }

  // What a trail's drag takes of the App (P1636): the tool input's project, the picture's own trail spacing (a dry run plans what the picture shows),
  // and a drop's preview drawn as any tool result is.
  private drag(): DragHost {
    return {
      project: () => (typeof this.args.project === "string" ? this.args.project : null),
      settings: () => Object.fromEntries(KIND_SETTINGS.filter((k) => typeof this.args[k] === "string").map((k) => [k, this.args[k]])),
      preview: (envelope, values) => this.draw({ structuredContent: envelope }, false, values),
      busy: () => this.keeping,
      holes: (scene) => this.everyHole(scene),
      told: (words) => this.d.host.sink?.tell(words), // after the draw, which tells "" first
    };
  }

  // A breadboard's every hole: show-layout with holes "all", once for each project and surface; a failed ask is asked again at the next open.
  private everyHole(scene: Scene): Promise<Hole[]> {
    const runner = this.d.host.runner;
    const project = this.args.project;
    if (!runner || typeof project !== "string") return Promise.reject(new Error("no project"));
    const key = `${project}|${scene.surface.id}`;
    let asked = this.holes.get(key);
    if (!asked) {
      asked = runner.run("show-layout", { project, surface: scene.surface.id, holes: "all" }).then((r) => {
        const holes = r.ok ? sceneOf(r.structured).holes : null;
        if (holes === null) throw new Error("no holes");
        return holes;
      });
      this.holes.set(key, asked);
      asked.catch(() => this.holes.delete(key));
    }
    return asked;
  }

  // The switch's press: the kept board is show-layout's scene as it is (no marks); the press back draws the held moved scene, no run.
  async switchBoard(): Promise<void> {
    const { kept } = this.d;
    const runner = this.d.host.runner;
    if (!kept || !runner || !this.held) return;
    const sheet = kept.ownerDocument?.getElementById("sheet");
    const to = !this.keptOn;
    const epoch = ++this.epoch;
    try {
      if (to) {
        const call = keptCall(this.args, this.held.envelope);
        const ran = call === null ? null : await runner.run("show-layout", call);
        if (epoch !== this.epoch) return;
        if (ran === null || !ran.ok) return this.d.refuse(this.d.doc, (ran?.ok === false ? ran.finding : null) ?? NO_FINDING);
        this.board = kept.dataset.toldKept ?? "";
        if (sheet) sheet.style.minHeight = sheetHold(sheet.offsetHeight, true);
        this.stepNow = this.d.open(sceneOf(ran.structured), this.d.doc, this.host(), null, this.stepNow(), false, this.stepNow.walked?.());
        this.d.notes?.show(ran.structured, () => this.args.project);
      } else {
        this.board = kept.dataset.toldMove ?? "";
        if (sheet) sheet.style.minHeight = sheetHold(0, false);
        this.stepNow = this.d.open(this.held.scene, this.d.doc, this.host(), this.held.preview, this.stepNow(), true, this.stepNow.walked?.());
        this.d.notes?.show(this.held.envelope, () => this.args.project);
      }
      // the kept board has no strip: it keeps the move's strip space (hidden, not gone) so the row stays under the pointer
      const strip = kept.ownerDocument?.getElementById("strip");
      if (strip) strip.textContent = this.held.preview?.words ?? "";
      if (kept.parentElement) kept.parentElement.dataset.board = to ? "kept" : "";
      this.keptOn = to;
      kept.setAttribute("aria-pressed", String(to));
      this.d.host.sink?.tell(this.board); // the open cleared the pick
    } catch (e) {
      this.d.refuse(this.d.doc, e instanceof Error ? e.message : String(e));
    }
    this.d.afterDraw();
  }

  // Keep's press (P1577): the shown preview's own values with no dry run and `seen`, run as edit-layout. The press is the yes. Python decides: a kept
  // move is drawn as a written edit and Claude is told its `tell`; a refusal (scene_changed or the place check) shows its words, hides Keep and tells
  // them; a run that did not happen shows the shell's words and tells Claude nothing unless Python gave a finding. A newer draw drops only the
  // drawing of a refusal or a failure, never a kept move's.
  async keep(): Promise<void> {
    const { keep } = this.d;
    if (!keep || !this.d.host.runner || !this.held) return;
    const preview = this.held.values ?? this.args;
    if (typeof preview.project !== "string") return; // the host's tool input has not come yet: Keep never sends a call with no project
    const values = keepValues(preview, fingerprintOf(this.held.envelope));
    if (values === null) return;
    await this.press(keep, "edit-layout", values, NOT_KEPT, (outcome) => {
      if (outcome.kind === "refused") keep.hidden = true; // a stale preview cannot be kept
    }, false); // the words show in the strip only (P1621): the picture, its faces and its walk stay, the preview is still true
  }

  // Undo's and Redo's press (P1629 #2313): the board's own project, surface and settings, `seen` the fingerprint of the board on screen. The same
  // press as Keep's. A written step is drawn as a written edit. A refusal (the layout changed since the view) draws the board as it is now, so the
  // buttons match it, and says Python's words; a run that did not happen says the shell's words and draws nothing.
  async historyStep(which: "undo" | "redo"): Promise<void> {
    const h = this.d.history;
    const runner = this.d.host.runner;
    const at = this.step;
    if (!h || !runner || at === null || at.blocked[which] !== null) return;
    const values = stepValues(this.args.project, at.surface, this.drag().settings(), at.fingerprint);
    if (values === null) return;
    await this.press(h[which], `${which}-layout-edit`, values, NOT_STEPPED, async (outcome, words): Promise<string | void> => {
      if (outcome.kind !== "refused") return; // nothing ran: the board on screen is the one the person saw
      const { seen: _seen, ...board } = values;
      const epoch = this.epoch;
      const ran = await runner.run("show-layout", board);
      if (epoch !== this.epoch) return;
      if (ran.ok && ran.structured.status === "ok") this.draw({ structuredContent: ran.structured }, true); // revalidated: stays on the step the person is at
      else return (ran.ok ? findingWords(ran.structured) : ran.finding) ?? words; // the strip says why the board could not be read again
    }, true);
  }

  // The one press of a write button (Keep, Undo, Redo): busy words, one run, then Python's answer. `notWritten` shows a refusal or a failure;
  // `words` is Python's finding or the button's own `data-failed`. A kept or stepped answer is drawn and Claude is told its `tell`. Claude's one
  // quiet line for a refusal is the button's `data-told-refused` (scene_changed), for a failure its `data-told-failed`, else Python's words.
  private async press(
    button: HTMLButtonElement,
    op: string,
    values: Record<string, unknown>,
    none: string,
    notWritten: (outcome: Exclude<WriteOutcome, { kind: "written" }>, words: string) => string | void | Promise<string | void>,
    focusFailure: boolean,
  ): Promise<void> {
    const runner = this.d.host.runner;
    if (!runner || this.keeping) return;
    const epoch = ++this.epoch;
    this.keeping = true;
    const label = button.textContent;
    const strip = this.d.doc.getElementById?.("strip");
    button.textContent = button.dataset.busy ?? label; // the artboard's words while the call runs
    button.setAttribute?.("aria-busy", "true");
    button.setAttribute?.("aria-disabled", "true"); // not `disabled`: the focus stays on the button while the call runs
    if (strip && button.dataset.keeping) {
      strip.textContent = button.dataset.keeping;
      if (focusFailure) strip.hidden = false; // the History line works on a board with no strip showing
    }
    try {
      const outcome = writeOutcome(await runner.run(op, values));
      if (outcome.kind === "written") {
        this.draw({ structuredContent: outcome.envelope });
        this.d.onWritten?.(outcome.envelope);
        this.say(strip, "kept", null, true); // the written step's own words stay; the strip takes the teal and the focus
        const told = tellOf(outcome.envelope);
        if (told !== null) this.d.host.sink?.tell(told);
      } else if (epoch === this.epoch) {
        const words = outcome.words ?? (outcome.kind === "refused" ? none : button.dataset.failed ?? none);
        const said = await notWritten(outcome, words); // a callback may give other words for the strip
        this.say(strip, outcome.kind, said ?? words, outcome.kind !== "failed"); // a failure leaves the focus on the button, so a retry works at once // the strip says the same, never "Preview: nothing is kept yet."
        // Claude's one quiet line: the shell's own for scene_changed and for a call the host refused, else spark's finding
        const line = outcome.kind === "refused" && outcome.code === "scene_changed" ? button.dataset.toldRefused : outcome.words ?? (outcome.kind === "failed" ? button.dataset.toldFailed : null);
        if (line) this.d.host.sink?.tell(line);
      }
    } catch (e) {
      if (epoch === this.epoch) {
        const words = e instanceof Error ? e.message : String(e);
        if (strip) this.say(strip, "failed", words, false);
        else this.d.refuse(this.d.doc, words); // a shell with no strip has no Keep: the words go where a refusal's go
      }
    } finally {
      this.keeping = false;
      button.textContent = label;
      button.removeAttribute?.("aria-busy");
      button.removeAttribute?.("aria-disabled");
      this.paintHistory();
    }
    this.d.afterDraw();
  }

  // The strip's state (the artboard's colours, by `data-state` in viewer.css) and, with `words`, its text. `focus` moves the focus to the strip: Keep's
  // failure leaves it on the button, which is still there to press again.
  private say(strip: HTMLElement | null | undefined, state: "kept" | "refused" | "failed", words: string | null, focus: boolean): void {
    if (!strip) return;
    strip.dataset.state = state;
    if (words !== null) {
      strip.textContent = words;
      strip.hidden = false;
    }
    if (focus) {
      strip.tabIndex = -1;
      strip.focus?.();
    }
  }

  // The History line as `this.step` says: shown with its words, each button dashed and `aria-disabled` with its why while it cannot run or a write is out.
  private paintHistory(): void {
    const h = this.d.history;
    if (!h) return;
    const at = this.step;
    h.line.hidden = at === null;
    if (at === null) return;
    h.words.textContent = at.words ?? h.words.dataset.nothing ?? "";
    for (const which of ["undo", "redo"] as const) {
      const button = h[which];
      const why = h[`${which}Why`];
      const reason = at.blocked[which];
      if (reason !== null || this.keeping) button.setAttribute?.("aria-disabled", "true");
      else button.removeAttribute?.("aria-disabled");
      why.hidden = reason === null;
      why.textContent = reason === null ? "" : why.dataset[reason] ?? "";
    }
  }

  draw(result: ToolResult, revalidated = false, values: Record<string, unknown> | null = null): void {
    if (this.drawn && !revalidated) this.d.tell("");
    this.drawn = true;
    this.epoch++;
    this.keptOn = false;
    this.board = "";
    this.held = null;
    this.step = null;
    const envelope = result.structuredContent;
    this.d.notes?.show(envelope, () => this.args.project);
    const kept = this.d.kept;
    const stripNow = this.d.doc.getElementById?.("strip");
    // P1579's re-check redraws the board it already shows (`revalidated`): a refusal in the strip and the focus on it survive that
    const said = revalidated && stripNow && ["refused", "failed"].includes(stripNow.dataset.state ?? "")
      ? { words: stripNow.textContent ?? "", state: stripNow.dataset.state as "refused" | "failed", focus: stripNow.ownerDocument?.activeElement === stripNow }
      : null;
    if (stripNow) stripNow.dataset.state = ""; // a new answer: the strip is amber again unless it shows a kept move (below)
    if (kept) {
      kept.setAttribute("aria-pressed", "false");
      if (kept.parentElement) {
        kept.parentElement.hidden = true;
        kept.parentElement.dataset.board = "";
      }
      const sheet = kept.ownerDocument?.getElementById("sheet");
      if (sheet) sheet.style.minHeight = sheetHold(0, false);
    }
    this.d.revalidator.untrack(); // until the answer says what is on screen: a show-layout scene or a written edit tracks below
    try {
      if (result.isError) this.d.refuse(this.d.doc, findingWords(envelope) ?? NO_FINDING);
      else if (isRefusedMove(envelope)) this.d.refuse(this.d.doc, findingWords(envelope) ?? "The move was refused and gave no finding.");
      else {
        const scene = sceneOf(envelope);
        const preview = previewOf(envelope);
        if (stripNow && preview?.written) stripNow.dataset.state = "kept";
        this.stepNow = this.d.open(scene, this.d.doc, this.host(), preview, revalidated ? this.stepNow() : null, false, revalidated && this.stepNow.walked?.());
        if (kept && keptShown(envelope, !!this.d.host.runner?.available())) {
          this.held = { envelope, scene, preview, values };
          if (kept.parentElement) kept.parentElement.hidden = false;
          const provable = fingerprintOf(envelope) !== null; // nothing proves a preview with no fingerprint is the layout's: Keep is hidden and the row says why
          if (this.d.keep) this.d.keep.hidden = !provable;
          if (this.d.keepNote) this.d.keepNote.hidden = provable;
        }
        const dry = isObject(envelope) && isObject(envelope.data) && envelope.data.written === false; // a dry run of an undo is not a board as it stands
        if (isObject(envelope) && envelope.op === "show-layout") this.d.revalidator.track(scene.fingerprint);
        // a written edit, undo or redo is the board as it stands: ask on with its fingerprint (the layout's own), so an edit of another reaches the view
        // (a write's fingerprint is the press plan's, never the every-hole view's, so that view is asked nothing)
        else if (!dry && preview?.written !== false && this.args.holes !== "all") this.d.revalidator.track(fingerprintOf(envelope));
        // the History line shows on a board as it stands, never on a preview that nobody has kept (there Keep is the action, and an undo would stale it)
        const history = historyOf(envelope);
        if (history !== null && !dry && !!this.d.host.runner?.available() && preview?.written !== false) {
          // a proof view (every hole) is another view than the press plans: nothing proves the layout is the same, so the line says so
          const listing = this.args.holes === "all";
          const fingerprint = listing ? null : fingerprintOf(envelope);
          this.step = { surface: scene.surface.id, fingerprint, words: historyWords(history), blocked: { undo: blocked(history.undo, fingerprint, listing), redo: blocked(history.redo, fingerprint, listing) } };
        }
      }
    } catch (e) {
      this.d.refuse(this.d.doc, e instanceof Error ? e.message : String(e));
    }
    if (said) this.say(stripNow, said.state, said.words, said.focus);
    this.paintHistory();
    this.d.afterDraw();
  }

  // A re-check of a board with a finding draws nothing new, but its notes are the newest (P1980): after a build the sheet's note goes.
  still(envelope: unknown): void {
    this.d.notes?.show(envelope, () => this.args.project);
  }

  // The words of a revalidation that could not run: shown as any refusal is. The revalidator keeps asking (it dropped the fingerprint itself).
  // Its envelope can offer the build (P1980), which the notes show as a button.
  refusal(words: string, envelope?: unknown): void {
    this.d.notes?.show(envelope, () => this.args.project);
    this.d.refuse(this.d.doc, words);
  }
}

// What connectApp needs of the bridge and of the revalidator: tests pass fakes.
export function connectApp(bridge: AppBridge, drawer: AppDrawer, revalidator: { use(args: Record<string, unknown>): void }): void {
  bridge.onToolInput((args) => {
    revalidator.use(args);
    drawer.use(args);
  });
  bridge.onToolResult((result) => drawer.draw(result, false));
}
