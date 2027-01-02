// The store screen "Your drawer" (P1769): the view of the `drawer` tool. Python gives every fact and sentence: the rows, each one's holds and free
// count, the count of each filter, the summary and the one "maybe owned" question with its yes items and its no items.
// The view holds only its own state: the search, the filter, the rows loaded, the row in change with its draft count, and the kept line. A search
// or a chip opens `drawer` again with `search` and `filter_by`; the rest of the pages load by Python's `truncated` (`loadPages`). A count change runs
// `drawer-set` on a second screen from the same factory (`changeFlow`, as the needs page's `pickFlow`): its preview, then Keep. The labels are the
// shell's `data-drawer-*` words; every text goes in by `textContent`.
// story: story-find-a-part-in-the-drawer
// story: story-say-what-i-own
import type { Clock } from "./drag";
import { realClock } from "./drag";
import type { EnvelopeView } from "./envelope_view";
import type { OperationRunner } from "./operation_runner";
import { PartPictures } from "./part_pictures";
import type { ListedTool, ScreenState, ToolScreen, ToolView } from "./tool_screen";
import { elFor, isObj, loadPages, objOf, questionBox, refusalParts, rowsOf, text, valueOf, type Obj } from "./view_parts";

export const TOOL = "drawer";
export const SEARCH_MS = 300; // the search goes 300 ms after the typing stops
export const PREVIEW_MS = 600; // a count change is previewed 600 ms after the last press
// The chips the basic screen shows, in Python's filter names (`drawer.FILTERS`); skipped has no chip.
export const CHIPS = ["all", "held", "known", "unsure"] as const;
// The layers spark keeps itself (`drawer.SPARKS_OWN`): each has the needs page's word; any other `in` is a project's name.
const OWN_LAYERS = ["shelf", "library", "catalog"];

export interface DrawerRow {
  entry: string;
  label: string;
  count: number | string | null;
  is: Record<string, string> | null;
  in: string | null;
  unsure: boolean;
  skip: string | null;
  holds: Record<string, number>;
  free: number | string;
  none_left?: string; // Python's words for a held part with a count of 0 (P1869); the view only prints it
}
export interface Question {
  entry: string;
  sentence: string;
  yes: Obj[];
  no: Obj[];
}
export type Count = number | "many";

// The words of a row's "Spark knows it" pill: the needs page's word of spark's own layer, "In {x}" for a project, "not known yet" for none.
export const knownWords = (where: string | null, label: (key: string, fill?: Record<string, string | number>) => string): string =>
  where === null ? label("drawerUnknown") : OWN_LAYERS.includes(where) ? label("needsIn" + where.charAt(0).toUpperCase() + where.slice(1)) : label("drawerInNamed", { x: where });

export class DrawerView implements ToolView {
  search = "";
  filterBy = "all";
  rows: DrawerRow[] = [];
  counts: Record<string, number> = {};
  summary = "";
  question: Question | null = null;
  editing: string | null = null; // the entry in change
  draft: Count = 0;
  kept: string | null = null; // the says of the last kept write
  changeFlow: ToolScreen | null = null;
  private asked = false; // this view opened the screen, with its search and filter; any other open (the home's button) starts afresh
  private loads = 0;
  private loading = false;
  private parts = new PartPictures();
  private redraw: () => void = () => {};
  private keepShown = false; // Keep was on the last paint: the focus moves to it only when it first shows
  private searchTimer: unknown = null;
  private previewTimer: unknown = null;

  // `screenFor` is the journey's factory of a ToolScreen (app.ts); `clock` runs the two pauses (drag.ts's, a test gives its own).
  constructor(private screenFor: (render: () => void) => ToolScreen, private clock: Clock = realClock) {}

  get busy(): boolean {
    return this.loading || this.changeFlow?.state?.stage === "busy";
  }

  // `drawer` with the view's search and filter, as the person asked for them.
  show(screen: ToolScreen, search = this.search, filterBy = this.filterBy): void {
    this.clock.clear(this.searchTimer);
    [this.search, this.filterBy, this.asked] = [search, filterBy, true];
    screen.open(TOOL, true, { search, filter_by: filterBy });
  }

  async load(answer: EnvelopeView, runner: OperationRunner, isCurrent: () => boolean, redraw: () => void): Promise<void> {
    if (!this.asked) [this.search, this.filterBy] = ["", "all"];
    this.asked = false;
    this.redraw = redraw;
    this.rows = rowsOf(answer, "entries") as unknown as DrawerRow[];
    this.counts = objOf(answer, "counts") as Record<string, number>;
    this.summary = text(valueOf(answer, "summary"));
    const asked = valueOf(answer, "question");
    this.question = isObj(asked) ? (asked as unknown as Question) : null;
    const mine = ++this.loads;
    const t = answer.truncated;
    this.loading = t !== null && t.shown > 0 && t.shown < t.total;
    redraw();
    try {
      if (this.loading) {
        await loadPages(runner, TOOL, { search: this.search, filter_by: this.filterBy }, isCurrent, (page) => {
          this.rows = [...this.rows, ...(rowsOf(page, "entries") as unknown as DrawerRow[])];
          redraw();
        }, () => redraw(), t!.shown);
      }
    } finally {
      if (mine === this.loads) this.loading = false;
    }
    redraw();
    for (const row of this.rows) {
      const id = row.is === null ? null : Object.values(row.is)[0] ?? null;
      if (id !== null && isCurrent()) await this.parts.ask(id, runner, isCurrent, redraw);
    }
  }

  // Change: the row's count becomes the draft, and − + the number field and "many" change it; each change is previewed after a pause.
  change(entry: string): void {
    const row = this.rows.find((one) => one.entry === entry);
    if (!row || this.busy) return;
    this.changeFlow = null;
    this.kept = null;
    this.editing = entry;
    this.draft = typeof row.count === "number" ? row.count : row.count === "many" ? "many" : 0;
    this.redraw();
  }

  setDraft(count: Count): void {
    if (this.editing === null) return;
    this.draft = typeof count === "number" ? Math.max(0, Math.floor(count)) : count;
    this.redraw();
    this.clock.clear(this.previewTimer);
    this.previewTimer = this.clock.set(() => void this.preview(), PREVIEW_MS);
  }

  // The preview of the draft count, or of `items` (the question's yes or no) on changeFlow. One preview at a time: a new one replaces it.
  async preview(items?: Obj[]): Promise<void> {
    this.clock.clear(this.previewTimer);
    if (this.changeFlow?.state?.stage === "busy") return;
    const said = items ?? (this.editing === null ? null : [{ entry: this.editing, count: this.draft }]);
    if (said === null) return;
    this.kept = null;
    this.changeFlow = this.screenFor(() => this.redraw());
    this.changeFlow.open("drawer-set");
    await this.changeFlow.submit({ items: JSON.stringify(said) });
  }

  // Keep: drawer-set with the preview's values. After an ok write the kept line is Python's, and the drawer opens again with the same search and filter.
  async keep(screen: ToolScreen): Promise<void> {
    const flow = this.changeFlow;
    if (flow === null) return;
    await flow.keep();
    if (flow.state?.outcome === "written" && flow.state.answer?.status === "ok") {
      this.kept = rowsOf(flow.state.answer, "changes").map((row) => text(row.says)).filter(Boolean).join(" ");
      [this.changeFlow, this.editing] = [null, null];
      this.show(screen);
    }
  }

  cancel(): void {
    this.clock.clear(this.previewTimer);
    [this.changeFlow, this.editing] = [null, null];
    this.redraw();
  }

  // The DOM half, checked in Chrome and by shell.test.ts for its labels. A control keeps its focus across a redraw by its `data-focus`.
  paint(doc: Document, root: HTMLElement, state: ScreenState, screen: ToolScreen, tools: readonly ListedTool[]): void {
    const words = root.dataset;
    const label = (key: string, fill: Record<string, string | number> = {}): string =>
      Object.entries(fill).reduce((said, [name, value]) => said.split(`{${name}}`).join(String(value)), words[key] ?? "");
    const el = elFor(doc);
    const active = (doc.activeElement as HTMLElement | null | undefined)?.dataset?.focus ?? null;
    const focusable = new Map<string, HTMLElement>();
    const off = this.busy || state.refusal !== null; // spark not reached: the last rows stay, greyed, and nothing can be pressed
    const button = (said: string, focus: string, onClick: () => void, cls?: string): HTMLButtonElement => {
      const made = el("button", said, cls);
      made.type = "button";
      made.dataset.focus = focus;
      made.disabled = off;
      made.addEventListener("click", onClick);
      focusable.set(focus, made);
      return made;
    };
    const pill = (said: string, tone = "out") => el("span", said, "pill " + tone);

    root.replaceChildren();
    root.append(screen.toolbar(doc, words, state, tools));
    root.append(el("h2", label("homeDrawer")));
    if (state.refusal !== null) root.append(el("p", state.refusal, "refusal"));
    if (state.stage === "busy" && this.rows.length === 0) root.append(el("p", words.busy ?? "", "status"));
    if (state.answer !== null && state.answer.status !== "ok" && state.answer.findings) root.append(el("p", state.answer.findings, "findings"));
    if (this.summary !== "") root.append(el("p", this.summary, "drawer-summary"));
    if (this.kept) {
      const kept = el("p", this.kept, "drawer-kept");
      kept.setAttribute("role", "status");
      root.append(kept);
    }
    const q = this.question;
    if (q !== null) {
      root.append(questionBox(el, q.sentence, button(label("drawerYes"), "yes", () => void this.preview(q.yes)), button(label("drawerNo"), "no", () => void this.preview(q.no))));
    }
    const empty = this.search === "" && (this.counts.all ?? 0) === 0;
    if (empty) return this.focus(focusable, active);

    const find = el("form", undefined, "drawer-find");
    const input = el("input");
    input.type = "search";
    input.value = this.search;
    input.dataset.focus = "search";
    input.setAttribute("aria-label", label("drawerFind"));
    input.setAttribute("placeholder", label("drawerFind"));
    focusable.set("search", input);
    input.addEventListener("input", () => {
      this.clock.clear(this.searchTimer);
      this.searchTimer = this.clock.set(() => this.show(screen, input.value), SEARCH_MS);
    });
    find.addEventListener("submit", (event?: Event) => {
      event?.preventDefault();
      this.show(screen, input.value);
    });
    find.append(input);
    root.append(find);

    const chips = el("div", undefined, "chips");
    chips.setAttribute("role", "group");
    for (const name of CHIPS) {
      const chip = button("", "chip:" + name, () => this.show(screen, this.search, name), "chip" + (this.filterBy === name ? " on" : ""));
      chip.setAttribute("aria-pressed", String(this.filterBy === name));
      chip.append(el("span", label("drawerFilter" + name.charAt(0).toUpperCase() + name.slice(1))), el("b", String(this.counts[name] ?? 0)));
      chips.append(chip);
    }
    root.append(chips);
    if (this.search !== "" && (this.counts.all ?? 0) === 0) root.append(button(label("drawerClear"), "clear", () => this.show(screen, "", this.filterBy), "drawer-clear"));
    if (this.loading) {
      const wait = el("p", words.busy ?? "", "status");
      wait.setAttribute("role", "status");
      root.append(wait);
    }

    if (this.rows.length > 0) {
      const table = el("table", undefined, "drawer" + (state.refusal !== null ? " stale" : ""));
      table.setAttribute("role", "table");
      const head = el("tr");
      head.setAttribute("role", "row");
      for (const key of ["drawerPart", "drawerHave", "drawerKnown", "drawerHeld"]) {
        const th = el("th", label(key));
        th.setAttribute("role", "columnheader");
        head.append(th);
      }
      table.append(head);
      for (const row of this.rows) table.append(this.rowOf(doc, row, label, button, pill));
      root.append(table);
    }

    const flow = this.changeFlow?.state ?? null;
    const answer = flow !== null && flow.stage !== "form" ? flow.answer : null;
    // the bar sticks to the bottom of the window (viewer.css), and its Keep takes the focus when it first shows, so a keyboard and a screen reader land on it
    const fresh = flow?.stage === "preview" && !this.keepShown;
    this.keepShown = flow?.stage === "preview";
    if (flow !== null && (answer !== null || flow.refusal !== null)) {
      const bar = el("div", undefined, "drawer-preview");
      bar.setAttribute("role", "group");
      if (answer?.refused) bar.append(...refusalParts(el, answer.refused)); // P1696, P1809: a Keep refused as changed since the preview, first in the bar
      for (const change of rowsOf(answer, "changes")) bar.append(el("p", text(change.says)));
      if (flow.refusal !== null) bar.append(el("p", flow.refusal, "refusal"));
      if (answer?.findings) bar.append(el("p", answer.findings, "findings"));
      if (flow.stage === "preview") bar.append(button(words.keep ?? "", "keep", () => void this.keep(screen), "keep"));
      const cancel = button(words.cancel ?? "", "cancel", () => this.cancel());
      cancel.disabled = state.refusal !== null; // Cancel stays on after a refusal of the write
      bar.append(cancel);
      root.append(bar);
    }
    this.focus(focusable, active);
    if (fresh) focusable.get("keep")?.focus();
  }

  private focus(focusable: Map<string, HTMLElement>, active: string | null): void {
    if (active !== null) focusable.get(active)?.focus();
  }

  private rowOf(doc: Document, row: DrawerRow, label: (key: string, fill?: Record<string, string | number>) => string,
    button: (said: string, focus: string, onClick: () => void, cls?: string) => HTMLButtonElement, pill: (said: string, tone?: string) => HTMLElement): HTMLElement {
    const el = elFor(doc);
    const tr = el("tr", undefined, this.editing === row.entry ? "editing" : undefined); // the row in change is pale yellow (the proposal)
    if (row.is !== null) tr.setAttribute("title", Object.values(row.is)[0] ?? "");
    const part = el("td", undefined, "drawer-part");
    if (row.is !== null) part.append(this.parts.slot(doc, Object.values(row.is)[0] ?? null, (key) => label(key))); // a part spark does not know gets no slot
    part.append(el("span", row.label, "label"), el("span", row.entry, "key"));
    const have = el("td", undefined, "drawer-have");
    if (this.editing === row.entry) {
      const step = el("span", undefined, "drawer-step");
      const n = typeof this.draft === "number" ? this.draft : null;
      const less = button("−", "less", () => this.setDraft(Math.max(0, (n ?? 1) - 1)));
      less.setAttribute("aria-label", label("drawerLess"));
      const field = el("input");
      field.type = "number";
      field.value = n === null ? "" : String(n);
      field.dataset.focus = "count";
      field.setAttribute("aria-label", label("drawerHave"));
      field.addEventListener("change", () => this.setDraft(Number(field.value)));
      const more = button("+", "more", () => this.setDraft((n ?? 0) + 1));
      more.setAttribute("aria-label", label("drawerMore"));
      const many = button(label("drawerMany"), "many", () => this.setDraft("many"), this.draft === "many" ? "on" : undefined);
      many.setAttribute("aria-pressed", String(this.draft === "many"));
      step.append(less, field, more, many, button(label("drawerPreview"), "preview", () => void this.preview()));
      have.append(step);
    } else {
      have.append(el("span", row.count === null ? label("drawerNoCount") : String(row.count), "count"), button(label("drawerChange"), "change:" + row.entry, () => this.change(row.entry), "drawer-change"));
    }
    const known = el("td", undefined, "drawer-known");
    known.append(pill(knownWords(row.in, label), row.in === null ? "unk" : "dark"));
    const held = el("td", undefined, "drawer-held");
    // P1964: a phone draws each row as a card with no header row, so these two cells carry their column's name (viewer.css)
    have.setAttribute("data-label", label("drawerHave"));
    known.setAttribute("data-label", label("drawerKnown"));
    held.setAttribute("data-label", label("drawerHeld"));
    for (const [project, pieces] of Object.entries(row.holds)) held.append(pill(`${project} ${pieces}`, "held"));
    if (Object.keys(row.holds).length > 0 && typeof row.free === "number") held.append(el("span", label("drawerFree", { free: row.free }), "free" + (row.free === 0 ? " none" : "")));
    if (row.none_left) held.append(el("span", row.none_left, "none-left"));
    tr.setAttribute("role", "row");
    for (const cell of [part, have, known, held]) cell.setAttribute("role", "cell");
    tr.append(part, have, known, held);
    return tr;
  }
}
