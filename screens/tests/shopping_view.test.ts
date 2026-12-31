// story: story-shopping-list
import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { ShoppingView } from "../src/shopping_view";
import { ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";
import { MAKER_MODE } from "../src/maker_mode";
import { doc, El } from "./fake_dom";

// P1901: the shopping list page, drawn from `shopping-list`'s answer; every sentence is Python's, the labels are the shell's.
const tools: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;
const WORDS: Record<string, string> = {
  refused: "The page could not reach spark: nothing ran.", busy: "Running…", home: "Home", shoppingPrint: "Print",
  shoppingBack: "Back to Needs", shoppingQty: "Qty", shoppingPart: "Part", shoppingMaker: "Maker, number", shoppingFor: "For", shoppingWhere: "Where to buy",
};
const LINE = "2 parts you own none of yet. Spark shows no prices: each link opens the seller's search for the part's number.";
const NOT_ON_LIST = "Not on this list: any resistor that the parts need, a breadboard and jumper wires. The breadboard sheet lists them after the build.";
const link = (seller: string, name: string, host: string, number: string | null, url: string) => ({ seller, name, host, number, url });
const ROWS = [
  { part: "led", kind: "part", name: "Red LED", maker: "kingbright", numbers: ["L-7113ID"], numbers_says: "L-7113ID", qty: 1, needs: ["light"], for: ["light (indicate status light)"], by_name_says: null,
    links: [link("tme", "TME", "tme.eu", "L-7113ID", "https://www.tme.eu/cz/katalog/?queryPhrase=L-7113ID")] },
  { part: "fb", kind: "board", name: "FireBeetle", maker: null, numbers: ["DFR0975", "DFR1145"], numbers_says: "one of DFR0975, DFR1145", qty: 1, needs: ["board", "spare"],
    for: ["board (compute microcontroller)", "spare (compute spare board)"], by_name_says: null,
    links: [link("gme", "GME", "gme.cz", "DFR0975", "https://www.gme.cz/vysledky-vyhledavani?q=DFR0975"), link("gme", "GME", "gme.cz", "DFR1145", "https://www.gme.cz/vysledky-vyhledavani?q=DFR1145")] },
];
const answer = (rows: unknown[], line = LINE) => ({ op: "shopping-list", status: "ok", next: [], data: { project: "lamp", title: "Shopping list for lamp", date: "2026-12-12", rows, sellers: ["tme", "gme"], unlinked: [],
  not_picked: [], not_on_list: NOT_ON_LIST, line, remarks: rows.length ? ["hadex is in your brief, and spark has no search link for it: search for the number there."] : [],
  arrival: rows.length ? "When a part arrives, say so." : "" } });
const done = (structured: Record<string, unknown>): RunResult => ({ ok: true, structured, text: "" });

class ScriptRunner implements OperationRunner {
  ops: string[] = [];
  constructor(private said: () => RunResult) {}
  available = () => true;
  onChanged = () => {};
  async run(op: string): Promise<RunResult> {
    this.ops.push(op);
    return op === "shopping-list" ? this.said() : done({ op, status: "ok", data: {}, next: [] });
  }
}
function page(rows: unknown[], line = LINE) {
  const runner = new ScriptRunner(() => done(answer(rows, line)));
  const root = new El("section");
  root.attached = true;
  root.dataset = { ...WORDS };
  let printed = 0;
  const views: Record<string, ToolView> = { "shopping-list": new ShoppingView(() => printed++) };
  const screen: ToolScreen = new ToolScreen({ runner, tools, views, mode: MAKER_MODE, draw: () => {}, refused: WORDS.refused,
    render: (state) => screen.viewFor(state.tool.name).paint(doc, root as unknown as HTMLElement, state, screen, tools) });
  return { runner, root, screen, printed: () => printed };
}
const settle = async () => { for (let i = 0; i < 20; i++) await Promise.resolve(); };
const button = (p: ReturnType<typeof page>, label: string) => p.root.all().filter((e) => e.name === "button" && e.textContent === label)[0];

test("the rows draw with Python's title and line, a link per seller with its host, both numbers of a board and the sentences under the table", async () => {
  const p = page(ROWS);
  p.screen.open("shopping-list", true);
  await settle();
  expect(p.root.find("shopping-title")[0].textContent).toBe("Shopping list for lamp");
  expect(p.root.find("shopping-line")[0].textContent).toBe(LINE);
  expect(p.root.find("shopping-row").map((e) => e.dataset.part)).toEqual(["led", "fb"]);
  const anchors = p.root.all().filter((e) => e.name === "a");
  expect(anchors.map((a) => a.attrs.get("href"))).toEqual(["https://www.tme.eu/cz/katalog/?queryPhrase=L-7113ID",
    "https://www.gme.cz/vysledky-vyhledavani?q=DFR0975", "https://www.gme.cz/vysledky-vyhledavani?q=DFR1145"]);
  expect(anchors.every((a) => a.attrs.get("target") === "_blank" && a.attrs.get("rel") === "noopener")).toBe(true);
  expect(p.root.find("shopping-number").map((e) => e.textContent)).toEqual(["L-7113ID", "DFR0975", "DFR1145"]);
  expect(p.root.find("shopping-hosts").map((e) => e.textContent)).toEqual(["(tme.eu)", "(gme.cz)", "(gme.cz)"]); // Python's host: the printed sheet says "TME (tme.eu)"
  expect(p.root.find("shopping-note").length).toBe(0);
  expect(p.root.find("shopping-one-of").map((e) => e.textContent)).toEqual(["one of DFR0975, DFR1145"]); // Python's words, only over several numbers
  expect(p.root.find("for").map((e) => e.textContent)).toEqual(["light (indicate status light)", "board (compute microcontroller), spare (compute spare board)"]);
  expect(p.root.find("shopping-not-on-list")[0].textContent).toBe(NOT_ON_LIST);
  expect(p.root.find("shopping-remark").map((e) => e.textContent)).toEqual(["hadex is in your brief, and spark has no search link for it: search for the number there."]);
  expect(p.root.find("shopping-arrival")[0].textContent).toBe("When a part arrives, say so.");
  expect(p.root.find("shopping-date")[0].textContent).toBe("2026-12-12");
});

test("Print calls the print it was given, and Back to Needs opens needs", async () => {
  const p = page(ROWS);
  p.screen.open("shopping-list", true);
  await settle();
  button(p, "Print").click();
  expect(p.printed()).toBe(1);
  button(p, "Back to Needs").click();
  await settle();
  expect(p.runner.ops).toContain("needs");
});

test("an empty list draws only the line and Back to Needs: no table, no Print", async () => {
  const p = page([], "No part is picked yet. Pick one for each need.");
  p.screen.open("shopping-list", true);
  await settle();
  expect(p.root.find("shopping-line")[0].textContent).toBe("No part is picked yet. Pick one for each need.");
  expect(p.root.all().filter((e) => e.name === "table").length).toBe(0);
  expect(p.root.find("shopping-not-on-list").length).toBe(0);
  expect(button(p, "Print")).toBeUndefined();
  expect(button(p, "Back to Needs")).toBeDefined();
});
