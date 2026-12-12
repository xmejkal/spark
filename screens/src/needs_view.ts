// The needs page (P1689): `needs` drawn with its candidates, their pictures, the cost line and a pick. It is the view of the `needs` tool
// in a ToolScreen (tool_screen.ts `ToolView`); the screen runs `needs`, and this view loads the rest after an ok answer: `match` page by
// page (by Python's own `truncated`), then `tally`, then the picture of each picked part. It holds no sentence of its own: every fact and
// every word is Python's (a note, a finding, a candidate's `why`), and the labels are the shell's `data-*`. "Pick this" runs the `pick`
// tool on a second screen from the same factory, `pickFlow`: its preview, then Keep. This file's state has no DOM.
import { findingWords } from "./envelope";
import { viewOf } from "./envelope_view";
import type { EnvelopeView } from "./envelope_view";
import type { OperationRunner } from "./operation_runner";
import { PartPictures, slotText, type Picture } from "./part_pictures";
import { type ListedTool, type ScreenState, type ToolScreen, type ToolView } from "./tool_screen";
import { copyLine, loadPages, questionBox, refusalParts, rowsOf, text } from "./view_parts";

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);

export { slotText, type Picture };

export interface Need {
  id: string;
  does?: string;
  what?: string;
  condition?: string | null;
  mark?: string | null;
  pick?: Array<Record<string, string>> | null;
  aside?: boolean | null;
}
// A part offered for a need (match's `candidates`). `owned` and `free` are numbers or the words "many" and "unknown".
export interface Candidate {
  id: string | null;
  entry: string | null;
  label?: string;
  in?: string;
  owned?: number | string;
  free?: number | string;
  held_by?: string[];
  held_here?: number;
  picked_for?: string[] | null;
  to_get?: boolean;
  why?: string[];
  limits?: string[];
}
// The tally's data (P1731): Python's two halves of the cost line, its gloss and the needs sentence, and the two numbers of the meter.
export interface Tally {
  picksLine: string;
  workLine: string;
  gloss: string[];
  needsLine: string;
  needs: number;
  needsPicked: number;
  toGetLine: string; // P1900: Python's line that names each part to get, "" with none
}
// The key a candidate is asked for and picked by: its record's id, or a drawer entry's key.
export const keyOf = (c: Candidate): string => c.id ?? c.entry ?? "";
// The part a need picks: the value of the first key of its first pick, null for none.
export const pickedOf = (need: Need): string | null => (need.pick?.length ? Object.values(need.pick[0])[0] ?? null : null);
// Whether the stored rows are drawn (B3): not when the screen's answer is a refusal or a status that is not ok (its own findings are drawn then).
export const showsRows = (state: ScreenState): boolean => state.refusal === null && (state.answer === null || state.answer.status === "ok");
// The words of a need's pick: the label Python gives its candidate, else the part's key.
export const pickLabel = (need: Need, candidates: Candidate[] | undefined): string | null => {
  const key = pickedOf(need);
  return key === null ? null : (candidates ?? []).find((c) => keyOf(c) === key)?.label ?? key;
};
// The "{free} of {owned} free" pill is Python's two numbers; with "many", "unknown" or an owned of 0 (the "To get" pill says it) there is none.
export const freePill = (c: Candidate): { free: number; owned: number } | null =>
  typeof c.free === "number" && typeof c.owned === "number" && c.owned > 0 ? { free: c.free, owned: c.owned } : null;

export class NeedsView implements ToolView {
  needs: Need[] = [];
  candidates = new Map<string, Candidate[]>(); // by the need's id, as match says it
  matchFindings = new Map<string, string>(); // match's problems by their subject: a need that match left out
  tally: Tally | null = null;
  notes: string[] = [];
  pasteLine = ""; // the line to paste in Claude Code, as `needs` says it (P1257), or ""
  findings: string[] = [];
  selected: string | null = null; // a need's id; both stay when the page loads again
  chosen: string | null = null; // a candidate's key
  kept: { need: string; says: string } | null = null; // a written pick's own words, Python's "Kept: ...", shown on its row until the next pick or selection
  private parts = new PartPictures();
  pickFlow: ToolScreen | null = null;
  private loads = 0; // the number of the latest load
  private loading = false; // that latest load is still out
  private runner: OperationRunner | null = null;
  private redraw: () => void = () => {};
  private isCurrent: () => boolean = () => true; // the load's own: a picture of an older screen writes nothing
  private cardShown = false; // the pick preview was on the last paint
  private refocus: string | null = null; // the control to focus on the next paint: after Not now, the card's Pick this
  ownedCount = "1"; // P1900: the question box's How many, as typed; 1 when a preview opens
  ownedFew = false; // P1900: I have it was pressed with no count of 1 or more
  private boxShown = false; // the question box was on the last paint: its How many is focused when it first shows

  // `screenFor` is the journey's own factory of a ToolScreen (app.ts): pickFlow is made by it.
  constructor(private screenFor: (render: () => void) => ToolScreen) {}

  // True while a call of this view or of pickFlow runs: every button is disabled.
  get pictures(): Map<string, Picture> {
    return this.parts.pictures;
  }

  get busy(): boolean {
    return this.loading || this.pickFlow?.state?.stage === "busy";
  }

  async load(answer: EnvelopeView, runner: OperationRunner, isCurrent: () => boolean, redraw: () => void): Promise<void> {
    this.runner = runner;
    this.redraw = redraw;
    const rows = answer.data.find((row) => row.key === "needs")?.value;
    this.needs = Array.isArray(rows) ? (rows.filter(isObj) as unknown as Need[]) : [];
    this.notes = answer.notes;
    const line = answer.data.find((row) => row.key === "paste_line")?.value;
    this.pasteLine = typeof line === "string" ? line : "";
    this.findings = answer.findings === null ? [] : [answer.findings];
    this.candidates = new Map();
    this.matchFindings = new Map();
    this.tally = null;
    this.isCurrent = isCurrent;
    const mine = ++this.loads;
    this.loading = false;
    if (this.needs.length === 0) return redraw();
    this.loading = true;
    redraw();
    try {
      await this.loadAll(runner, isCurrent, redraw);
    } finally {
      if (mine === this.loads) this.loading = false; // a load ends its own flag, current or not, and never a newer load's
    }
    redraw();
    for (const need of this.needs) {
      const part = pickedOf(need);
      if (part !== null && isCurrent()) await this.picture(part);
    }
  }

  private async loadAll(runner: OperationRunner, isCurrent: () => boolean, redraw: () => void): Promise<void> {
    if (!(await this.loadMatches(runner, isCurrent, redraw))) return;
    const ran = await runner.run("tally", {});
    if (!isCurrent()) return;
    // a could-not-run tally (a cost spark cannot count) still holds the picks and the work half's words in its data (P1731); a refused one has none
    const view = viewOf(ran.structured, []);
    const value = (key: string) => view.data.find((row) => row.key === key)?.value;
    const [picksLine, workLine, gloss, needsLine, needs, picked] = ["picks_line", "work_line", "gloss", "needs_line", "needs", "needs_picked"].map(value);
    if (typeof picksLine === "string" && typeof workLine === "string" && Array.isArray(gloss) && gloss.every((g) => typeof g === "string") && typeof needsLine === "string"
      && typeof needs === "number" && typeof picked === "number") this.tally = { picksLine, workLine, gloss: gloss as string[], needsLine, needs, needsPicked: picked, toGetLine: text(value("to_get_line")) };
  }

  // match, page by page from 0 (`loadPages`, view_parts.ts). False when the load must stop (a failed page, or a screen that is no longer the current one).
  private loadMatches(runner: OperationRunner, isCurrent: () => boolean, redraw: () => void): Promise<boolean> {
    const fail = (ran: { finding: string | null }) => {
      if (ran.finding !== null) this.findings.push(ran.finding);
      redraw(); // the candidates loaded so far stay
    };
    return loadPages(runner, "match", {}, isCurrent, (page, structured) => {
      const matched = page.data.find((row) => row.key === "needs")?.value;
      for (const item of Array.isArray(matched) ? matched.filter(isObj) : []) {
        if (typeof item.need === "string") this.candidates.set(item.need, Array.isArray(item.candidates) ? (item.candidates as Candidate[]) : []);
      }
      for (const key of ["problems", "unchecked"]) {
        for (const item of Array.isArray(structured[key]) ? (structured[key] as unknown[]) : []) {
          const words = findingWords({ problems: [item] });
          if (words === null) continue;
          const subject = isObj(item) && typeof item.subject === "string" ? item.subject : null;
          if (subject !== null && this.needs.some((need) => need.id === subject)) this.matchFindings.set(subject, [this.matchFindings.get(subject), words].filter(Boolean).join("\n"));
          else this.findings.push(words);
        }
      }
      redraw();
    }, fail);
  }

  select(need: string): void {
    this.selected = need;
    this.chosen = null;
    this.kept = null;
    this.redraw();
  }

  // The candidate the person points at: its picture is asked for, once per part.
  async choose(key: string): Promise<void> {
    if (!this.isCurrent()) return;
    this.chosen = key;
    this.redraw();
    await this.picture(key);
  }

  // "Pick this": the chosen candidate for the selected need goes to pick's preview on pickFlow. Nothing happens while a call runs.
  async pickThis(): Promise<void> {
    if (this.busy || this.selected === null || this.chosen === null) return;
    [this.ownedCount, this.ownedFew] = ["1", false];
    this.kept = null;
    this.pickFlow ??= this.screenFor(() => this.redraw());
    this.pickFlow.open("pick");
    await this.pickFlow.submit({ project_and_picks: `${this.selected}=${this.chosen}` });
  }

  // "Keep this pick": pick runs with the preview's values. A written pick opens `needs` once more (the selection stays, the tally is asked
  // again); a refused one stays on the screen with Python's findings.
  async keep(screen: ToolScreen): Promise<void> {
    const flow = this.pickFlow;
    if (flow === null) return;
    await flow.keep();
    if (flow.state?.outcome === "written" && flow.state.answer?.status === "ok") {
      const row = rowsOf(flow.state.answer, "picks").find((r) => r.need === this.selected); // Python's kept words (P1731); load() leaves them, so the reload shows them
      this.kept = row && text(row.says) ? { need: this.selected as string, says: text(row.says) } : null;
      this.pickFlow = null;
      screen.open("needs");
    }
  }

  // "I have this part now" on a card to get (P1900): the card is chosen and its pick preview opens, which asks how many you own.
  async haveThisPartNow(key: string): Promise<void> {
    if (this.busy) return;
    this.chosen = key;
    void this.picture(key);
    await this.pickThis();
  }

  // "I have it" in the question box (P1900): the shown preview again with `owned`, so its Keep writes the drawer entry and the hold. A count that is
  // not 1 or more sends nothing and says so under the field.
  async haveIt(): Promise<void> {
    const count = Number(this.ownedCount);
    this.ownedFew = this.ownedCount.trim() === "" || !Number.isInteger(count) || count < 1;
    if (this.ownedFew) return this.redraw();
    await this.pickFlow?.previewWith({ owned: count });
  }

  // "Not now": the preview goes, and a late answer of it is dropped (the screen's epoch rises).
  notNow(): void {
    this.pickFlow?.open("pick");
  }

  // The picture of one part, asked for once (a second call, a chosen card again, asks nothing).
  picture(key: string): Promise<void> {
    return this.parts.ask(key, this.runner, () => this.isCurrent(), () => this.redraw());
  }

  // The DOM half, checked in Chrome and by shell.test.ts for its labels: the shell's `data-needs-*` words are on the journey's root. Every
  // text goes in by `textContent`; a picture goes in only through parseSvg. A control keeps its focus across a redraw by its `data-focus`.
  paint(doc: Document, root: HTMLElement, state: ScreenState, screen: ToolScreen, tools: readonly ListedTool[]): void {
    const words = root.dataset;
    const label = (key: string, fill: Record<string, string | number> = {}): string =>
      Object.entries(fill).reduce((text, [name, value]) => text.split(`{${name}}`).join(String(value)), words[key] ?? "");
    const el = <K extends keyof HTMLElementTagNameMap>(tag: K, text?: string, cls?: string): HTMLElementTagNameMap[K] => {
      const made = doc.createElement(tag);
      if (text !== undefined) made.textContent = text;
      if (cls) made.className = cls;
      return made;
    };
    const focus = this.refocus ?? (doc.activeElement as HTMLElement | null)?.dataset?.focus ?? null; // P1731: not `kept`, which is a written pick's line
    this.refocus = null;
    const busy = this.busy;
    const button = (text: string, focus: string, onClick: () => void, cls?: string): HTMLButtonElement => {
      const made = el("button", text, cls);
      made.type = "button";
      made.dataset.focus = focus;
      made.disabled = busy;
      made.addEventListener("click", onClick);
      return made;
    };
    const slot = (key: string | null): HTMLElement => this.parts.slot(doc, key, label);
    const pill = (text: string, tone = "out") => el("span", text, "pill " + tone);

    root.replaceChildren();
    root.append(screen.toolbar(doc, words, state, tools));
    if (screen.mode.opName) root.append(el("h2", state.tool.name));
    if (state.refusal !== null) root.append(el("p", state.refusal, "refusal"));
    const rows = showsRows(state);
    // a refused or not-ok answer is drawn from its own notes and findings, never from the rows of an older load
    const [notes, findings] = rows ? [this.notes, this.findings] : [state.answer?.notes ?? [], state.answer?.findings ? [state.answer.findings] : []];
    if (notes.length > 0 && this.needs.length === 0) {
      for (const note of notes) root.append(el("p", note, "note")); // P1854: a screen with no need holds a sentence, not a list of one bullet
    } else if (notes.length > 0) {
      const list = el("ul", undefined, "notes");
      for (const note of notes) list.append(el("li", note));
      root.append(list);
    }
    if (rows && this.pasteLine !== "") { // P1257: the line the note points at
      const line = el("p", undefined, "paste-line");
      line.append(...copyLine(el, words, this.pasteLine));
      root.append(line);
    }
    for (const found of findings) root.append(el("p", found, "findings"));
    if (rows) {
      if (state.stage === "busy" && this.needs.length === 0) root.append(el("p", words.busy ?? "", "status"));
      if (this.needs.length > 0 && (this.tally !== null || this.loading)) { // the box is never drawn around no text (P1731)
        const box = el("div", undefined, "tally-box"); // its space is kept while the tally loads, so nothing jumps
        if (this.tally !== null) {
          const meter = el("div", undefined, "meter");
          meter.setAttribute("role", "img");
          meter.setAttribute("aria-label", this.tally.needsLine);
          for (let i = 0; i < this.tally.needs; i++) meter.append(el("span", undefined, i < this.tally.needsPicked ? "bar on" : "bar"));
          const fold = el("details", undefined, "work-fold"); // closed: what the steps cost Claude to make
          fold.append(el("summary", label("needsWorkFold")), el("p", this.tally.workLine, "tally-work"));
          for (const gloss of this.tally.gloss) fold.append(el("p", gloss, "gloss"));
          box.append(el("p", this.tally.picksLine, "tally"), meter, fold);
          if (this.tally.toGetLine) { // P1900; P1901: the shopping list, to print, beside the line that names the parts
            box.append(el("p", this.tally.toGetLine, "tally-to-get"), button(label("needsShopping"), "shopping", () => screen.open("shopping-list", true), "needs-shopping"));
          }
        } else {
          const wait = el("p", label("needsBusy"), "status");
          wait.setAttribute("role", "status");
          box.append(wait);
        }
        root.append(box);
      }
    }

    const list = el("ul", undefined, "needs");
    for (const need of this.needs) {
      const item = el("li");
      const row = button("", "need:" + need.id, () => this.select(need.id), "need");
      for (const [field, text] of [["id", need.id], ["does", need.does], ["what", need.what], ["condition", need.condition]] as const) {
        if (text) row.append(el("span", text, "need-" + field)); // Python's own fields, each in its own element, with no punctuation between
      }
      row.setAttribute("aria-pressed", String(this.selected === need.id));
      item.append(row);
      if (need.aside) item.append(pill(label("needsAside")));
      const part = pickedOf(need);
      if (part !== null) item.append(pill(pickLabel(need, this.candidates.get(need.id)) ?? part, "dark"), slot(part));
      if (this.kept?.need === need.id) {
        const line = el("p", this.kept.says, "needs-kept");
        line.setAttribute("role", "status");
        item.append(line);
      }
      const why = this.matchFindings.get(need.id);
      if (why) item.append(el("p", why, "findings"));
      list.append(item);
    }
    if (rows && this.needs.length > 0) root.append(list);

    const shown = !rows || this.selected === null ? null : this.candidates.get(this.selected);
    if (shown !== undefined && shown !== null) {
      if (shown.length === 0) root.append(el("p", label("needsNoCandidates"), "no-candidates"));
      const cards = el("div", undefined, "cards");
      for (const c of shown) {
        const key = keyOf(c);
        const card = el("div", undefined, "card" + (this.chosen === key ? " chosen" : ""));
        const pick = button("", "choose:" + key, () => void this.choose(key), "choose");
        pick.setAttribute("aria-pressed", String(this.chosen === key));
        pick.append(slot(this.pictures.has(key) ? key : null), el("span", c.label ?? key, "label"));
        const pills = el("div", undefined, "pills");
        if (c.in) pills.append(pill(words["needsIn" + c.in.charAt(0).toUpperCase() + c.in.slice(1)] ?? c.in, c.in === "shelf" ? "dark" : "out"));
        const free = freePill(c);
        if (free !== null) pills.append(pill(label("needsFree", free), "out"));
        if (c.held_here) pills.append(pill(label("needsHeldHere", { n: c.held_here }), "out"));
        if (c.to_get) pills.append(pill(label("needsToGet"), "red"));
        if (c.held_by?.length) pills.append(pill(label("needsHeldBy", { x: c.held_by.join(", ") }), "red"));
        if (c.picked_for?.length) pills.append(pill(label("needsPickedFor", { x: c.picked_for.join(", ") }), "grn"));
        card.append(pick, pills);
        if (screen.mode.opName) for (const why of c.why ?? []) card.append(el("p", why, "why")); // P1854: the match reasons are no words for a person
        for (const limit of c.limits ?? []) card.append(el("p", limit, "limit"));
        // P1900: on the card this need keeps to get; a part another need picks would be picked for this one
        if (c.to_get && this.selected !== null && c.picked_for?.includes(this.selected)) card.append(button(label("needsOwnedNow"), "owned-now:" + key, () => void this.haveThisPartNow(key), "owned-now"));
        if (this.chosen === key) card.append(button(label("needsPickThis"), "pick", () => void this.pickThis(), "pick-this"));
        cards.append(card);
      }
      root.append(cards);
    }

    const flow = this.pickFlow?.state ?? null;
    const flowAnswer = flow !== null && flow.stage !== "form" ? flow.answer : null;
    const showCard = flow !== null && flowAnswer !== null;
    let count: HTMLInputElement | null = null; // the question box's How many, when it shows
    if (flow !== null && flowAnswer !== null) {
      const card = el("div", undefined, "yes-card");
      card.setAttribute("role", "group");
      const need = this.needs.find((n) => n.id === this.selected);
      const before = need ? pickedOf(need) : null;
      const sides = el("div", undefined, "sides");
      sides.append(el("span", label("needsNow")), slot(before), el("span", label("needsAfter")), slot(this.chosen));
      if (flowAnswer.refused) card.append(...refusalParts(el, flowAnswer.refused)); // P1696, P1809: a Keep refused as changed since the preview, first in the card
      card.append(sides);
      if (flowAnswer.findings) card.append(el("p", flowAnswer.findings, "findings"));
      const notes = el("ul", undefined, "notes");
      for (const note of flowAnswer.notes) notes.append(el("li", note));
      card.append(notes);
      const reserved = flowAnswer.data.find((row) => row.key === "reserved")?.value;
      for (const r of Array.isArray(reserved) ? reserved : []) {
        const used = isObj(r) && Array.isArray(r.used_in) ? r.used_in.map(String) : [];
        if (used.length > 0) card.append(el("p", label("needsUsedIn", { x: used.join(", ") }), "used-in"));
      }
      const asked = flow.stage === "preview" ? rowsOf(flowAnswer, "picks").find((r) => r.need === this.selected && isObj(r.owned_question))?.owned_question as Obj | undefined : undefined;
      if (asked) { // P1900: the question's two answers stand in for Keep, so one press says one thing
        count = el("input", undefined, "owned-count");
        [count.type, count.min, count.value, count.dataset.focus] = ["number", "1", this.ownedCount, "owned-count"];
        const typed = count;
        typed.addEventListener("input", () => void (this.ownedCount = typed.value));
        const field = el("label", label("needsOwnedCount"), "owned-field");
        field.append(count);
        card.append(questionBox(el, text(asked.sentence), field, button(label("needsOwnedYes"), "owned-yes", () => void this.haveIt()),
          button(label("needsOwnedNo"), "owned-no", () => void this.keep(screen)), ...(this.ownedFew ? [el("p", label("needsOwnedFew"), "owned-few")] : [])));
      } else if (flow.stage === "preview") card.append(button(label("needsKeep"), "keep", () => void this.keep(screen), "keep"));
      card.append(button(label("needsNotNow"), "notnow", () => {
        this.refocus = "pick";
        this.notNow();
      }));
      root.append(card);
    }
    if (focus !== null) root.querySelector<HTMLElement>(`[data-focus="${CSS.escape(focus)}"]`)?.focus();
    // F3: when the pick preview first shows, scroll it into view and move the focus to it
    const fresh = root.querySelector<HTMLElement>(".yes-card");
    if (showCard && !this.cardShown && fresh) {
      fresh.tabIndex = -1;
      fresh.scrollIntoView?.({ block: "nearest" });
      fresh.focus();
    }
    this.cardShown = showCard;
    if (count !== null && !this.boxShown) count.focus(); // after the card's own focus: the box asks first
    this.boxShown = count !== null;
  }
}
