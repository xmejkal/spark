// The yes card (P1688, P1686 decision 1): the one press of a write that has no preview to keep. It says what
// the run does, by the Operation's own effect words (the server's `spark/effects`, the core's), into which project (`spark/project`), and
// the values the press will send; the tool's description stays in the heading. The shell's `data-*` words say each effect and label Yes
// and Cancel. Pressing Yes is the person's yes in the browser, as Keep is on a shown preview.
import type { ListedTool, ToolScreen } from "./tool_screen";
import { elFor, wordOf } from "./view_parts";

// What the yes card says a Yes does: the shell's `data-yes-says` with the project and the Operation's own effects, each in the shell's
// words (`data-effect-writes`, ...), or the effect's own word where the shell has none.
export function yesWords(words: Record<string, string | undefined>, card: YesCard): string {
  const effects = card.effects.map((effect) => wordOf(words, "effect", effect) ?? effect).join(", ");
  return (words.yesSays ?? "{effects}: {project}").replace("{project}", card.project).replace("{effects}", effects);
}

export const EFFECTS_META = "spark/effects";
export const PROJECT_META = "spark/project";
export const STAGES_META = "spark/stages"; // the rows of a run that has not begun, every stage "not tried" (P1700)
export const LABEL_META = "spark/label"; // the op's button label (P1798): a tool's own page heading
export const SUMMARY_ON_PAGE_META = "spark/summary_on_page"; // the Operation's `summary_on_page` (P1798): its sentence
export const WORKING_ON_PAGE_META = "spark/working_on_page"; // the Operation's `working_on_page` (P2146): what runs, said while it does
export const FILLS_META = "spark/fills"; // each path the server fills beyond the project, relative to it (P1691)

export const THING_META = "platform/names_thing"; // the server can say what this write would change (calls.THING_META)

// The name of the thing in the server's refusal of a write with an empty yes, or undefined.
export function aboutOf(envelope: Record<string, unknown> | undefined): string | undefined {
  const found = Array.isArray(envelope?.unchecked) ? (envelope.unchecked as Array<{ about?: unknown }>) : [];
  const about = found.map((item) => item?.about).find((said) => typeof said === "string" && said !== "");
  return about as string | undefined;
}

export interface YesCard {
  tool: string;
  effects: string[];
  project: string;
  fills: Array<{ dest: string; path: string }>; // in the server's order
  values: string;
  about?: string; // the thing that the write changes, by its name, as the server says it
}

export function yesCardOf(tool: ListedTool, values: Record<string, unknown>): YesCard {
  const meta = tool._meta ?? {};
  const effects = Array.isArray(meta[EFFECTS_META]) ? (meta[EFFECTS_META] as unknown[]).map(String) : [];
  const project = typeof meta[PROJECT_META] === "string" ? (meta[PROJECT_META] as string) : "";
  const given = meta[FILLS_META];
  const fills = typeof given === "object" && given !== null && !Array.isArray(given) ? Object.entries(given).map(([dest, path]) => ({ dest, path: String(path) })) : [];
  return { tool: tool.name, effects, project, fills, values: Object.keys(values).length === 0 ? "" : JSON.stringify(values, null, 2) };
}

// The fills as a list under the shell's `data-yes-fills` label, or null for a card with none: what the press touches besides the project.
export function fillsList(doc: Document, words: Record<string, string | undefined>, card: YesCard): HTMLElement | null {
  if (card.fills.length === 0) return null;
  const list = doc.createElement("ul");
  list.className = "yes-fills";
  list.setAttribute("aria-label", words.yesFills ?? "");
  for (const fill of card.fills) {
    const row = doc.createElement("li");
    row.dataset.fill = fill.dest;
    const label = words["yesFill" + fill.dest.charAt(0).toUpperCase() + fill.dest.slice(1)]; // `data-yes-fill-files`: what the path is, in the shell's words
    row.textContent = label ? label + ": " + fill.path : fill.path;
    list.append(row);
  }
  return list;
}

// The press of a yes card as a tool's own view draws it (P1758: one place for every such view): the `yes-says` line, the fills, the
// run button (`run.key` is its `data-*` name) and Cancel (its label the shell's `data-cancel`). The caller says the classes, so each screen keeps its colour.
export interface YesButton { label: string; key: string; cls: string }
export function yesButtons(doc: Document, words: Record<string, string | undefined>, card: YesCard, run: YesButton, cancel: Pick<YesButton, "key" | "cls">, screen: Pick<ToolScreen, "yes" | "cancel">): HTMLElement[] {
  const el = elFor(doc);
  const button = (label: string, key: string, cls: string, onClick: () => void): HTMLButtonElement => {
    const made = el("button", label, cls);
    made.type = "button";
    made.dataset[key] = "";
    made.addEventListener("click", onClick);
    return made;
  };
  const fills = fillsList(doc, words, card);
  return [...(card.about ? [el("p", card.about, "yes-about")] : []), el("p", yesWords(words, card), "yes-says"), ...(fills !== null ? [fills] : []),
    button(run.label, run.key, run.cls, () => void screen.yes()), button(words.cancel ?? "Cancel", cancel.key, cancel.cls, () => screen.cancel())];
}
