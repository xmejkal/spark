// The notes over the board in the App inside Claude (P1980 #2816, point 5): each note of the answer on screen as the web page words it, and a button
// that asks Claude for the build when the answer's `next` offers it. The App runs no build itself (`APP_RUNS`), so the press sends the shell's words as the
// person's message, as Tell Claude does. The message names the project's folder only, never its path. In a browser's page the journey draws both.
// story: story-sheet-says-out-of-date
import { viewOf } from "./envelope_view";
import type { HostBridge } from "./host_bridge";
import { elFor } from "./view_parts";

const BUILD_OP = "build-board";

// The shell's elements: `ask` holds the message (`data-says`, with {project}) and the words after a press.
export interface NotesParts {
  box: { hidden: boolean | string };
  list: Pick<HTMLElement, "replaceChildren">;
  ask: Pick<HTMLButtonElement, "hidden" | "dataset" | "onclick">;
  told: { textContent: string | null };
}

const folderOf = (project: unknown): string | null => (typeof project === "string" ? (project.split(/[\\/]/).filter(Boolean).pop() ?? null) : null);

export class BoardNotes {
  private project: () => unknown = () => null; // read at the press: the host's tool input can come after the result
  private sending = false; // a press is out: a second one sends nothing
  private shown = ""; // what stands: the re-check brings a refusal again every 3 s, and the words after a press outlive the same answer

  constructor(private doc: Document, private parts: NotesParts, private send?: (text: string) => Promise<boolean>) {
    parts.ask.onclick = () => this.ask();
  }

  show(envelope: unknown, project: () => unknown): void {
    const { box, list, ask, told } = this.parts;
    this.project = project;
    const view = viewOf(envelope, [], folderOf(project()));
    const offered = this.send !== undefined && view.steps.some((step) => step.op === BUILD_OP);
    const now = JSON.stringify([view.notes, offered]);
    if (now === this.shown) return;
    this.shown = now;
    const el = elFor(this.doc);
    list.replaceChildren(...view.notes.map((note) => el("p", note)));
    told.textContent = "";
    ask.hidden = !offered;
    box.hidden = view.notes.length === 0 && !offered;
  }

  private async ask(): Promise<void> {
    if (this.sending) return;
    const { ask, told } = this.parts;
    const folder = folderOf(this.project());
    const { shown } = this;
    told.textContent = "";
    this.sending = true;
    const sent = folder !== null && this.send !== undefined && (await this.send((ask.dataset.says ?? "").replace("{project}", () => folder)).catch(() => false));
    this.sending = false;
    if (shown === this.shown) told.textContent = (sent ? ask.dataset.sent : ask.dataset.failed) ?? "";
  }
}

// The notes of the App inside Claude. None on a browser's page (its host lists the tools), whose journey draws them.
export function notesIn(doc: Document, bridge: Pick<HostBridge, "listTools" | "sendMessage">): BoardNotes | null {
  const [box, list, ask, told] = [doc.getElementById("notes"), doc.getElementById("notes-list"), doc.getElementById("ask-build") as HTMLButtonElement | null, doc.getElementById("asked")];
  return !bridge.listTools && box && list && ask && told ? new BoardNotes(doc, { box, list, ask, told }, bridge.sendMessage?.bind(bridge)) : null;
}
