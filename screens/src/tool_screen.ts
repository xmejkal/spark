// One generic screen for every tool the server lists (P1688): its form (OperationForm), its answer (EnvelopeView) and, for a write
// with no preview, its yes card (YesCard). The server's tool list decides each press, and this file holds no list per tool: a read
// (`readOnlyHint`) runs; a write whose `<name>-preview` is listed runs its preview, and Keep runs the write with the same values; any
// other write shows the yes card first. A tool that an App draws (`_meta.ui.resourceUri`) hands its answer to `draw` as well. A
// next step whose `op` is listed opens that tool's screen. `ToolScreen` holds the state, with no DOM; `paintScreen` draws it.
import type { HostBridge } from "./host_bridge";
import { boardOf, follow, paintBoard } from "./board_view";
import { viewOf, type EnvelopeView, type StepView } from "./envelope_view";
import { fingerprintOf, keepValues, refusalLines, STALE_CODES, withRefusal, writeOutcome } from "./keep";
import type { NoReply, ToolResult } from "./mcp_app_bridge";
import { fieldsOf, FormError, valuesOf, type Field, type InputSchema } from "./operation_form";
import { YES_TO_KEY, type OperationRunner, type RunResult } from "./operation_runner";
import { fillsList, LABEL_META, PROJECT_META, SUMMARY_ON_PAGE_META, THING_META, WORKING_ON_PAGE_META, aboutOf, yesCardOf, yesWords, type YesCard } from "./yes_card";
import { copyLine, elFor, lineCard, refusalParts, UNHEARD, wordOf } from "./view_parts";
import { answerRows, titleOf, valueRows, type Row } from "./plain_words";

// The suffix of a preview tool's name: `PREVIEW_SUFFIX` of servers/mcp/spark_mcp/calls.py, which a test keeps in step.
export const PREVIEW_SUFFIX = "-preview";
export { YES_TO_KEY }; // Yes and Keep send the tool's name, an open question its key
// `?dev` in the address asks for the developer's mode (P1732).
export const isDeveloper = (search: string): boolean => new URLSearchParams(search).has("dev");

export interface ListedTool {
  name: string;
  description?: string;
  inputSchema?: InputSchema;
  annotations?: { readOnlyHint?: boolean };
  _meta?: { ui?: { resourceUri?: string }; [key: string]: unknown };
}

export type Press = "read" | "preview" | "yes";

export function pressOf(name: string, tools: readonly ListedTool[]): Press {
  if (tools.find((tool) => tool.name === name)?.annotations?.readOnlyHint === true) return "read";
  return tools.some((tool) => tool.name === name + PREVIEW_SUFFIX) ? "preview" : "yes";
}

// The tools a person picks from: every listed one but a preview, which its write's screen runs.
export const menuOf = (tools: readonly ListedTool[]): string[] =>
  tools.map((tool) => tool.name).filter((name) => !(name.endsWith(PREVIEW_SUFFIX) && tools.some((tool) => tool.name + PREVIEW_SUFFIX === name)));

// form: waiting for the person; busy: a run is out; answer: a run answered (or was refused); preview: a preview answered and Keep may
// run the write; yes: the yes card waits. `outcome` says which press the answer is of: a preview, a read, or a write that Keep or Yes ran.
export type Stage = "form" | "busy" | "answer" | "preview" | "yes";
export type Outcome = "previewed" | "ran" | "written";
export interface ScreenState {
  tool: ListedTool;
  press: Press;
  fields: Field[];
  stage: Stage;
  answer: EnvelopeView | null;
  refusal: string | null;
  card: YesCard | null;
  outcome: Outcome | null;
  naming?: boolean; // busy only with the name for the question: no write runs
  progress?: string | null; // the newest progress note of the run that is out
  partial?: EnvelopeView | null; // what a refused call still answered (a could-not-run envelope that the host sent as an error), for a view that draws it
  silent?: { why: NoReply; says: string | null }; // the last read got no answer: `answer` is what this tool said before for the same values, or null
  go?: boolean; // opened by a press that names the tool (P1732): a yes card it reaches is the person's ask, never a come-back (P1828)
}

// How one tool's answer is drawn (P1689): `paintScreen` is the generic view; a tool with its own page gives a view in `views`. A view only
// paints, and may `load` more after an ok answer: `isCurrent` says whether the screen is still the one that ran (a later open drops it),
// and `redraw` paints the screen again. A view never starts a load from `paint`.
export interface ToolView {
  paint(doc: Document, root: HTMLElement, state: ScreenState, screen: ToolScreen, tools: readonly ListedTool[]): void;
  // A call of this view's tool began, and ended (P1690): told even when the screen has moved on, so a view can keep its running call and its
  // last answer across a switch to another tool and back. `code` is a refusal's own word (`write_running`).
  began?(): void;
  ended?(answer: EnvelopeView | null, refusal: string | null, code: string | null, partial?: EnvelopeView | null): void;
  about?(answer: EnvelopeView): string; // which thing it shows, so that two tools of one thing count as one card
  load?(answer: EnvelopeView, runner: OperationRunner, isCurrent: () => boolean, redraw: () => void): Promise<void>;
  calls?: readonly string[]; // the tools that this view calls by itself, so a card may call them
}

export interface ToolScreenDeps {
  runner: OperationRunner;
  tools: readonly ListedTool[];
  render: (state: ScreenState) => void;
  views?: Readonly<Record<string, ToolView>>; // a tool's own view by its name; any other tool has the generic one
  draw?: (result: ToolResult, values: Record<string, unknown>) => void; // the App's own drawing, for a tool an App draws, with the values it ran with
  mode?: Mode; // what differs between the page's two modes (P1732), chosen once in the entry: the developer's (the default) or the app's own
  clear?: () => void; // a new tool's screen: what the last tool drew goes
  home?: string; // the tool where the journey starts
  fill?: (name: string, given: Record<string, unknown>, part: string | null) => Record<string, unknown> | null; // the values that a tool opens with, or null when the page asks the person something first
  isRefused?: (envelope: unknown) => boolean; // a drawn answer whose own drawing already says why it was refused
  nameWait?: number; // the milliseconds that a question waits for the name of its thing
  refused: string; // the shell's words for a call the host did not pass on
  host?: Partial<Pick<HostBridge, "sendMessage" | "updateContext" | "openLink" | "downloadFile" | "hostCan"
    | "requestDisplayMode" | "hostCapabilities" | "hostContext" | "hostInfo">>; // what a view may tell the chat, and ask of it
}

const KEPT_ANSWERS = 20;

export class ToolScreen {
  state: ScreenState | null = null;
  private values: Record<string, unknown> = {};
  private given: Record<string, unknown> = {}; // the values a step's button opened this screen with (P1738): laid under what the form sends
  typed: Record<string, string | boolean> = {}; // what the person put in the form, for its next drawing: `formOf` fills it
  unfolded = false; // whether the fold with all the tools is open, for its next drawing
  part: string | null = null; // the piece of this screen that a link named (place_link.ts); the next screen has none
  private before = new Map<string, ScreenState>(); // the last ok answers of the reads, by tool and values, for a call that gets no answer
  private epoch = 0; // each open rises it: an answer of an older screen is dropped
  private fingerprint: string | null = null; // the shown preview's `data.fingerprint` (P1696): Keep sends it as `seen`

  constructor(private d: ToolScreenDeps) {
    // an app with no drawing of its own treats no tool as drawn, so every answer keeps its data
    if (!d.draw) this.d = { ...d, tools: d.tools.map((t) => ({ ...t, _meta: { ...t._meta, ui: undefined } })) };
  }

  get runner(): OperationRunner {
    return this.d.runner;
  }

  get refused(): string {
    return this.d.refused;
  }

  get host(): ToolScreenDeps["host"] {
    return this.d.host;
  }

  redraw(): void {
    if (this.state) this.d.render(this.state);
  }

  // The host changed the size: only an app's own view draws for it. A review or a form keeps its buttons, as one may hold a write that runs.
  resized(): void {
    if (this.state && this.hasOwnView(this.state.tool.name)) this.redraw();
  }

  viewFor(name: string): ToolView {
    return this.d.views?.[name] ?? this.mode.fallback;
  }

  get mode(): Mode {
    return this.d.mode ?? DEVELOPER;
  }

  hasOwnView(name: string): boolean {
    return this.d.views?.[name] !== undefined;
  }

  toolbar(doc: Document, words: Record<string, string | undefined>, state: ScreenState, tools: readonly ListedTool[]): HTMLElement {
    return this.mode.toolbar(doc, words, state, this, tools);
  }

  // The values that the shown screen ran with. In a chat, the host may not have said them.
  get sent(): Readonly<Record<string, unknown>> {
    return this.values;
  }

  // The page shows something that is no tool's screen: an answer that still comes, and a view that asks for news, are of the screen before.
  leave(): void {
    this.epoch++;
    this.state = null;
  }

  private tool(name: string): ListedTool | undefined {
    return this.d.tools.find((tool) => tool.name === name);
  }

  // The form's schema: the preview's for a previewed write (it holds no `dry_run`), else the tool's own.
  private schema(): InputSchema {
    const state = this.state!;
    const form = state.press === "preview" ? this.tool(state.tool.name + PREVIEW_SUFFIX) : state.tool;
    return form?.inputSchema ?? {};
  }

  private set(change: Partial<ScreenState>): void {
    this.state = { ...this.state!, ...change };
    this.d.render(this.state);
  }

  // An answer that the host sends: the model ran the tool, and this screen is the card that draws it. No list, so no form.
  show(envelope: unknown, sent: Record<string, unknown> = {}): void {
    const answer = viewOf(envelope, []);
    const name = answer.op.replace(/[^A-Za-z0-9_.-]/g, "_"); // the tool's name of the answer's Operation (`tool_name`)
    const epoch = ++this.epoch;
    this.values = sent;
    this.state = { tool: { name }, press: "read", fields: [], stage: "answer", answer, refusal: null, card: null, outcome: null };
    this.d.render(this.state);
    const view = this.viewFor(name);
    if (answer.status === "ok" && view.load) void view.load(answer, this.d.runner, () => epoch === this.epoch, () => this.d.render(this.state!));
  }

  onWent: (name: string, values: Record<string, unknown>) => void = () => {}; // a press in a chat's card went to another tool's answer

  // A tool's screen. One with nothing to fill in goes on at once: a read runs, a preview is shown, a yes card waits. `go` (P1732: a press
  // that names the tool, such as the home's button) goes on at once also when no required value is left to fill in: `given` has it.
  open(name: string, go = false, asked: Record<string, unknown> = {}, part: string | null = null, typed: Record<string, string | boolean> = {}): void {
    const given = this.d.fill ? this.d.fill(name, asked, part) : asked;
    if (given === null) return;
    this.epoch++;
    this.part = part;
    this.values = {};
    this.typed = typed;
    this.unfolded = false;
    this.fingerprint = null;
    this.given = given;
    this.d.clear?.();
    const tool = this.tool(name);
    if (!tool) {
      this.state = { tool: { name }, press: "yes", fields: [], stage: "answer", answer: null, refusal: this.d.refused, card: null, outcome: null };
      this.d.render(this.state);
      return;
    }
    const press = pressOf(name, this.d.tools);
    this.state = { tool, press, fields: [], stage: "form", answer: null, refusal: null, card: null, outcome: null, go };
    // an argument whose help is the tool's own description shows it once, in the heading
    const fields = fieldsOf(this.schema()).map((field) => (field.label === tool.description ? { ...field, label: "" } : field));
    this.set({ fields });
    if (fields.length === 0 || (go && !fields.some((field) => field.required && String(given[field.name] ?? "").trim() === ""))) void this.submit({});
  }

  private asked(name: string): string {
    return name + " " + JSON.stringify(this.values);
  }

  // The same read once more, with the values it ran with.
  again(): void {
    if (this.state) this.open(this.state.tool.name, true, this.values, null, this.typed);
  }

  // From a shown card to another tool's answer, in the same place: on the page that tool's screen, and in a chat, where there is no list, its
  // answer in this card. The sentence of a refusal, or null.
  async go(name: string, values: Record<string, unknown> = {}): Promise<string | null> {
    const epoch = this.epoch;
    if (this.d.tools.length > 0) {
      const now = this.state;
      if (now?.stage !== "answer" || now.answer?.status !== "ok" || now.press !== "read" || now.tool.name !== name || JSON.stringify(values) !== JSON.stringify(this.given)) return this.open(name, true, values), null;
      const call = this.d.runner.run(name, this.values), heard = call.catch(() => null); // the same screen again, such as after a change of it: it stays until its new answer is there
      await heard;
      if (epoch !== this.epoch) return null;
      this.epoch++;
      this.part = null;
      void this.run(name, "answer", "ran", {}, call); // it draws at once, and then goes on for as long as the screen asks for news
      await heard;
      return null;
    }
    const ran = await this.d.runner.run(name, values);
    if (epoch !== this.epoch) return null; // the chat sent a newer answer
    if (!ran.ok) return ran.finding ?? this.d.refused;
    this.show(ran.structured, values);
    this.onWent(name, values);
    return null;
  }

  // The form's press: what the tool list says of this tool.
  async submit(raw: Record<string, string | boolean>): Promise<void> {
    const state = this.state;
    if (!state || state.stage === "busy") return;
    try {
      this.values = { ...this.given, ...valuesOf(this.schema(), raw) };
    } catch (e) {
      if (!(e instanceof FormError)) throw e;
      return this.set({ stage: "form", refusal: e.message, answer: null });
    }
    if (state.press === "yes") return this.ask(state.tool);
    if (state.press === "preview") return this.run(state.tool.name + PREVIEW_SUFFIX, "preview", "previewed");
    return this.run(state.tool.name, "answer", "ran");
  }

  // The yes card waits. A tool that can name its thing is asked for the name first, with an empty yes, which runs nothing.
  private async ask(tool: ListedTool): Promise<void> {
    const card = yesCardOf(tool, this.values);
    if (tool._meta?.[THING_META] === true) {
      const epoch = this.epoch;
      this.set({ stage: "busy", naming: true, progress: null, answer: null, refusal: null, outcome: null });
      const late = new Promise<null>((done) => setTimeout(() => done(null), this.d.nameWait ?? 3000)); // a slow name must not hold up the question
      const ran = await Promise.race([this.d.runner.run(tool.name, { ...this.values, [YES_TO_KEY]: "" }).catch(() => null), late]);
      if (epoch !== this.epoch) return;
      card.about = aboutOf(ran?.structured);
    }
    this.set({ stage: "yes", naming: false, card, answer: null, refusal: null, outcome: null });
  }

  // Keep on a shown preview, and Yes on the yes card: the write with the values the person saw and, when the preview gave one, its fingerprint as
  // `seen`, so Python keeps nothing when the records changed since (P1696). A refusal for that shows the new preview (`run`). A preview with no
  // fingerprint sends an empty `seen`, which Python refuses: nothing proves the preview is what is on disk.
  async keep(): Promise<void> {
    if (this.state?.stage === "preview") await this.run(this.state.tool.name, "answer", "written", { ...(keepValues({}, this.fingerprint) ?? { seen: "" }), [YES_TO_KEY]: this.state.tool.name });
  }

  // A write the App's drawing made by itself (Keep, Undo, Redo, P1980): its notes and its next steps are the newest, so they stand in place of the shown
  // answer's. The step of this screen's own tool is dropped: it is shown already.
  took(envelope: unknown): void {
    const state = this.state;
    if (!state?.answer) return;
    const project = state.tool._meta?.[PROJECT_META];
    const now = viewOf(envelope, menuOf(this.d.tools), typeof project === "string" ? project : null);
    this.set({ answer: { ...state.answer, notes: now.notes, steps: now.steps.filter((step) => step.op !== state.tool.name) } });
  }

  // The shown preview again with `values` laid over the last press's, so Keep sends them too (P1821: the removal's `reply`).
  async previewWith(values: Record<string, unknown>): Promise<void> {
    if (this.state?.stage !== "preview") return;
    this.values = { ...this.values, ...values };
    await this.run(this.state.tool.name + PREVIEW_SUFFIX, "preview", "previewed");
  }

  // The person's Yes to the open question `key` on the page (P1727): the tool again with the values it ran with and the key, which the server takes
  // as the person's yes for that question in this one call. The key is not kept, so a Look again asks no yes.
  async answer(key: string): Promise<void> {
    if (this.state?.stage === "answer") await this.run(this.state.tool.name, "answer", "ran", { [YES_TO_KEY]: key });
  }

  async yes(): Promise<void> {
    if (this.state?.stage === "yes") await this.run(this.state.tool.name, "answer", "written", { [YES_TO_KEY]: this.state.tool.name });
  }

  cancel(): void {
    if (this.state?.stage === "yes") this.set({ stage: "form", card: null });
  }

  // Open `name` on a call that this page did not send (P1700): after a reload, a run that goes on or has ended. `landing` is that call's
  // result, which `run` awaits in place of the runner, so it is drawn by the code of a press. No landing: the home.
  resume(name: string, landing: Promise<RunResult> | null): void {
    if (landing === null) return this.d.home === undefined ? undefined : this.open(this.d.home);
    this.open(name);
    this.epoch++; // a name that `open` asked for must not put its question over this run
    void this.run(name, "answer", "written", {}, landing);
  }

  private async run(name: string, after: Stage, outcome: Outcome, extra: Record<string, unknown> = {}, call?: Promise<RunResult>, refusal?: readonly string[] | null): Promise<void> {
    const epoch = this.epoch;
    const home = this.state!.tool; // the tool whose screen ran: its view hears the end even when the screen has moved on
    this.viewFor(home.name).began?.();
    this.set({ stage: "busy", naming: false, card: null, progress: null, silent: undefined });
    const sent = JSON.stringify(this.typed);
    let ran: RunResult;
    try {
      const heard = (said: string) => {
        if (epoch === this.epoch && this.state?.stage === "busy") this.set({ progress: said });
      };
      ran = await (call ?? this.d.runner.run(name, { ...this.values, ...extra }, heard));
    } catch {
      ran = { ok: false, refused: true, finding: null }; // a runner that throws is a call that was not passed on: busy always ends
    }
    const stale = epoch !== this.epoch;
    const refused = ran.ok && outcome === "written" ? writeOutcome(ran) : null;
    if (!stale && refused?.kind === "refused" && refused.code !== null && STALE_CODES.includes(refused.code)) {
      return this.run(this.state!.tool.name + PREVIEW_SUFFIX, "preview", "previewed", {}, undefined, refusalLines(ran.structured)); // the records changed: the new preview, under the refusal's strip
    }
    const told = (answer: EnvelopeView | null, refusal: string | null, code: string | null, partial: EnvelopeView | null = null) => {
      this.viewFor(home.name).ended?.(answer, refusal, code, partial);
      if (stale && this.state?.tool.name === home.name) { // the person came back to this tool: its view draws the answer, which a press's yes card must not hide (P1828)
        this.state = { ...this.state, go: false };
        this.d.render(this.state);
      }
    };
    if (!ran.ok) {
      const refusal = ran.finding ?? (outcome === "written" && ran.why === "no answer" ? UNHEARD : this.d.refused);
      const project = home._meta?.[PROJECT_META];
      const partial = ran.structured ? viewOf(ran.structured, menuOf(this.d.tools), typeof project === "string" ? project : null) : null;
      told(null, refusal, ran.code ?? null, partial);
      if (stale) return;
      const silent = this.state!.press === "read" && ran.why ? { why: ran.why, says: ran.finding } : undefined;
      if (silent?.why === "signed out") this.before.clear(); // what this person saw is not for the next one
      const before = silent && this.before.get(this.asked(home.name));
      if (before) return this.set({ ...before, silent }); // a computer that sleeps takes nothing off the screen
      return this.set({ stage: "answer", answer: null, refusal, outcome: null, partial, silent });
    }
    const drawn = !!this.tool(name)?._meta?.ui?.resourceUri;
    const project = home._meta?.[PROJECT_META];
    if (after === "preview") this.fingerprint = fingerprintOf(ran.structured); // read from the raw envelope: a drawn answer's copy has no data
    const view = withRefusal(viewOf(ran.structured, menuOf(this.d.tools), typeof project === "string" ? project : null), refusal ?? null);
    // the App's drawing shows a drawn answer's data and a refused one's words, so the screen keeps them off its findings
    const answer = drawn ? { ...view, data: [], findings: this.d.isRefused?.(ran.structured) ? null : view.findings } : view;
    told(answer, null, null);
    if (stale) return;
    if (outcome === "written" && answer.status === "ok" && JSON.stringify(this.typed) === sent) this.typed = {}; // it went through, and the person wrote nothing since
    if (drawn) this.d.draw!({ structuredContent: ran.structured }, { ...this.values });
    // Keep only on a preview that stands, and never the form's on a preview an App draws: the App's Keep is the one (P1577, P1809)
    this.set({ stage: after === "preview" && (answer.status !== "ok" || drawn) ? "answer" : after, answer, refusal: null, outcome });
    if (answer.status === "ok") {
      if (outcome === "ran") {
        this.before.delete(this.asked(home.name));
        this.before.set(this.asked(home.name), this.state!);
        if (this.before.size > KEPT_ANSWERS) this.before.delete(this.before.keys().next().value!); // the oldest
      }
      const redraw = () => {
        if (epoch === this.epoch && this.state) this.d.render(this.state);
      };
      await this.viewFor(this.state!.tool.name).load?.(answer, this.d.runner, () => epoch === this.epoch, redraw);
    }
  }
}

// The line at the top of an answer (P1688 fix pass): the shell's words of the press it answers (`data-outcome-written`, ...) with the
// answer's own status in `{status}`; null for no answer, and for a drawn answer that only ran ok, whose line says nothing (P1966).
export function outcomeLine(words: Record<string, string | undefined>, state: ScreenState): string | null {
  if (state.answer === null || state.outcome === null) return null;
  if (state.outcome === "ran" && state.answer.status === "ok" && (state.tool?._meta?.ui?.resourceUri || boardOf(state.answer))) return null; // a picture says it
  const done = state.answer.status === "ok" ? wordOf(words, "done", state.outcome) : undefined; // `data-done-written`: an ok answer says it in short words
  if (done !== undefined) return done || null;
  return (wordOf(words, "outcome", state.outcome) ?? "{status}").replace("{status}", wordOf(words, "status", state.answer.status) ?? state.answer.status);
}

// The DOM half, checked in Chrome: the journey's root holds the shell's words as `data-*` (data-run, data-preview, data-continue,
// data-keep, data-yes, data-cancel, data-copy, data-busy, data-tools, data-lines, data-json, data-yes-says, data-effect-*,
// data-outcome-*, data-no-line). Every text goes in by `textContent`, never as markup.
// The bar that every view starts with: the tool menu, so a person can leave a tool's page (P1689: shared with a tool's own view).
// What differs between the two modes (P1732), the one place that says it: the bar, the view of a tool with none of its own, whether a view heads its page with the op's
// name, whether it draws the answer's raw data rows, and whether a step whose op has no view of its own is a button (the generic form) or a line card.
export interface Mode {
  toolbar: ToolBar;
  fallback: ToolView;
  opName: boolean;
  rawRows: boolean;
  viewlessSteps: "button" | "card";
  portOnly: boolean; // a tool's form draws only the port (P1738): the step's values hold the rest
}

export type ToolBar = (doc: Document, words: Record<string, string | undefined>, state: ScreenState, screen: ToolScreen, tools: readonly ListedTool[]) => HTMLElement;

export function toolbarOf(doc: Document, words: Record<string, string | undefined>, state: ScreenState, screen: ToolScreen, tools: readonly ListedTool[]): HTMLElement {
  const pick = doc.createElement("select");
  pick.id = "tool";
  pick.setAttribute("aria-label", words.tools ?? "Tool");
  for (const name of menuOf(tools)) {
    const option = doc.createElement("option");
    option.textContent = name;
    option.value = name;
    option.selected = name === state.tool.name;
    pick.append(option);
  }
  pick.addEventListener("change", () => screen.open(pick.value));
  const label = doc.createElement("label");
  label.textContent = words.tools ?? "Tool";
  const bar = doc.createElement("div");
  bar.className = "toolbar";
  bar.append(label, pick);
  return bar;
}

// `also`: the other tools whose answers are in this place. `one`: it is about one thing, so with `pick` (page_pick.ts) it asks which one and never guesses.
// `more`: a place that is not for every day, which stands in the fold "More". `all`: what its tool is asked with when nothing is picked, for a tool that shows all of them only when it is asked to.
export interface Place { label: string; tool: string; also?: readonly string[]; one?: boolean; more?: boolean; all?: Readonly<Record<string, unknown>> }
export const placeOf = (places: readonly Place[] | undefined, tool: string): Place | undefined => 
  places?.find((place) => place.tool === tool) ?? places?.find((place) => place.also?.includes(tool));

// The bar of an app that names its places: a button for each, in the person's words, and a fold with the whole tool list: "All tools", or "More" when
// it holds places too. The open place always stands outside the fold, so that the person sees where they are.
export const placesBar = (places: readonly Place[]): ToolBar => (doc, words, state, screen, tools) => {
  const el = elFor(doc);
  const bar = el("nav", undefined, "toolbar places"), rest = el("details"), here = placeOf(places, state.tool.name);
  rest.append(el("summary", places.some((place) => place.more) ? words.more ?? "More" : words.allTools ?? "All tools"));
  for (const place of places) {
    const button = el("button", place.label);
    button.type = "button";
    if (place === here) button.setAttribute("aria-current", "page");
    button.addEventListener("click", () => screen.open(place.tool, true));
    (place.more && place !== here ? rest : bar).append(button);
  }
  rest.open = screen.unfolded;
  rest.addEventListener("toggle", () => (screen.unfolded = rest.open));
  rest.append(toolbarOf(doc, words, state, screen, tools));
  bar.append(rest);
  return bar;
};

// What a page says when a read got no answer, such as from a computer that sleeps: in place of a form that a person did not ask for, or over what
// stood there before. With `news` it is an alert, so a screen reader says it once and not at each redraw.
export function silentNote(doc: Document, words: Record<string, string | undefined>, state: ScreenState, screen: ToolScreen, news: boolean): HTMLElement {
  const el = elFor(doc);
  const note = el("div");
  if (news) note.setAttribute("role", "alert");
  const says = state.silent?.says;
  if (state.silent?.why === "signed out") {
    note.append(el("p", says ?? screen.refused, "outcome could-not-run"));
    return note;
  }
  const again = el("button", words.tryAgain ?? "Try again");
  again.type = "button";
  again.addEventListener("click", () => screen.again());
  note.append(el("p", [says ?? words.silent ?? "No answer came. The app's computer can be asleep. If this stays, open the page again.",
    state.answer ? words.silentBefore ?? "Below is what stood here before." : ""].filter(Boolean).join(" "), "outcome could-not-run"), again);
  return note;
}

// The form of a screen's fields (P1688, shared by the views with their own call, P1692): a label and an input for each field, `initial` in them, and one
// submit button with `goText`; `send` gets what the person put in each field. `initial` hears each change, so the next drawing with it keeps what was typed.
export function formOf(doc: Document, words: Record<string, string | undefined>, fields: readonly Field[], goText: string, send: (raw: Record<string, string | boolean>) => void,
  initial: Record<string, string | boolean> = {}, disabled = false): HTMLFormElement {
  const el = <K extends keyof HTMLElementTagNameMap>(tag: K, text?: string, cls?: string): HTMLElementTagNameMap[K] => {
    const made = doc.createElement(tag);
    if (text !== undefined) made.textContent = text;
    if (cls) made.className = cls;
    return made;
  };
  const form = el("form");
  const inputs = new Map<string, HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>();
  for (const field of fields) {
    const id = "field-" + field.name;
    const hint = field.kind === "lines" ? [field.item, words.lines].filter(Boolean).join(", ") : field.kind === "json" ? field.item ?? words.json ?? "" : "";
    const label = el("label", field.label);
    if (hint) label.append(el("span", (field.label ? " — " : "") + hint, "hint")); // P1807: the help is one muted, smaller line; no dash with no label
    if (field.required) label.append(" *");
    label.htmlFor = id;
    let input: HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;
    if (field.kind === "select") {
      input = el("select");
      for (const option of field.required ? field.options : ["", ...field.options]) {
        const made = el("option", option);
        made.value = option;
        input.append(made);
      }
    } else if (field.kind === "lines" || field.kind === "json" || field.kind === "long") {
      input = el("textarea");
      input.rows = field.kind === "lines" ? 3 : field.kind === "json" ? 6 : 10;
    } else {
      input = el("input");
      input.type = field.kind === "checkbox" ? "checkbox" : field.kind === "number" ? "number" : "text";
    }
    input.id = id;
    input.name = field.name;
    const was = initial[field.name];
    if (field.kind === "checkbox") (input as HTMLInputElement).checked = was === true;
    else if (typeof was === "string") input.value = was;
    input.addEventListener("input", () => void (initial[field.name] = field.kind === "checkbox" ? (input as HTMLInputElement).checked : input.value));
    inputs.set(field.name, input);
    const row = el("div", undefined, "field " + field.kind);
    row.append(label, input);
    form.append(row);
  }
  const go = el("button", goText);
  go.type = "submit";
  go.disabled = disabled;
  form.append(go);
  form.addEventListener("submit", (event?: Event) => {
    event?.preventDefault();
    const raw: Record<string, string | boolean> = {};
    for (const field of fields) {
      const input = inputs.get(field.name);
      if (input) raw[field.name] = field.kind === "checkbox" ? (input as HTMLInputElement).checked : input.value;
    }
    send(raw);
  });
  return form;
}

/** An answer's values in words, a row for each. */
export function answerList(el: ReturnType<typeof elFor>, rows: readonly Row[]): HTMLElement {
  const list = el("ul", undefined, "rows");
  for (const row of rows) {
    const item = el("li");
    item.append(el("span", row.label, "row-label"));
    if (row.list) {
      const inner = el("ul", undefined, "row-list");
      for (const one of row.list) inner.append(el("li", one));
      item.append(inner);
    } else item.append(el("span", row.text ?? "", "row-text"));
    list.append(item);
  }
  return list;
}

export function paintScreen(doc: Document, root: HTMLElement, state: ScreenState, screen: ToolScreen, tools: readonly ListedTool[], stepsClass = "steps"): void {
  const words = root.dataset;
  const el = <K extends keyof HTMLElementTagNameMap>(tag: K, text?: string, cls?: string): HTMLElementTagNameMap[K] => {
    const made = doc.createElement(tag);
    if (text !== undefined) made.textContent = text;
    if (cls) made.className = cls;
    return made;
  };
  root.replaceChildren();
  root.dataset.state = stateWord(state); // the look draws the state: a strip, a word and its color
  const bar = screen.toolbar(doc, words, state, tools);
  root.append(bar);
  if (screen.mode.opName) root.append(el("h2", titleOf(state.tool)), el("p", state.tool.description ?? "", "description")); // the id stays under Details
  else {
    // P1798: the maker's heading and sentence, for a tool that sends both
    const label = state.tool._meta?.[LABEL_META];
    const sentence = state.tool._meta?.[SUMMARY_ON_PAGE_META];
    if (typeof label === "string" && label && typeof sentence === "string" && sentence) root.append(el("h2", label), el("p", sentence, "page-sentence"));
  }
  const outcome = outcomeLine(words, state);
  // P1809: a refused Keep's strip is the top of the new preview, keyed on the answer so a view that passes no outcome still shows it; it takes the place of the
  // outcome line's "ok", but a new preview with problems keeps its own red line beside it
  const refusedKeep = state.answer?.refused ?? null;
  if (refusedKeep) root.append(...refusalParts(el, refusedKeep));
  if (outcome !== null && !(refusedKeep && state.answer?.status === "ok")) {
    const line = el("p", outcome, "outcome " + (state.answer?.status ?? ""));
    line.setAttribute("role", "status");
    root.append(line);
  }

  const form = formOf(doc, words, state.fields, state.press === "read" ? words.run ?? "Run" : state.press === "preview" ? words.preview ?? "Preview" : words.continue ?? "Continue", (raw) => void screen.submit(raw), screen.typed);
  const folded = state.stage === "answer" && state.outcome === "written" && state.answer?.status === "ok" && state.fields.length > 0; // the answer first, the form under it
  if (!folded && state.stage !== "yes" && (state.fields.length > 0 || state.stage === "form")) root.append(form); // the yes card shows the values

  if (state.stage === "busy") {
    // P2146: a tool that says what runs draws it with the sliding bar (activity, no measure of progress); any other keeps the bare line
    const working = state.naming ? "…" : state.tool._meta?.[WORKING_ON_PAGE_META]; // the wait for a question runs nothing yet
    const named = typeof working === "string" && working !== "";
    root.append(el("p", named ? working : words.busy ?? "Running…", "status"));
    if (named) root.append(el("div", undefined, "bar"));
    if (state.progress) {
      const note = el("p", state.progress, "progress");
      note.setAttribute("role", "status");
      root.append(note);
    }
  }
  if (state.refusal !== null) root.append(el("p", state.refusal, "refusal"));
  if (state.card !== null) {
    const card = el("div", undefined, "yes-card");
    card.setAttribute("role", "group");
    const values = state.card.values ? (JSON.parse(state.card.values) as Record<string, unknown>) : {};
    const rows = valueRows(state.fields, values);
    if (state.card.about) card.append(el("p", state.card.about, "yes-about"));
    if (rows.length > 0) card.append(answerList(el, rows));
    card.append(el("p", yesWords(words, state.card), "yes-says"));
    const fills = fillsList(doc, words, state.card);
    if (fills !== null) card.append(fills);
    const yes = el("button", words.yes ?? "Yes", "main"); // shortcut: the shell's one word for every tool; an Operation's own verb is the next step
    yes.addEventListener("click", () => void screen.yes());
    const cancel = el("button", words.cancel ?? "Cancel", "quiet");
    cancel.addEventListener("click", () => screen.cancel());
    const buttons = el("div", undefined, "buttons");
    buttons.append(yes, cancel);
    card.append(buttons);
    root.append(card);
  }
  const answer = state.answer;
  if (answer !== null) {
    if (answer.findings) root.append(el("p", answer.findings, "findings"));
    if (answer.notes.length > 0) {
      const notes = el("ul", undefined, "notes");
      for (const note of answer.notes) notes.append(el("li", note));
      root.append(notes);
    }
    if (state.stage === "preview") {
      const keep = el("button", words.keep ?? "Keep");
      keep.className = "keep";
      keep.addEventListener("click", () => void screen.keep());
      root.append(keep);
    }
    stepsList(answer.steps);
    const board = boardOf(answer);
    if (board) root.append(paintBoard(doc, answer, board, (tool, values) => screen.go(tool, values))); // a board stands in place of its raw rows
    else if (answer.data.length > 0) {
      root.append(answerList(el, answerRows(answer.data)));
      const details = el("details", undefined, "details");
      const raw = el("code", JSON.stringify(Object.fromEntries(answer.data.map((row) => [row.key, row.value])), null, 2), "raw");
      details.append(el("summary", words.details ?? "Details"), el("p", state.tool.name, "tool-id"), raw); // for whoever needs the exact answer
      root.append(details);
    }
  } else if (state.refusal !== null && state.partial) stepsList(state.partial.steps); // P1980: a refused read still offers its next step, as a button
  if (folded) {
    const again = el("details", undefined, "again");
    again.append(el("summary", words.again ?? "Again"), form);
    root.append(again);
  }
  function stepsList(list: readonly StepView[]): void {
    const steps = el("ul", undefined, stepsClass);
    for (const step of list) {
      const item = el("li");
      if (screen.mode.viewlessSteps === "card" && step.button && !screen.hasOwnView(step.op)) item.append(lineCard(elFor(doc), words, step)); // A4 of P1732: a step with no view of its own is a line card
      else if (step.button) {
        const open = el("button", step.label);
        open.addEventListener("click", () => screen.open(step.op, true, step.values));
        item.append(open);
      } else if (step.line !== null) {
        const line = step.line;
        item.append(el("span", step.why), ...copyLine(el, words, line)); // P1758: one Copy, which says what happened
      } else item.append(el("span", step.why), el("span", words.noLine ?? "", "no-line"));
      steps.append(item);
    }
    if (list.length > 0) root.append(steps);
  }
}

// The card's state in one word, for the look: what the person waits on, sees or must do.
export function stateWord(state: ScreenState): "form" | "asks" | "working" | "done" | "failed" {
  if (state.stage === "yes") return "asks";
  if (state.stage === "busy") return "working";
  if (state.refusal !== null || (state.answer !== null && state.answer.status !== "ok")) return "failed";
  return state.answer !== null ? "done" : "form";
}

export function developerLink(doc: Document, label: string): HTMLAnchorElement {
  const link = elFor(doc)("a", label, "home-dev");
  link.setAttribute("href", "?dev");
  return link;
}

// The view of a tool with none of its own: the generic screen, and a board goes on being followed. An app that shows glances and
// reviews takes WIDGETS of widget_views.ts as its fallback instead, so an app without them bundles neither (swap 58).
export const GENERIC: ToolView = {
  paint: paintScreen,
  async load(answer, runner, isCurrent, redraw) { // a board goes on being followed; the press that drew it is over
    const tool = boardOf(answer) ? answer.op.replace(/[^A-Za-z0-9_.-]/g, "_") : ""; // the tool's name of the answer's Operation (`tool_name`)
    if (tool) void follow(tool, answer, runner, isCurrent, redraw);
  },
};
export const DEVELOPER: Mode = { toolbar: toolbarOf, fallback: GENERIC, opName: true, rawRows: true, viewlessSteps: "button", portOnly: false };

