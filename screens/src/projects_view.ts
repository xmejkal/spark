// The first page of spark's own window (servers/desktop): the person's projects, each a button that opens it. The server of the window lists `open-project`,
// and shows another project from then on, so the page loads again and draws that project's own tools.
import type { ChangeLine } from "./changes";
import { SLOW_MS } from "./changes";
import type { OperationRunner } from "./operation_runner";
import type { ListedTool, ScreenState, ToolScreen, ToolView } from "./tool_screen";
import { elFor, rowsOf, text } from "./view_parts";

export const LIST_TOOL = "list-projects";
export const OPEN_TOOL = "open-project";
export const loadPage = (): void => window.location.reload();

// Opens the project `name`, or the list with null. The words of a refusal go into `said`.
export async function openProject(runner: OperationRunner, name: string | null, said: HTMLElement, load = loadPage, refused = ""): Promise<void> {
  const ran = await runner.run(OPEN_TOOL, name === null ? {} : { name });
  if (ran.ok) return load();
  said.textContent = ran.finding ?? refused;
}

export class ProjectsView implements ToolView {
  constructor(private reload = loadPage) {}

  paint(doc: Document, root: HTMLElement, state: ScreenState, screen: ToolScreen, _tools: readonly ListedTool[]): void {
    const words = root.dataset;
    const el = elFor(doc);
    root.replaceChildren(el("h2", words.projectsTitle ?? "", "home-title"));
    if (state.stage === "busy") return root.append(el("p", words.busy ?? "", "status"));
    const said = el("p", state.refusal ?? "", "refusal");
    said.setAttribute("role", "status");
    const rows = rowsOf(state.answer, "projects");
    if (state.answer !== null && rows.length === 0) root.append(el("p", words.projectsNone ?? ""));
    const list = el("ul", undefined, "projects");
    for (const row of rows) {
      const item = el("li");
      const open = el("button");
      open.type = "button";
      open.append(el("span", text(row.name), "name"), el("span", text(row.folder), "folder"));
      open.addEventListener("click", () => void openProject(screen.runner, text(row.name), said, this.reload, screen.refused));
      item.append(open);
      list.append(item);
    }
    root.append(said, list);
  }
}

// While the screen `name` is shown, reads it again each time the server tells of a change (changes.ts). `quietly` is told before, so that the shown answer stays until the new one is there.
export async function readOnChange(screen: Pick<ToolScreen, "state" | "again">, name: string, changes: Pick<ChangeLine, "told" | "pause">, quietly: () => void, goesOn = () => true): Promise<void> {
  let seen = changes.told;
  while (goesOn()) {
    await changes.pause(name, seen, SLOW_MS);
    if (changes.told === seen) continue;
    const shown = screen.state?.tool.name === name;
    if (shown && screen.state!.stage === "busy") continue; // a read is out, and it can be older than the change: look again after it
    seen = changes.told;
    if (!shown) continue; // another screen, such as a form that the person fills in: this one reads when it opens
    quietly();
    screen.again();
  }
}
