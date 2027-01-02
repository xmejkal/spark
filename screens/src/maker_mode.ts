// spark's half beside the platform's tool_screen.ts (swap 58): where the journey starts, the maker's mode of the page (P1732),
// and which view the page shows (P1688). tool_screen.ts is a copy of platform-base's and takes these through ToolScreenDeps.
// story: story-whole-journey-in-the-browser
import { paintScreen, type Mode, type ToolBar, type ToolView } from "./tool_screen";

// Where the journey starts: where the project stands.
export const HOME_TOOL = "show-flow";

// The maker's bar (P1732): one Home button, which opens where the project stands, and no menu of tools.
export const homeBar: ToolBar = (doc, words, _state, screen) => {
  const home = doc.createElement("button");
  home.type = "button";
  home.textContent = words.home ?? "Home";
  home.dataset.home = "";
  home.addEventListener("click", () => screen.open(HOME_TOOL));
  const bar = doc.createElement("div");
  bar.className = "toolbar";
  bar.append(home);
  return bar;
};

// The maker's fallback (P1732): the generic screen with no form and no raw data, so the bar, the outcome, the findings, the notes and the steps stand in words.
const MAKER_VIEW: ToolView = {
  paint: (doc, root, state, screen, tools) =>
    paintScreen(doc, root, { ...state, fields: [], stage: state.stage === "form" ? "answer" : state.stage, answer: state.answer && { ...state.answer, data: [] } }, screen, tools),
};

export const MAKER_MODE: Mode = { toolbar: homeBar, fallback: MAKER_VIEW, opName: false, rawRows: false, viewlessSteps: "card", portOnly: true };

// Which view the page shows (P1688 fix pass): the journey alone, or the journey over a drawn board. On the journey alone, the board's
// parts (Keep this move, Undo, the step words) are `inert` and hidden from assistive tech, not only from the eye.
export interface ViewPart {
  id: string;
  tagName: string;
  inert?: boolean;
  setAttribute(name: string, value: string): void;
  removeAttribute(name: string): void;
}
export function setView(body: { dataset: Record<string, string | undefined>; children: ArrayLike<ViewPart> }, view: "journey" | "board"): void {
  body.dataset.view = view;
  for (const part of Array.from(body.children)) {
    if (["journey", "note", "note-layer"].includes(part.id) || part.tagName === "SCRIPT") continue; // a note goes on any screen (P2135)
    part.inert = view === "journey";
    if (view === "journey") part.setAttribute("aria-hidden", "true");
    else part.removeAttribute("aria-hidden");
  }
}
