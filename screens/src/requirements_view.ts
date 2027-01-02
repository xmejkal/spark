// The requirements page (P1690): `requirements-preview` drawn as the board and the parts the picks give (each with its picture), what the
// picks leave off, then Keep, and after a Keep that wrote the file, "Build the board". It is the view of the `requirements` tool in a
// ToolScreen (tool_screen.ts `ToolView`); the toolbar, the outcome line, the findings and the notes come from `paintScreen`, and Keep runs
// the write with the values of the preview shown (`screen.keep`). It holds no sentence: every id, `why` and finding is Python's, and the
// labels are the shell's `data-requirements-*`. The pictures are `PartPictures`, which the needs page uses too.
// The maker's page (P1798, `mode.opName` false) has no form, outcome strip or steps: a heading and a sentence (the tool's `_meta`), Preview
// and the "For developers" link stand after the bar.
// story: story-build-the-design
// story: story-keep-my-picks-on-the-page
import type { EnvelopeView } from "./envelope_view";
import type { OperationRunner } from "./operation_runner";
import { PartPictures } from "./part_pictures";
import { developerLink, paintScreen, type ListedTool, type ScreenState, type ToolScreen, type ToolView } from "./tool_screen";

type Obj = Record<string, unknown>;
const isObj = (v: unknown): v is Obj => typeof v === "object" && v !== null && !Array.isArray(v);
const strings = (v: unknown): string[] => (Array.isArray(v) ? v.filter((x): x is string => typeof x === "string") : []);

export interface Entry {
  key: string; // the part's id: what `make-picture` is asked for
  name: string | null;
}
// What the preview holds: the board id, each part entry (a bare id, or {part, name}), and what the picks leave off.
export interface Preview {
  board: string | null;
  parts: Entry[];
  unserved: Array<{ need: string; why: string }>;
  shelved: string[];
  unplaced: string[];
  names: Record<string, unknown>; // what a person calls the board and each part, by id (P1854); none for an id with no record
  grows: string | null; // the page's sentence about the parts the build adds (P1854)
  written: boolean;
}

export function previewOf(answer: EnvelopeView | null): Preview | null {
  const value = (key: string) => answer?.data.find((row) => row.key === key)?.value;
  const held = value("requirements");
  if (answer === null || answer.status !== "ok" || !isObj(held)) return null;
  const parts = (Array.isArray(held.parts) ? held.parts : []).flatMap((entry): Entry[] => {
    const key = typeof entry === "string" ? entry : isObj(entry) && typeof entry.part === "string" ? entry.part : null;
    return key === null ? [] : [{ key, name: isObj(entry) && typeof entry.name === "string" && entry.name ? entry.name : null }];
  });
  const unserved = (Array.isArray(value("unserved")) ? (value("unserved") as unknown[]) : []).filter(isObj).map((item) => ({ need: String(item.need ?? ""), why: String(item.why ?? "") }));
  const names = value("part_names");
  const grows = value("parts_grow");
  return { board: typeof held.board === "string" ? held.board : null, parts, unserved, shelved: strings(value("shelved")), unplaced: strings(value("unplaced")),
    names: isObj(names) ? names : {}, grows: typeof grows === "string" ? grows : null, written: value("written") === true };
}

export class RequirementsView implements ToolView {
  pictures = new PartPictures();
  private loads = 0; // the number of the latest load
  loading = false; // that latest load is still out
  private focused: EnvelopeView | null = null; // the answer whose preview took the focus
  private keptFocused: EnvelopeView | null = null; // the answer whose kept line took the focus
  private keptEl: HTMLElement | null = null;
  private region: HTMLElement | null = null; // the preview's box on the last paint: a redraw makes a new one, which keeps the focus the old one had

  // The pictures of the board and each part, after an ok answer. A late answer of an older screen writes nothing (`isCurrent`).
  async load(answer: EnvelopeView, runner: OperationRunner, isCurrent: () => boolean, redraw: () => void): Promise<void> {
    const shown = previewOf(answer);
    if (shown === null) return;
    const mine = ++this.loads;
    this.loading = true;
    redraw();
    try {
      for (const key of new Set([...(shown.board === null ? [] : [shown.board]), ...shown.parts.map((part) => part.key)])) {
        if (isCurrent()) await this.pictures.ask(key, runner, isCurrent, redraw);
      }
    } finally {
      if (mine === this.loads) this.loading = false; // a load ends its own flag, and never a newer load's
    }
    redraw();
  }

  paint(doc: Document, root: HTMLElement, state: ScreenState, screen: ToolScreen, tools: readonly ListedTool[]): void {
    const words = root.dataset;
    const label = (key: string): string => words[key] ?? "";
    const el = <K extends keyof HTMLElementTagNameMap>(tag: K, content?: string, cls?: string): HTMLElementTagNameMap[K] => {
      const made = doc.createElement(tag);
      if (content !== undefined) made.textContent = content;
      if (cls) made.className = cls;
      return made;
    };
    const keeping = state.stage === "preview";
    // Keep is drawn below the rows, so the generic part is drawn as an answer, and its raw `data` is left to the rows
    const generic = { ...keeping ? { ...state, stage: "answer" as const } : state, answer: state.answer && { ...state.answer, data: [] } };
    if (screen.mode.opName) paintScreen(doc, root, generic, screen, tools);
    else {
      // no outcome strip and no steps (the removal question's `--replies`) are a maker's (P1821)
      screen.mode.fallback.paint(doc, root, { ...generic, outcome: null, answer: generic.answer && { ...generic.answer, steps: [] } }, screen, tools);
      const preview = el("button", words.preview ?? "Preview", "preview");
      preview.type = "button";
      preview.disabled = state.stage === "busy";
      preview.addEventListener("click", () => void screen.submit({}));
      // under the sentence, or under the bar for a tool that sends none; a refused Keep's strip (P1809) comes before the button
      const above = Array.from(root.children).find((child) => child.className === "refusal-fix") ?? Array.from(root.children).find((child) => child.className.split(" ").includes("refusal-strip")) ?? Array.from(root.children).find((child) => child.className === "page-sentence") ?? root.children[0];
      above.after(preview, developerLink(doc, label("homeDev")));
    }
    const shown = state.refusal === null ? previewOf(state.answer) : null;
    if (shown === null) return;
    // P1821: the removal question, Python's words, right after the notes that name the entries; its press runs the preview again
    const data = (key: string) => state.answer?.data.find((row) => row.key === key)?.value;
    const removeKey = data("remove_key");
    const question = data("remove_question");
    if (keeping && typeof removeKey === "string" && typeof question === "string") {
      const block = el("div", undefined, "removal");
      block.setAttribute("role", "group");
      const answerButton = (text: string, verdict: boolean) => {
        const button = el("button", text);
        button.type = "button";
        button.addEventListener("click", () => void screen.previewWith({ reply: removeKey + "=" + verdict }));
        return button;
      };
      block.append(el("p", question), answerButton(label("requirementsRemove"), true), answerButton(label("requirementsMine"), false));
      const notes = Array.from(root.children).find((child) => child.className === "notes");
      if (notes) notes.after(block);
      else root.append(block);
    }
    const section = el("section", undefined, "requirements-preview");
    section.setAttribute("tabindex", "-1");
    const row = (kind: string, key: string, name: string | null) => {
      const item = el("li", undefined, kind);
      const said = shown.names[key];
      item.append(this.pictures.slot(doc, key, label), el("span", typeof said === "string" ? said : key, "id"), ...(name === null ? [] : [el("span", name, "name")]));
      return item;
    };
    const list = (title: string, items: HTMLElement[], cls: string) => {
      if (items.length === 0) return;
      const box = el("ul", undefined, cls);
      box.append(...items);
      section.append(el("h3", title), box);
    };
    list(label("requirementsBoard"), shown.board === null ? [] : [row("board", shown.board, null)], "board-rows");
    list(label("requirementsParts"), shown.parts.map((part) => row("part", part.key, part.name)), "part-rows");
    if (shown.grows !== null) section.append(el("p", shown.grows, "parts-grow"));
    list(label("requirementsUnserved"), shown.unserved.map((item) => { const li = el("li", undefined, "unserved"); li.append(el("span", item.need, "id"), el("span", item.why, "why")); return li; }), "unserved-rows");
    list(label("requirementsShelved"), shown.shelved.map((id) => el("li", typeof shown.names[id] === "string" ? (shown.names[id] as string) : id, "shelved")), "shelved-rows");
    list(label("requirementsUnplaced"), shown.unplaced.map((id) => el("li", id, "unplaced")), "unplaced-rows");
    const hadKept = this.keptEl !== null && doc.activeElement === this.keptEl;
    const written = shown.written ? el("p", label("requirementsWritten"), "written") : null;
    if (written !== null) {
      written.setAttribute("tabindex", "-1");
      section.append(written);
    }
    root.append(section);
    this.keptEl = written;
    if (written !== null && state.outcome === "written" && (this.keptFocused !== state.answer || hadKept)) { // after Keep: the kept line is read and in view
      if (this.keptFocused !== state.answer) written.scrollIntoView?.({ block: "nearest" });
      this.keptFocused = state.answer;
      written.focus({ preventScroll: true }); // a redraw (a picture arriving) gives the focus on to the new line
    }
    const had = this.region !== null && doc.activeElement === this.region;
    this.region = section;
    if (keeping && (this.focused !== state.answer || had)) { // a new preview takes the focus; a redraw gives it on only from the box that had it
      if (this.focused !== state.answer) section.scrollIntoView?.({ block: "nearest" });
      this.focused = state.answer;
      section.focus({ preventScroll: true });
    }
    if (keeping) {
      const keep = el("button", label("requirementsKeep"), "keep");
      keep.type = "button";
      keep.disabled = this.loading;
      keep.addEventListener("click", () => void screen.keep());
      root.append(keep);
    }
    if (state.outcome === "written" && tools.some((tool) => tool.name === "build-board")) {
      const build = el("button", label("requirementsBuild"), "requirements-build");
      build.type = "button";
      build.dataset.requirementsBuild = "";
      build.addEventListener("click", () => {
        screen.open("build-board", true);
      });
      root.append(build);
    }
  }
}
