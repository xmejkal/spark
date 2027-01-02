// The home (P1732): the view of `show-flow` in the maker mode. It draws what the answer says of where the project stands: its title, its goal (P1257), one row
// for each station (its mark, name, status word and note), the NOW sentence and the one step as a button. It holds no sentence and computes
// nothing: the station's `name`, `shown_mark`, `word` and `note_says` and the now's `says` and `heading` are Python's, in the page's own words (`says_on_page` and `heading_on_page` put in their place by the server, P1733) (`guide.with_words`,
// `flow_reading.with_command`), and the labels are the shell's `data-home-*`. A step whose op has a view of its own is a button that opens that view
// and sends it at once (a station that holds a pressed step is a button too, P1770, and its last line is the step's label, P1831); any other step is a line card.
// story: story-one-next-step
// story: story-see-what-comes-next
import { elFor, isObj, lineCard, objOf, text, valueOf } from "./view_parts";
import { stepOf } from "./envelope_view";
import { loadPage, OPEN_TOOL, openProject } from "./projects_view";
import { developerLink, type ListedTool, type ScreenState, type ToolScreen, type ToolView } from "./tool_screen";

export class FlowView implements ToolView {
  constructor(private reload = loadPage) {}

  paint(doc: Document, root: HTMLElement, state: ScreenState, screen: ToolScreen, tools: readonly ListedTool[]): void {
    const words = root.dataset;
    const el = elFor(doc);
    root.replaceChildren();
    // P1794: a could-not-run show-flow came as an error; its envelope (`partial`) still holds the home
    const answer = state.answer ?? (Array.isArray(objOf(state.partial ?? null, "guide").stations) ? state.partial! : null);
    if (answer === null && state.refusal !== null) root.append(el("p", state.refusal, "refusal"));
    if (answer === null) {
      if (state.stage === "busy") root.append(el("p", words.busy ?? "", "status"));
      return;
    }
    const title = valueOf(answer, "title");
    if (typeof title === "string" && title !== "") root.append(el("h2", title, "home-title"));
    const goal = valueOf(answer, "goal"); // P1257: the brief's goal as the person wrote it, under the title
    if (typeof goal === "string" && goal !== "") root.append(el("p", goal, "home-goal"));
    const guide = objOf(answer, "guide");
    const stations = Array.isArray(guide.stations) ? guide.stations.filter(isObj) : [];
    // The station line is the published page's markup (`page_sections.StationsHtmlLine`), drawn from the answer's own words and styled by the one shared file (stations.css).
    const list = el("ol", undefined, "stations");
    list.setAttribute("aria-label", words.homeStations ?? "");
    const listed = tools.map((tool) => tool.name);
    // A station that holds a step the server pressed (P1770) is one button that opens the step's tool, as the home's own button does; the view decides nothing.
    const item = (cls: string | undefined, mark: string, name: string, said: string, note: string, held?: unknown): HTMLElement => {
      const li = el("li", undefined, cls);
      const markEl = el("span", mark, "mark");
      if (mark !== "") markEl.setAttribute("aria-hidden", "true");
      const parts = [markEl, el("span", name, "name"), el("span", said, "clip")];
      if (note !== "") parts.push(el("span", note, "note"));
      const press = isObj(held) ? stepOf(held, listed) : null;
      if (press !== null && press.button) {
        parts.push(el("span", press.label, "station-go")); // P1831: where the press leads, in Python's words
        const go = el("button", undefined, "station-step");
        go.type = "button";
        go.append(...parts);
        go.addEventListener("click", () => screen.open(press.op, true, press.values));
        li.append(go);
      } else li.append(...parts);
      return li;
    };
    for (const station of stations) {
      const li = item(undefined, text(station.shown_mark), text(station.name), text(station.said), text(station.note_says), station.step);
      li.dataset.phase = text(station.phase);
      li.dataset.place = text(station.place);
      if (station.place === "now") li.setAttribute("aria-current", "step");
      list.append(li);
    }
    if (isObj(guide.perfboard)) {
      const board = guide.perfboard; // the Perfboard station follows the nine, dashed by its place (later), and is no greyed step
      const li = item(undefined, "", text(board.name), text(board.said), text(board.note_says), board.step);
      li.dataset.board = text(board.key);
      li.dataset.place = text(board.place);
      list.append(li);
    }
    for (const built of Array.isArray(guide.unbuilt) ? guide.unbuilt.filter(isObj) : []) {
      const li = item("unbuilt", "", text(built.name), " " + text(built.said), "");
      li.dataset.unbuilt = text(built.key);
      list.append(li);
    }
    if (stations.length > 0) root.append(list);

    const step = answer.steps[0] ?? null;
    const button = step !== null && step.button && screen.hasOwnView(step.op);
    const now = isObj(guide.now) ? guide.now : null;
    if (now !== null) {
      const box = el("div", undefined, "now");
      const head = el("p");
      head.append(el("strong", text(now.heading)));
      const next = el("p", undefined, "next");
      next.append(el("strong", words.homeNext ?? ""), " " + text(now.says));
      box.append(head, next);
      if (text(now.design_checks) !== "") box.append(el("p", text(now.design_checks), "design-checks"));
      if (text(now.open_questions) !== "") box.append(el("p", text(now.open_questions), "open-questions")); // P1118
      root.append(box);
    }
    if (text(guide.no_open_phase) !== "") root.append(el("p", text(guide.no_open_phase), "no-open-phase"));
    if (step !== null) {
      if (button) {
        const go = el("button", step.label, "home-step");
        go.type = "button";
        go.addEventListener("click", () => screen.open(step.op, true, step.values));
        root.append(go);
      } else root.append(lineCard(el, words, step));
    }
    // P1769: the store screen is no journey step, so it is a button beside the developer link, and opens the `drawer` tool as the step's button does
    const drawer = el("button", words.homeDrawer ?? "", "home-drawer");
    drawer.type = "button";
    drawer.addEventListener("click", () => screen.open("drawer", true));
    root.append(drawer);
    if (listed.includes(OPEN_TOOL)) { // spark's own window: back to the list of projects
      const all = el("button", words.homeProjects ?? "", "home-projects");
      all.type = "button";
      const said = el("p", undefined, "refusal");
      all.addEventListener("click", () => void openProject(screen.runner, null, said, this.reload, screen.refused));
      root.append(all, said);
    }
    root.append(developerLink(doc, words.homeDev ?? ""));
  }
}
