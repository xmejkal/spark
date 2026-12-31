// A board of an app's flow: a column per stage, a doing and a done half where the stage is split, a dot on each card that says who is on it, and
// the last events. It draws any answer whose `data` holds `stages` (flow.summary's shape) and `board` ({split, live}): `live` names the read that
// answers who is working now ({working, events}), which the page asks every few seconds, with `values` when `board` says them, such as the app that the
// board is of. `plain` says that the items are no numbered cards that somebody takes, such as the stories of the notes: each is its title alone.
// An item with `opens` ({tool, values}) is a button that goes to the answer of that tool. Card titles and names go in by `textContent`.
import { viewOf, type EnvelopeView } from "./envelope_view";
import { ended, YES_TO_KEY, type OperationRunner } from "./operation_runner";
import { elFor, isObj, objOf, rowsOf, text, valueOf, type Obj } from "./view_parts";

export const POLL_MS = 3000;
const BOARD_EVERY = 20; // polls between two reads of the whole board, which may cost the app a call outside this Mac
export const LOST_AFTER = 3; // failed polls in a row before the page says that it no longer follows
const SHOWN = 3; // cards of a stage that is not worked in, before "and N more"

export interface Run { who: string; state: string; at: string; }
export interface Card { id: string; title: string; waiting: boolean; done: boolean; opens: { tool: string; values: Obj } | null; }
export type Open = (tool: string, values: Obj) => Promise<string | null>; // the sentence of a refusal, or null
export interface Column { stage: string; count: number; limit: number | null; over: boolean; split: boolean; queue: boolean; cards: Card[]; note: string; }
export interface Board { columns: Column[]; notices: string[]; live: string | null; values: Obj; plain: boolean; }
export interface Live { working: Record<string, Run>; events: Obj[]; lost: boolean; board: Board | null; ended?: string; }

// What the page has heard since an answer was drawn, by that answer.
export const LIVE = new WeakMap<EnvelopeView, Live>();
interface Pressed { busy: boolean; refusal: string; show(): void; }
const PRESSED = new WeakMap<EnvelopeView, Map<string, Pressed>>(); // the presses on the cards of an answer, kept while live news draws the board again

function opensOf(said: unknown): Card["opens"] {
  if (!isObj(said) || typeof said.tool !== "string" || !said.tool) return null;
  const { [YES_TO_KEY]: _, ...values } = isObj(said.values) ? said.values : {}; // the person's yes comes from their own press, never from an answer
  return { tool: said.tool, values };
}

export function boardOf(answer: EnvelopeView): Board | null {
  if (!answer.data) return null;
  const said = objOf(answer, "board");
  const stages = rowsOf(answer, "stages");
  if (stages.length === 0 || !Array.isArray(said.split)) return null;
  const split = said.split.map(String);
  const moves = rowsOf(answer, "can_move");
  const columns = stages.map((stage, at): Column => {
    const name = text(stage.stage) || "No stage";
    const cards = (Array.isArray(stage.items) ? stage.items : []).filter(isObj)
      .map((item) => ({ id: String(item.id), title: text(item.title), waiting: !!item.waiting, done: item.done === true, opens: opensOf(item.opens) }));
    const move = moves.find((m) => m.into === name);
    const ids = move && Array.isArray(move.ids) ? move.ids.map((id) => "#" + String(id)).join(", ") : "";
    const free = move && typeof move.free === "number" ? `${move.free} free. ` : "";
    return { stage: name, count: typeof stage.count === "number" ? stage.count : cards.length, limit: typeof stage.limit === "number" ? stage.limit : null,
      over: stage.over === true, split: split.includes(name), queue: !split.includes(name) && (at === 0 || at === stages.length - 1),
      cards, note: ids ? `${free}Can take ${ids} from ${text(move!.from)}.` : "" };
  });
  const notices = rowsOf(answer, "finish_first").map((o) => `Finish first: ${text(o.stage) || "waiting on you"} holds ${String(o.held)}, the limit is ${String(o.limit)}.`);
  const asked = valueOf(answer, "waits_on_you");
  if (Array.isArray(asked) && asked.length > 0) notices.push(`${asked.length} open questions wait on you.`);
  return { columns, notices, live: typeof said.live === "string" && said.live ? said.live : null, values: isObj(said.values) ? said.values : {}, plain: said.plain === true };
}

export type Dot = "on" | "stop" | "you" | "idle";
export function dotOf(card: Card, run: Run | undefined): { kind: Dot; words: string } {
  if (run?.state === "working") return { kind: "on", words: `${run.who} is working` };
  if (run?.state === "failed") return { kind: "stop", words: `${run.who} stopped with an error` };
  if (card.waiting) return { kind: "you", words: "waits on you" };
  return { kind: "idle", words: card.done ? "waits to be pulled" : "nobody on it" };
}

const clock = (at: unknown): string => {
  const when = new Date(text(at));
  return Number.isNaN(when.getTime()) ? "" : when.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) + " · ";
};
export const eventWords = (event: Obj): string => `${clock(event.at)}${text(event.who)} ${text(event.verb)} on card ${text(event.subject)}`;

export function paintBoard(doc: Document, answer: EnvelopeView, first: Board, open?: Open): HTMLElement {
  const el = elFor(doc);
  const live = LIVE.get(answer);
  const board = live?.board ?? first;
  const root = el("div", undefined, "board-view");
  if (live?.ended) root.append(el("p", live.ended, "outcome could-not-run"));
  for (const notice of board.notices) root.append(el("p", notice, "board-notice"));
  if (live?.lost) root.append(el("p", "Live updates stopped. Reload the page.", "outcome could-not-run"));
  if (live && live.events.length > 0) {
    const events = el("ul", undefined, "board-events");
    events.setAttribute("aria-live", "polite");
    for (const event of [...live.events].reverse()) events.append(el("li", eventWords(event)));
    root.append(events);
  }
  const card = (column: Column, c: Card): HTMLElement => {
    const made = el("article", undefined, "board-card");
    const { opens } = c, title = el("strong", c.title);
    title.title = c.title; // three lines are shown, the whole title on hover
    if (!board.plain) made.append(el("span", "Card " + c.id, "board-id"));
    if (open && opens) {
      const press = el("button", undefined, "board-open"), refusal = el("p", undefined, "refusal");
      const pressed = PRESSED.get(answer) ?? new Map<string, Pressed>(), now = pressed.get(c.id) ?? { busy: false, refusal: "", show: () => {} };
      PRESSED.set(answer, pressed.set(c.id, now));
      now.show = () => void ((press.disabled = now.busy), (refusal.textContent = now.refusal));
      refusal.setAttribute("role", "status");
      press.append(title);
      press.addEventListener("click", async () => {
        Object.assign(now, { busy: true, refusal: "" }); // the answer can take seconds
        now.show();
        const said = await open(opens.tool, opens.values);
        Object.assign(now, { busy: false, refusal: said ?? "" });
        now.show(); // on the newest drawing
      });
      now.show();
      made.append(press, refusal);
    } else made.append(title);
    if (!column.queue && !board.plain) {
      const dot = dotOf(c, live?.working[c.id]);
      made.append(el("span", dot.words, "board-dot " + dot.kind));
    }
    return made;
  };
  const columns = el("div", undefined, "board-columns");
  for (const column of board.columns) {
    const section = el("section", undefined, "board-column" + (column.over ? " over" : "") + (column.cards.length === 0 ? " empty" : column.split ? " split" : ""));
    section.append(el("h3", column.stage), el("span", column.limit === null ? String(column.count) : `${column.count} of ${column.limit}`, "board-count"));
    if (column.note) section.append(el("p", column.note, "board-note"));
    const halves = el("div", undefined, "board-halves");
    const groups: Array<[string, Card[]]> = column.cards.length === 0 ? [] : column.split
      ? [["Doing", column.cards.filter((c) => !c.done)], ["Done", column.cards.filter((c) => c.done)]]
      : [["", column.queue ? column.cards.slice(0, SHOWN) : column.cards]];
    for (const [name, cards] of groups) {
      const half = el("div", undefined, "board-half");
      if (name) half.append(el("h4", `${name} · ${cards.length}`));
      for (const c of cards) half.append(card(column, c));
      halves.append(half);
    }
    if (groups.length > 0) section.append(halves); // a stage with no card is one line, so that the cards are in sight
    if (column.queue && column.count > SHOWN) section.append(el("p", `and ${column.count - SHOWN} more`, "board-more"));
    columns.append(section);
  }
  root.append(columns);
  return root;
}

let turns = 0; // only the newest follow goes on: a second Run of the same screen ends the first

// Ask `live` every few seconds while the screen of `answer` is shown, and read the board again when something happened and now and then.
export async function follow(tool: string, answer: EnvelopeView, runner: OperationRunner, isCurrent: () => boolean, redraw: () => void,
  sleep: () => Promise<unknown> = () => new Promise((done) => setTimeout(done, POLL_MS))): Promise<void> {
  const first = boardOf(answer);
  if (!first?.live) return;
  const turn = ++turns;
  let heard: Live = { working: {}, events: [], lost: false, board: null };
  let failed = 0;
  for (let poll = 0; turn === turns && isCurrent(); poll++) {
    const ran = await runner.run(first.live, first.values);
    if (turn !== turns || !isCurrent()) return;
    const next: Live = { ...heard };
    const said = ran.ok ? viewOf(ran.structured, []) : null;
    if (said?.status === "ok") { // an answer with a problem is no news, as on a live card
      Object.assign(next, { working: objOf(said, "working") as unknown as Record<string, Run>, events: rowsOf(said, "events"), lost: false });
      failed = 0;
    } else if (++failed >= LOST_AFTER) next.lost = true;
    const happened = poll > 0 && JSON.stringify(next.events) !== JSON.stringify(heard.events);
    if (happened || (poll > 0 && poll % BOARD_EVERY === 0)) {
      const again = await runner.run(tool, first.values);
      if (turn !== turns || !isCurrent()) return;
      if (again.ok) next.board = boardOf(viewOf(again.structured, [])) ?? next.board;
    }
    next.ended = ended(ran) ?? undefined;
    if (JSON.stringify(next) !== JSON.stringify(heard)) {
      heard = next;
      LIVE.set(answer, heard);
      redraw();
    }
    if (next.ended) return;
    await sleep();
  }
}
