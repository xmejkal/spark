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
    const list = el("ol", undefined, "stations");
    list.setAttribute("aria-label", words.homeStations ?? "");
    for (const station of stations) {
      const item = el("li", undefined, "station " + text(station.place));
      item.dataset.phase = text(station.phase);
      if (station.place === "now") item.setAttribute("aria-current", "step");
      const mark = el("span", text(station.shown_mark), "mark");
      mark.setAttribute("aria-hidden", "true");
      item.append(mark, el("span", text(station.name), "name"), el("span", text(station.word), "word"));
      if (text(station.note_says) !== "") item.append(el("span", text(station.note_says), "note"));
      list.append(item);
    }
    if (stations.length > 0) root.append(list);

    const step = answer.steps[0] ?? null;
    const button = step !== null && step.button && screen.hasOwnView(step.op);
    const now = isObj(guide.now) ? guide.now : null;
    if (now !== null) {
      const said = button && text(now.button_says) !== "" ? text(now.button_says) : text(now.says); // a screen that draws the button says "use the button"
      const box = el("div", undefined, "home-now");
      box.append(el("span", words.homeNow ?? "", "label"), el("p", said, "says"));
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
