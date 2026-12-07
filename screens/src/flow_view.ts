// The home (P1732): the view of `show-flow` in the maker mode. It draws what the answer says of where the project stands: its title, one row
// for each station (its mark, name, status word and note), the NOW sentence and the one step as a button. It holds no sentence and computes
// nothing: the station's `name`, `shown_mark`, `word` and `note_says` and the now's `says` and `button_says` are Python's (`guide.with_words`,
// `show_flow.with_command`), and the labels are the shell's `data-home-*`. A step whose op has a view of its own is a button that opens that view
// and sends it at once; any other step is a line card.
import { elFor, isObj, lineCard, objOf, text, valueOf } from "./view_parts";
import type { ListedTool, ScreenState, ToolScreen, ToolView } from "./tool_screen";

export class FlowView implements ToolView {
  paint(doc: Document, root: HTMLElement, state: ScreenState, screen: ToolScreen, _tools: readonly ListedTool[]): void {
    const words = root.dataset;
    const el = elFor(doc);
    root.replaceChildren();
    if (state.refusal !== null) root.append(el("p", state.refusal, "refusal"));
    const answer = state.answer;
    if (answer === null) {
      if (state.stage === "busy") root.append(el("p", words.busy ?? "", "status"));
      return;
    }
    const title = valueOf(answer, "title");
    if (typeof title === "string" && title !== "") root.append(el("h2", title, "home-title"));
    const guide = objOf(answer, "guide");
    const stations = Array.isArray(guide.stations) ? guide.stations.filter(isObj) : [];
    // The station line is the published page's markup (`page_sections.StationsHtmlLine`), drawn from the answer's own words and styled by the one shared file (stations.css).
    const list = el("ol", undefined, "stations");
    list.setAttribute("aria-label", words.homeStations ?? "");
    const item = (cls: string | undefined, mark: string, name: string, said: string, note: string): HTMLElement => {
      const li = el("li", undefined, cls);
      const markEl = el("span", mark, "mark");
      if (mark !== "") markEl.setAttribute("aria-hidden", "true");
      li.append(markEl, el("span", name, "name"), el("span", said, "clip"));
      if (note !== "") li.append(el("span", note, "note"));
      return li;
    };
    for (const station of stations) {
      const li = item(undefined, text(station.shown_mark), text(station.name), text(station.said), text(station.note_says));
      li.dataset.phase = text(station.phase);
      li.dataset.place = text(station.place);
      if (station.place === "now") li.setAttribute("aria-current", "step");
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
      const said = button && text(now.button_says) !== "" ? text(now.button_says) : text(now.says); // a screen that draws the button says "use the button"
      const box = el("div", undefined, "now");
      const head = el("p");
      head.append(el("strong", text(now.heading)));
      const next = el("p", undefined, "next");
      next.append(el("strong", words.homeNext ?? ""), " " + said);
      box.append(head, next);
      if (text(now.design_checks) !== "") box.append(el("p", text(now.design_checks), "design-checks"));
      root.append(box);
    }
    if (text(guide.no_open_phase) !== "") root.append(el("p", text(guide.no_open_phase), "no-open-phase"));
    if (step !== null) {
      if (button) {
        const go = el("button", step.why, "home-step");
        go.type = "button";
        go.addEventListener("click", () => screen.open(step.op, true));
        root.append(go);
      } else root.append(lineCard(el, words, step));
    }
    const dev = el("a", words.homeDev ?? "", "home-dev");
    dev.setAttribute("href", "?dev");
    root.append(dev);
  }
}
