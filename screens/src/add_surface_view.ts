// The add screen of a perfboard (P1791): the page of `add-surface` in a ToolScreen (tool_screen.ts `ToolView`), which the Perfboard station's press
// opens. The preview is the dry run (`add-surface-preview`): the heading, the sentence, the perfboard's name (Python's `data.name`), Preview and Keep.
// Keep runs the write with the preview's fingerprint (`screen.keep`), then the kept line stands. It holds no sentence: the labels are the shell's
// `data-add-surface-*`, and the toolbar, the findings and the notes come from `paintScreen`; the tool's form and its outcome strip are left out (the PO's screen has none). A refusal draws only what `paintScreen` draws.
// story: story-solder-on-a-perfboard
import type { EnvelopeView } from "./envelope_view";
import { parseSvg } from "./safe_svg";
import { paintScreen, type ListedTool, type ScreenState, type ToolScreen, type ToolView } from "./tool_screen";

// The picture of the board that Keep adds (Python's `data.svg`, P1968), or null: a kept board's answer has none.
export function pictureOf(answer: EnvelopeView | null): string | null {
  const svg = answer?.data.find((row) => row.key === "svg")?.value;
  return answer !== null && answer.status === "ok" && typeof svg === "string" ? svg : null;
}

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
    // the raw data and the next steps are left out: after Keep the answer's show-layout step is drawn below as the button to the perfboard (P1968, not as the maker mode's line card)
    paintScreen(doc, root, { ...keeping ? { ...state, stage: "answer" as const } : state, fields: [], outcome: null, answer: state.answer && { ...state.answer, data: [], steps: [] } }, screen, tools);
    const name = state.refusal === null ? nameOf(state.answer) : null;
    if (name === null) return;
    const section = el("section", undefined, "add-surface");
    const line = el("p", undefined, "add-surface-line");
    line.append(el("span", words.addSurfaceLine ?? "", "label"), el("span", name, "name"));
    section.append(el("h2", words.addSurfaceHeading ?? "", "add-surface-heading"), el("p", words.addSurfaceSentence ?? "", "add-surface-sentence"), line);
    // the board Keep adds, through the house SVG guard: a picture that does not parse or is unsafe draws nothing
    const text = keeping ? pictureOf(state.answer) : null;
    const parsed = text === null ? null : parseSvg(text);
    const drawn = parsed !== null && typeof parsed !== "string";
    if (drawn) {
      const svg = doc.importNode(parsed, true) as unknown as SVGSVGElement;
      svg.setAttribute("width", "100%");
      svg.removeAttribute("height");
      const picture = el("div", undefined, "add-surface-picture");
      picture.append(svg);
      section.append(picture);
    }
    if (state.outcome === "written") section.append(el("p", words.addSurfaceKept ?? "", "add-surface-kept"));
    root.append(section);
    if (state.outcome === "written") {
      for (const step of state.answer?.steps ?? []) {
        if (!step.button || step.op !== "show-layout") continue;
        const open = el("button", step.label, "add-surface-open");
        open.type = "button";
        open.addEventListener("click", () => screen.open(step.op, true, step.values));
        root.append(open);
      }
    }
    if (keeping) {
      const again = el("button", words.preview ?? "Preview", "preview");
      again.type = "button";
      again.addEventListener("click", () => void screen.submit({}));
      const keep = el("button", words.keep ?? "Keep", drawn ? "keep main" : "keep");
      keep.type = "button";
      keep.addEventListener("click", () => void screen.keep());
      root.append(again, keep);
    }
  }
}
