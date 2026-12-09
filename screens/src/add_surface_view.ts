// The add screen of a perfboard (P1791): the page of `add-surface` in a ToolScreen (tool_screen.ts `ToolView`), which the Perfboard station's press
// opens. The preview is the dry run (`add-surface-preview`): the heading, the sentence, the perfboard's name (Python's `data.name`), Preview and Keep.
// Keep runs the write with the preview's fingerprint (`screen.keep`), then the kept line stands. It holds no sentence: the labels are the shell's
// `data-add-surface-*`, and the toolbar, the findings and the notes come from `paintScreen`; the tool's form and its outcome strip are left out (the PO's screen has none). A refusal draws only what `paintScreen` draws.
import type { EnvelopeView } from "./envelope_view";
import { paintScreen, type ListedTool, type ScreenState, type ToolScreen, type ToolView } from "./tool_screen";

// The perfboard's name of an ok answer, else null (a refusal has no screen of its own).
export function nameOf(answer: EnvelopeView | null): string | null {
  const name = answer?.data.find((row) => row.key === "name")?.value;
  return answer !== null && answer.status === "ok" && typeof name === "string" ? name : null;
}

export class AddSurfaceView implements ToolView {
  paint(doc: Document, root: HTMLElement, state: ScreenState, screen: ToolScreen, tools: readonly ListedTool[]): void {
    const words = root.dataset;
    const el = <K extends keyof HTMLElementTagNameMap>(tag: K, content?: string, cls?: string): HTMLElementTagNameMap[K] => {
      const made = doc.createElement(tag);
      if (content !== undefined) made.textContent = content;
      if (cls) made.className = cls;
      return made;
    };
    const keeping = state.stage === "preview";
    // the raw data and the next steps are left out: the rows below are the screen, and Home opens the Perfboard step
    paintScreen(doc, root, { ...keeping ? { ...state, stage: "answer" as const } : state, fields: [], outcome: null, answer: state.answer && { ...state.answer, data: [], steps: [] } }, screen, tools);
    const name = state.refusal === null ? nameOf(state.answer) : null;
    if (name === null) return;
    const section = el("section", undefined, "add-surface");
    const line = el("p", undefined, "add-surface-line");
    line.append(el("span", words.addSurfaceLine ?? "", "label"), el("span", name, "name"));
    section.append(el("h2", words.addSurfaceHeading ?? "", "add-surface-heading"), el("p", words.addSurfaceSentence ?? "", "add-surface-sentence"), line);
    if (state.outcome === "written") section.append(el("p", words.addSurfaceKept ?? "", "add-surface-kept"));
    root.append(section);
    if (keeping) {
      const again = el("button", words.preview ?? "Preview", "preview");
      again.type = "button";
      again.addEventListener("click", () => void screen.submit({}));
      const keep = el("button", words.keep ?? "Keep", "keep");
      keep.type = "button";
      keep.addEventListener("click", () => void screen.keep());
      root.append(again, keep);
    }
  }
}
