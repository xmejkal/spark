// story: story-solder-on-a-perfboard
import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { AddSurfaceView } from "../src/add_surface_view";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { DEVELOPER, ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";
import { MAKER_MODE } from "../src/maker_mode";

// P1791: the add screen of a perfboard. Python's answer is the dry run of add-surface (`add-surface-preview`), and its Keep runs the write.
const tools: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;

class El {
  children: El[] = [];
  dataset: Record<string, string | undefined> = {};
  listeners: Record<string, Array<() => void>> = {};
  className = "";
  textContent = "";
  disabled = false;
  attrs = new Map<string, string>();
  constructor(public name: string) {}
  setAttribute(k: string, v: string) { this.attrs.set(k, v); }
  hasAttribute(k: string) { return this.attrs.has(k); }
  removeAttribute(k: string) { this.attrs.delete(k); }
  append(...c: Array<El | string>) { for (const x of c) { if (typeof x === "string") this.textContent += x; else this.children.push(x); } }
  replaceChildren(...c: El[]) { this.children = []; this.append(...c); }
  addEventListener(n: string, f: () => void) { (this.listeners[n] ??= []).push(f); }
  click() { this.listeners.click?.forEach((f) => f()); }
  all(): El[] { return [this, ...this.children.flatMap((c) => c.all())]; }
  find(cls: string): El[] { return this.all().filter((e) => e.className.split(" ").includes(cls)); }
}
const doc = { createElement: (n: string) => new El(n), importNode: () => new El("svg") } as unknown as Document;
// bun has no DOMParser: a fake one answers an svg element that parseSvg checks (the drawing itself is checked in Chrome)
const svgNs = "http://www.w3.org/2000/svg";
const parsing = (attrs: Array<{ name: string; value: string }>) => {
  (globalThis as unknown as { DOMParser: unknown }).DOMParser = class { parseFromString() { return { getElementsByTagName: () => [], documentElement: { localName: "svg", namespaceURI: svgNs, attributes: attrs, children: [] } }; } };
};

const WORDS = {
  refused: "Not passed on.", keep: "Keep", preview: "Preview", addSurfaceHeading: "Add a perfboard", addSurfaceLine: "Perfboard",
  addSurfaceSentence: "Spark adds one perfboard to this project's layout. Press Preview to see what it would add. Nothing is written until you press Keep.",
  addSurfaceKept: "Kept. A perfboard was added to your layout.",
};
const data = (more: Record<string, unknown> = {}) => ({ surface: { id: "perfboard", kind: "perfboard", record: "dfrobot-fit0193" }, name: "ProtoBoard Pro", tell: "Add the board dfrobot-fit0193 as the surface perfboard.", written: false, fingerprint: "f".repeat(64), ...more });
const answer = (more: Record<string, unknown> = {}, next: unknown[] = []): RunResult => ({ ok: true, structured: { op: "add-surface", status: "ok", data: data(more), next, problems: [], unchecked: [], notes: [] }, text: "" });

class Script implements OperationRunner {
  calls: Array<{ op: string; values: Record<string, unknown> }> = [];
  constructor(private reply: (op: string, values: Record<string, unknown>) => RunResult) {}
  available = () => true;
  onChanged = () => {};
  async run(op: string, values: Record<string, unknown>): Promise<RunResult> {
    this.calls.push({ op, values });
    return this.reply(op, values);
  }
}
const settle = async (n = 30) => { for (let i = 0; i < n; i++) await Promise.resolve(); };

function page(reply: (op: string, values: Record<string, unknown>) => RunResult = (op) => (op === "add-surface-preview" ? answer() : answer({ written: true, fingerprint: null })), mode = DEVELOPER) {
  const runner = new Script(reply);
  const root = new El("section");
  root.dataset = { ...WORDS };
  const views: Record<string, ToolView> = { "add-surface": new AddSurfaceView() };
  const screen: ToolScreen = new ToolScreen({ runner, tools, render: (state) => screen.viewFor(state.tool.name).paint(doc, root as unknown as HTMLElement, state, screen, tools), views, draw: () => {}, refused: WORDS.refused, mode });
  return { runner, root, screen };
}
const shown = async (p = page()) => { p.screen.open("add-surface", true); await settle(); return p; };

test("a preview draws the heading, the sentence, the perfboard's name, Preview and Keep, and no tell and no field", async () => {
  const p = await shown();
  expect(p.screen.state?.stage).toBe("preview");
  expect(p.root.find("add-surface-heading")[0].textContent).toBe("Add a perfboard");
  expect(p.root.find("add-surface-sentence")[0].textContent).toBe(WORDS.addSurfaceSentence);
  expect(p.root.find("add-surface-line")[0].children.map((c) => c.textContent)).toEqual(["Perfboard", "ProtoBoard Pro"]);
  expect(p.root.find("preview")[0].textContent).toBe("Preview");
  expect(p.root.find("keep")[0].textContent).toBe("Keep");
  const text = p.root.all().map((e) => e.textContent).join("|");
  expect(text).not.toContain("Add the board dfrobot-fit0193"); // the tell is for Claude
  expect(text).not.toContain("dfrobot-fit0193");
  expect(p.root.all().filter((e) => e.name === "input").length).toBe(0);
  expect(p.root.find("outcome").length).toBe(0); // no "Preview. spark answers: ok" strip, and no second Preview from the tool's form
  expect(p.root.all().filter((e) => e.name === "form").length).toBe(0);
  expect(p.root.all().filter((e) => e.name === "button").map((b) => b.textContent)).toEqual(["Preview", "Keep"]);
});

test("Preview runs the dry run again and Keep writes with the preview's fingerprint", async () => {
  const p = await shown();
  p.root.find("preview")[0].click();
  await settle();
  expect(p.runner.calls.filter((c) => c.op === "add-surface-preview").length).toBe(2);
  p.root.find("keep")[0].click();
  await settle();
  const write = p.runner.calls.filter((c) => c.op === "add-surface");
  expect(write.length).toBe(1);
  expect(write[0].values.seen).toBe("f".repeat(64));
});

test("a written answer draws the kept line from the shell, and no Keep", async () => {
  const p = await shown();
  p.root.find("keep")[0].click();
  await settle();
  expect(p.screen.state?.outcome).toBe("written");
  expect(p.root.find("add-surface-kept")[0].textContent).toBe(WORDS.addSurfaceKept);
  expect(p.root.find("keep").length).toBe(0);
});

test("P1809: a stale Keep draws the strip with Python's two lines above the new preview, though the page has no outcome line", async () => {
  const sentence = "Not kept. Your layout changed since this preview, so nothing was written.";
  const fix = "The new preview is below. Press Keep to write it.";
  const p = await shown(page((op) => (op === "add-surface" ? { ok: true, structured: { op, status: "problems", data: null, problems: [{ code: "changed_since_preview", sentence, fix }], unchecked: [] }, text: "" } : answer())));
  p.root.find("keep")[0].click();
  await settle();
  const strips = p.root.find("refusal-strip");
  expect([strips.length, strips[0].className.split(" ").includes("problems"), strips[0].children.map((c) => c.textContent)]).toEqual([1, true, [sentence]]);
  expect(p.root.find("refusal-fix").map((e) => e.textContent)).toEqual([fix]); // the fix is its own plain line under the strip
  expect(p.root.find("keep").length).toBe(1);
  expect(p.root.find("add-surface-line").length).toBe(1);
});

test("a refusal draws the refusal only", async () => {
  const p = await shown(page(() => ({ ok: true, structured: { op: "add-surface", status: "problems", data: null, problems: [{ sentence: "Not kept. Your layout changed since this preview, so nothing was written.", fix: null }], next: [] }, text: "" })));
  expect(p.root.find("add-surface-heading").length + p.root.find("keep").length + p.root.find("add-surface-line").length).toBe(0);
  expect(p.root.find("findings")[0].textContent).toBe("Not kept. Your layout changed since this preview, so nothing was written.");
});

// P1968: the preview shows the board that Keep adds, through parseSvg, and after Keep the step to the perfboard is a button.
const pictured = (op: string) => (op === "add-surface-preview" ? answer({ svg: "<svg/>" }) : answer({ written: true, fingerprint: null, svg: null }, [{ op: "show-layout", why: "Show the perfboard.", label: "Open the perfboard", pressable: true, values: { surface: "perfboard" } }]));

test("P1968: a preview with a picture draws it once and Keep is the main button", async () => {
  parsing([]);
  const p = await shown(page(pictured));
  expect(p.root.all().filter((e) => e.name === "svg").length).toBe(1);
  expect(p.root.find("keep")[0].className).toBe("keep main");
});

test("P1968: a picture that is unsafe or missing draws nothing and Keep is a plain button, the name line standing", async () => {
  parsing([{ name: "onload", value: "x()" }]);
  const unsafe = await shown(page(pictured));
  expect(unsafe.root.all().filter((e) => e.name === "svg").length).toBe(0);
  expect(unsafe.root.find("keep")[0].className).toBe("keep");
  expect(unsafe.root.find("add-surface-line").length).toBe(1);
  parsing([]);
  const none = await shown();
  expect(none.root.all().filter((e) => e.name === "svg").length).toBe(0);
  expect(none.root.find("keep")[0].className).toBe("keep");
});

test("P1968: after Keep the answer's show-layout step is a button that opens the perfboard", async () => {
  parsing([]);
  const p = await shown(page(pictured, MAKER_MODE)); // the maker mode makes a line card of a step with no view of its own: the view paints this one as a button
  p.root.find("keep")[0].click();
  await settle();
  expect(p.root.find("add-surface-kept").length).toBe(1);
  const buttons = p.root.all().filter((e) => e.name === "button").map((b) => b.textContent);
  expect(buttons).toContain("Open the perfboard");
  expect(p.root.find("add-surface-open").length).toBe(1);
  expect(p.root.find("line-card").length).toBe(0);
  const open = p.root.all().find((e) => e.name === "button" && e.textContent === "Open the perfboard")!;
  open.click();
  await settle();
  expect(p.screen.state?.tool.name).toBe("show-layout");
  expect(p.runner.calls.at(-1)).toMatchObject({ op: "show-layout", values: { surface: "perfboard" } });
});
