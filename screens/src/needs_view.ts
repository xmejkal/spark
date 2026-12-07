// The needs page (P1689): `needs` drawn with its candidates, their pictures, the cost line and a pick. It is the view of the `needs` tool
// in a ToolScreen (tool_screen.ts `ToolView`); the screen runs `needs`, and this view loads the rest after an ok answer: `match` page by
// page (by Python's own `truncated`), then `tally`, then the picture of each picked part. It holds no sentence of its own: every fact and
// every word is Python's (a note, a finding, a candidate's `why`), and the labels are the shell's `data-*`. "Pick this" runs the `pick`
// tool on a second screen from the same factory, `pickFlow`: its preview, then Keep. This file's state has no DOM.
import { findingWords } from "./envelope";
import { viewOf } from "./envelope_view";
import type { EnvelopeView } from "./envelope_view";
import type { OperationRunner } from "./operation_runner";
import type { ToolScreen } from "./tool_screen";

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);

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
  picked_for?: string[] | null;
  why?: string[];
  limits?: string[];
}
export interface Tally {
  line: string;
  needs: number;
  needsPicked: number;
}
// A part's picture: asked for (dashed slot), drawn (make-picture's svg and view box) or refused (Python's words).
export type Picture = { kind: "loading" } | { kind: "drawn"; svg: string; viewBox: number[] | null } | { kind: "words"; words: string };

// The key a candidate is asked for and picked by: its record's id, or a drawer entry's key.
export const keyOf = (c: Candidate): string => c.id ?? c.entry ?? "";
// The part a need picks: the value of the first key of its first pick, null for none.
export const pickedOf = (need: Need): string | null => (need.pick?.length ? Object.values(need.pick[0])[0] ?? null : null);
// The "{free} of {owned} free" pill is Python's two numbers; with "many" or "unknown" there is none.
export const freePill = (c: Candidate): { free: number; owned: number } | null =>
  typeof c.free === "number" && typeof c.owned === "number" ? { free: c.free, owned: c.owned } : null;

export class NeedsView {
  needs: Need[] = [];
  candidates = new Map<string, Candidate[]>(); // by the need's id, as match says it
  matchFindings = new Map<string, string>(); // match's problems by their subject: a need that match left out
  tally: Tally | null = null;
  notes: string[] = [];
  findings: string[] = [];
  selected: string | null = null; // a need's id; both stay when the page loads again
  chosen: string | null = null; // a candidate's key
  pictures = new Map<string, Picture>(); // by part key; asked once
  pickFlow: ToolScreen | null = null;
  private pending = 0;
  private runner: OperationRunner | null = null;
  private redraw: () => void = () => {};

  // `screenFor` is the journey's own factory of a ToolScreen (app.ts): pickFlow is made by it.
  constructor(private screenFor: (render: () => void) => ToolScreen) {}

  // True while a call of this view or of pickFlow runs: every button is disabled.
  get busy(): boolean {
    return this.pending > 0 || this.pickFlow?.state?.stage === "busy";
  }

  async load(answer: EnvelopeView, runner: OperationRunner, isCurrent: () => boolean, redraw: () => void): Promise<void> {
    this.runner = runner;
    this.redraw = redraw;
    const rows = answer.data.find((row) => row.key === "needs")?.value;
    this.needs = Array.isArray(rows) ? (rows.filter(isObj) as unknown as Need[]) : [];
    this.notes = answer.notes;
    this.findings = answer.findings === null ? [] : [answer.findings];
    this.candidates = new Map();
    this.matchFindings = new Map();
    this.tally = null;
    redraw();
    if (this.needs.length === 0) return;
    this.pending++;
    try {
      if (!(await this.loadMatches(runner, isCurrent, redraw))) return;
      const ran = await runner.run("tally", {});
      if (!isCurrent()) return;
      if (ran.ok) {
        const view = viewOf(ran.structured, []);
        const value = (key: string) => view.data.find((row) => row.key === key)?.value;
        const [line, needs, picked] = [value("line"), value("needs"), value("needs_picked")];
        if (typeof line === "string" && typeof needs === "number" && typeof picked === "number") this.tally = { line, needs, needsPicked: picked };
      }
      redraw();
    } finally {
      this.pending--;
    }
    for (const need of this.needs) {
      const part = pickedOf(need);
      if (part !== null && isCurrent()) await this.picture(part);
    }
  }

  // match, page by page from 0: the next start is Python's `shown` further, and the paging stops at its `total`, at no `truncated` (one page)
  // and at a page that shows nothing. False when the load must stop (a failed page, or a screen that is no longer the current one).
  private async loadMatches(runner: OperationRunner, isCurrent: () => boolean, redraw: () => void): Promise<boolean> {
    let start = 0;
    while (isCurrent()) {
      const ran = await runner.run("match", { start });
      if (!isCurrent()) return false;
      if (!ran.ok) {
        if (ran.finding !== null) this.findings.push(ran.finding);
        redraw();
        return false; // the candidates loaded so far stay
      }
      const page = viewOf(ran.structured, []);
      const matched = page.data.find((row) => row.key === "needs")?.value;
      for (const item of Array.isArray(matched) ? matched.filter(isObj) : []) {
        if (typeof item.need === "string") this.candidates.set(item.need, Array.isArray(item.candidates) ? (item.candidates as Candidate[]) : []);
      }
      for (const key of ["problems", "unchecked"]) {
        for (const item of Array.isArray(ran.structured[key]) ? (ran.structured[key] as unknown[]) : []) {
          const words = findingWords({ problems: [item] });
          if (words === null) continue;
          const subject = isObj(item) && typeof item.subject === "string" ? item.subject : null;
          if (subject !== null && this.needs.some((need) => need.id === subject)) this.matchFindings.set(subject, [this.matchFindings.get(subject), words].filter(Boolean).join("\n"));
          else this.findings.push(words);
        }
      }
      redraw();
      const t = page.truncated;
      if (t === null || t.shown <= 0) return true;
      start += t.shown;
      if (start >= t.total) return true;
    }
    return false;
  }

  select(need: string): void {
    this.selected = need;
    this.chosen = null;
    this.redraw();
  }

  // The candidate the person points at: its picture is asked for, once per part.
  async choose(key: string): Promise<void> {
    this.chosen = key;
    this.redraw();
    await this.picture(key);
  }

  // "Pick this": the chosen candidate for the selected need goes to pick's preview on pickFlow. Nothing happens while a call runs.
  async pickThis(): Promise<void> {
    if (this.busy || this.selected === null || this.chosen === null) return;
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
      this.pickFlow = null;
      screen.open("needs");
    }
  }

  // "Not now": the preview goes, and a late answer of it is dropped (the screen's epoch rises).
  notNow(): void {
    this.pickFlow?.open("pick");
  }

  // The picture of one part, asked for once (a second call, a chosen card again, asks nothing).
  async picture(key: string): Promise<void> {
    if (this.pictures.has(key) || this.runner === null) return;
    this.pictures.set(key, { kind: "loading" });
    this.redraw();
    const ran = await this.runner.run("make-picture", { part_id: key });
    const view = ran.ok ? viewOf(ran.structured, []) : null;
    const data = view?.data;
    const svg = data?.find((row) => row.key === "svg")?.value;
    const box = data?.find((row) => row.key === "view_box")?.value;
    this.pictures.set(
      key,
      view !== null && view.status === "ok" && typeof svg === "string"
        ? { kind: "drawn", svg, viewBox: Array.isArray(box) && box.every((n) => typeof n === "number") ? (box as number[]) : null }
        : { kind: "words", words: (ran.ok ? view?.findings : ran.finding) ?? "" },
    );
    this.redraw();
  }
}
