// The shopping list page (P1901): `shopping-list` as Python's line, a table of the parts to get (the count, the name, the maker, each number with
// its links, the needs, and a record's note under its row), then Python's sentences: what is not on the list, the remarks and the arrival line.
// Every sentence is Python's; the labels are the shell's `data-shopping-*`, and every text goes in by `textContent`. A link opens the seller's
// search in a new tab; a printed sheet keeps each link's short host instead (`shopping-hosts`, viewer.css's print rule). Print calls the print
// function given (the browser's own by default); Back to Needs opens `needs`, as the home's drawer button opens `drawer`.
import { paintScreen, type ListedTool, type ScreenState, type ToolScreen, type ToolView } from "./tool_screen";
import { elFor, rowsOf, text, valueOf } from "./view_parts";

const hostOf = (url: string): string => {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return "";
  }
};

export class ShoppingView implements ToolView {
  constructor(private print: () => void = () => window.print()) {}

  paint(doc: Document, root: HTMLElement, state: ScreenState, screen: ToolScreen, tools: readonly ListedTool[]): void {
    const words = root.dataset;
    const el = elFor(doc);
    const answer = state.answer;
    if (answer === null || answer.status !== "ok") return paintScreen(doc, root, state, screen, tools); // busy, a refusal or a could-not-run: the shell's own
    const button = (said: string, onClick: () => void, cls: string): HTMLButtonElement => {
      const made = el("button", said, cls);
      made.type = "button";
      made.addEventListener("click", onClick);
      return made;
    };
    root.replaceChildren();
    root.append(screen.toolbar(doc, words, state, tools));
    root.append(el("h2", (words.shoppingTitle ?? "{project}").replace("{project}", text(valueOf(answer, "project"))), "shopping-title"));
    root.append(el("p", text(valueOf(answer, "date")), "shopping-date print-only"));
    root.append(el("p", text(valueOf(answer, "line")), "shopping-line"));
    const rows = rowsOf(answer, "rows");
    if (rows.length > 0) {
      const table = el("table", undefined, "shopping-table");
      const head = el("tr");
      for (const key of ["shoppingQty", "shoppingPart", "shoppingMaker", "shoppingFor", "shoppingWhere"]) head.append(el("th", words[key] ?? ""));
      const thead = el("thead");
      thead.append(head);
      table.append(thead);
      for (const row of rows) {
        const body = el("tbody", undefined, "shopping-row");
        body.dataset.part = text(row.part);
        const first = el("tr");
        first.append(el("td", String(row.qty ?? ""), "qty"), el("td", text(row.name), "name"), el("td", text(row.maker), "maker"),
          el("td", (Array.isArray(row.needs) ? row.needs : []).map(String).join(", "), "for"), el("td"));
        body.append(first);
        if (text(row.by_name_says) !== "") body.append(this.wide(el, text(row.by_name_says), "shopping-by-name"));
        const links = Array.isArray(row.links) ? (row.links as Array<Record<string, unknown>>) : [];
        const numbers = Array.isArray(row.numbers) && row.numbers.length > 0 ? row.numbers.map(String) : [null];
        for (const number of numbers) {
          const line = el("tr", undefined, "shopping-links");
          const where = el("td", undefined, "where");
          for (const one of links.filter((l) => (l.number ?? null) === number)) {
            const a = el("a", text(one.name));
            a.setAttribute("href", text(one.url)); // a link the person opens, never a fetch: the bundle holds no `href=` (test_screens_contract)
            a.setAttribute("target", "_blank");
            a.setAttribute("rel", "noopener");
            where.append(a, el("span", hostOf(text(one.url)), "shopping-hosts"));
          }
          line.append(el("td"), el("td"), el("td", number ?? "", number === null ? undefined : "shopping-number"), el("td"), where);
          body.append(line);
        }
        if (text(row.note) !== "") body.append(this.wide(el, text(row.note), "shopping-note"));
        table.append(body);
      }
      root.append(table);
      root.append(el("p", text(valueOf(answer, "not_on_list")), "shopping-not-on-list"));
    }
    const remarks = valueOf(answer, "remarks");
    for (const remark of Array.isArray(remarks) ? remarks.map(String) : []) root.append(el("p", remark, "shopping-remark"));
    if (text(valueOf(answer, "arrival")) !== "") root.append(el("p", text(valueOf(answer, "arrival")), "shopping-arrival"));
    const bar = el("p", undefined, "shopping-buttons");
    if (rows.length > 0) bar.append(button(words.shoppingPrint ?? "", () => this.print(), "shopping-print"));
    bar.append(button(words.shoppingBack ?? "", () => screen.open("needs", true), "shopping-back"));
    root.append(bar);
  }

  // A row's line under its part, across the whole table: its note, or how it is searched.
  private wide(el: ReturnType<typeof elFor>, said: string, cls: string): HTMLElement {
    const line = el("tr");
    const cell = el("td", said, cls);
    cell.setAttribute("colspan", "5");
    line.append(cell);
    return line;
  }
}
