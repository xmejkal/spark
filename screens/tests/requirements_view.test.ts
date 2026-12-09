import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { viewOf } from "../src/envelope_view";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { previewOf, RequirementsView } from "../src/requirements_view";
import { ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";

const tools: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;
// The real answer of `requirements-preview` on p934-epaper (`python -m spark_mcp --web`), the path masked by the server.
const real = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "p1690", "p934-epaper-requirements-preview.json"), "utf8"));
const picture = (id: string): RunResult => ({ ok: true, structured: { op: "make-picture", status: "ok", data: { svg: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><g data-part="${id}"/></svg>`, view_box: [0, 0, 1, 1] } }, text: "" });

class El {
  children: El[] = [];
  parent: El | null = null;
  attrs = new Map<string, string>();
  dataset: Record<string, string | undefined> = {};
  listeners: Record<string, Array<() => void>> = {};
  className = "";
  textContent = "";
  disabled = false;
  focusedWith: unknown = null;
  classList = { add: (c: string) => void (this.className += " " + c) };
  constructor(public name: string) {}
  setAttribute(k: string, v: string) { this.attrs.set(k, v); }
  removeAttribute(k: string) { this.attrs.delete(k); }
  hasAttribute(k: string) { return this.attrs.has(k); }
  append(...c: Array<El | string>) { for (const x of c) { if (typeof x === "string") this.textContent += x; else { x.parent = this; this.children.push(x); } } }
  replaceChildren(...c: El[]) { this.children = []; this.append(...c); }
  addEventListener(n: string, f: () => void) { (this.listeners[n] ??= []).push(f); }
  click() { this.listeners.click?.forEach((f) => f()); }
  focus(options: unknown) { this.focusedWith = options ?? true; active.now = this; }
  all(): El[] { return [this, ...this.children.flatMap((c) => c.all())]; }
  find(cls: string): El[] { return this.all().filter((e) => e.className.split(" ").includes(cls)); }
}
// bun has no DOMParser: a picture is "unparsed", so its slot is the dashed one (the drawing itself is checked in Chrome)
(globalThis as unknown as { DOMParser: unknown }).DOMParser = class { parseFromString() { return { getElementsByTagName: () => [1] }; } };
const active: { now: El | null } = { now: null };
const doc = { createElement: (n: string) => new El(n), importNode: (n: El) => n, get activeElement() { return active.now; } } as unknown as Document;

class Script implements OperationRunner {
  calls: Array<{ op: string; values: Record<string, unknown> }> = [];
  constructor(private answer: (op: string, values: Record<string, unknown>) => RunResult | Promise<RunResult>) {}
  available = () => true;
  onChanged = () => {};
  async run(op: string, values: Record<string, unknown>): Promise<RunResult> {
    this.calls.push({ op, values });
    return this.answer(op, values);
  }
  of = (op: string) => this.calls.filter((c) => c.op === op);
}
const preview = (more: Record<string, unknown> = {}): RunResult => ({ ok: true, structured: real, text: "", ...more });
const WORDS = { refused: "Not passed on.", keep: "Keep", requirementsBoard: "Board", requirementsParts: "Parts", requirementsUnserved: "Not on the board", requirementsBuild: "Build the board", requirementsKeep: "Keep requirements.json", requirementsWritten: "Kept.", needsNoPicture: "No picture", needsUnsafe: "Not drawn" };

function page(answer: ConstructorParameters<typeof Script>[0] = (op, v) => (op === "make-picture" ? picture(String(v.part_id)) : preview())) {
  const runner = new Script(answer);
  const view = new RequirementsView();
  const root = new El("section");
  root.dataset = { ...WORDS };
  const views: Record<string, ToolView> = { requirements: view };
  const screen: ToolScreen = new ToolScreen({ runner, tools, render: (state) => screen.viewFor(state.tool.name).paint(doc, root as unknown as HTMLElement, state, screen, tools), views, draw: () => {}, refused: WORDS.refused });
  return { runner, view, root, screen };
}
const settle = async (n = 30) => { for (let i = 0; i < n; i++) await Promise.resolve(); };
const shown = async (p = page()) => { p.screen.open("requirements"); await p.screen.submit({}); await settle(); return p; };

test("the rows come from the preview's data, in its words", async () => {
  const p = await shown();
  expect(p.root.find("board").map((r) => r.children[1].textContent)).toEqual(["firebeetle2-esp32c6"]);
  expect(p.root.find("part").map((r) => r.children[1].textContent)).toEqual(["epaper-2in9-bwr-mh-et-live"]);
  expect(p.root.find("unserved").map((r) => [r.children[0].textContent, r.children[1].textContent])).toEqual(real.data.unserved.map((u: { need: string; why: string }) => [u.need, u.why]));
  expect(p.runner.of("make-picture").map((c) => c.values.part_id)).toEqual(["firebeetle2-esp32c6", "epaper-2in9-bwr-mh-et-live"]);
  expect(previewOf(viewOf({ ...real, status: "problems" }, []))).toBeNull();
});

test("Keep shows only on an ok preview, and runs the write with the preview's values", async () => {
  const p = await shown();
  expect(p.root.find("keep").length).toBe(1);
  expect(p.root.find("keep")[0].textContent).toBe("Keep requirements.json");
  p.root.find("keep")[0].click();
  await settle();
  expect(p.runner.of("requirements").length).toBe(1);

  const bad = await shown(page((op) => (op === "requirements-preview" ? preview({ structured: { ...real, status: "problems", problems: [{ sentence: "no board" }] } }) : picture("x"))));
  expect(bad.root.find("keep").length).toBe(0);
  expect(bad.root.find("part").length).toBe(0);
  expect(bad.root.find("findings")[0].textContent).toBe("no board");
});

test("a picture that comes back after another open writes nothing", async () => {
  let release: (r: RunResult) => void = () => {};
  const p = page((op, v) => (op === "make-picture" ? new Promise<RunResult>((r) => (release = r)) : preview()));
  p.screen.open("requirements");
  void p.screen.submit({});
  await settle();
  p.screen.open("show-flow"); // the screen is gone
  release(picture("firebeetle2-esp32c6"));
  await settle();
  expect(p.view.pictures.pictures.has("firebeetle2-esp32c6")).toBe(false);
  expect(p.runner.of("make-picture").length).toBe(1); // and the next part is not asked for
});

test("a refused picture shows the shell's no-picture label, never the finding", async () => {
  const p = await shown(page((op) => (op === "make-picture" ? { ok: true, structured: { op: "make-picture", status: "problems", problems: [{ sentence: "no maker gave a picture: a, b, c" }] }, text: "" } : preview())));
  const slots = p.root.find("picture");
  expect(slots.length).toBeGreaterThan(0);
  for (const slot of slots) expect(slot.textContent).toBe("No picture");
});

test("the busy flag clears after a load that throws", async () => {
  const p = page((op) => { if (op === "make-picture") throw new Error("boom"); return preview(); });
  p.screen.open("requirements");
  await expect(p.screen.submit({})).rejects.toThrow("boom");
  expect(p.view.loading).toBe(false);
});

test("focus lands on the preview and stays through the redraws, and a redraw does not take it from the Keep button", async () => {
  active.now = null;
  const p = await shown();
  const [section] = p.root.find("requirements-preview");
  expect(section.attrs.get("tabindex")).toBe("-1");
  expect(active.now).toBe(section); // the last redraw's box, not the first one's
  const keep = p.root.find("keep")[0];
  active.now = keep; // the person moved on to Keep
  p.view.paint(doc, p.root as unknown as HTMLElement, p.screen.state!, p.screen, tools); // a redraw
  expect(active.now).toBe(keep);
});

const keptAnswer = (): RunResult => ({ ok: true, structured: { ...real, data: { ...real.data, written: true } }, text: "" });

test("Build the board shows only after an ok written Keep, and it ends on build-board's yes stage", async () => {
  const p = await shown(page((op, v) => (op === "make-picture" ? picture(String(v.part_id)) : op === "requirements" ? keptAnswer() : preview())));
  expect(p.root.find("requirements-build").length).toBe(0); // before the Keep
  p.root.find("keep")[0].click();
  await settle();
  expect(p.screen.state?.outcome).toBe("written");
  expect(p.root.find("written")[0].attrs.get("tabindex")).toBe("-1"); // the kept line takes the focus, once
  expect(active.now).toBe(p.root.find("written")[0]);
  const [build] = p.root.find("requirements-build");
  expect(build.textContent).toBe("Build the board");
  build.click();
  await settle();
  expect([p.screen.state?.tool.name, p.screen.state?.stage]).toEqual(["build-board", "yes"]);
  expect(p.screen.state?.card?.values).toBe(""); // `{}` was submitted: no value in the card
  expect(p.runner.of("build-board").length).toBe(0); // and nothing ran before the yes
});

test("no Build the board for a server that does not list build-board", async () => {
  const bare = tools.filter((tool) => tool.name !== "build-board");
  const runner = new Script((op, v) => (op === "make-picture" ? picture(String(v.part_id)) : preview()));
  const view = new RequirementsView();
  const root = new El("section");
  root.dataset = { ...WORDS };
  const screen: ToolScreen = new ToolScreen({ runner, tools: bare, render: (state) => screen.viewFor(state.tool.name).paint(doc, root as unknown as HTMLElement, state, screen, bare), views: { requirements: view }, draw: () => {}, refused: "" });
  screen.open("requirements");
  await screen.submit({});
  await settle();
  root.find("keep")[0].click();
  await settle();
  expect(root.find("requirements-build").length).toBe(0);
});

test("P1696: a Keep refused as changed since the preview shows the refusal's words and the new preview with its Keep, and nothing is written", async () => {
  const words = "Not kept. requirements.json, its picks or your drawer changed since this preview, so nothing was written. The new preview is below. Press Keep to write it.";
  const stale = { ok: true, structured: { op: "requirements", status: "problems", data: null, problems: [{ code: "changed_since_preview", sentence: words.split(". The new")[0] + ".", fix: "The new preview is below. Press Keep to write it." }], unchecked: [] }, text: "" } as RunResult;
  const p = page((op, v) => (op === "make-picture" ? picture(String(v.part_id)) : op === "requirements" ? stale : preview({ structured: { ...real, data: { ...real.data, fingerprint: "a".repeat(64) } } })));
  p.screen.open("requirements");
  await p.screen.submit({});
  await settle();
  p.root.find("keep")[0].click();
  await settle();
  expect(p.runner.of("requirements").map((c) => c.values)).toEqual([{ seen: "a".repeat(64) }]);
  expect(p.runner.of("requirements-preview").length).toBe(2);
  expect(p.root.find("refusal")[0].textContent).toBe(words); // the page's own refusal style (red, #journey .refusal), not the plain findings line
  expect(p.root.find("findings").length).toBe(0);
  expect(p.root.find("keep").length).toBe(1);
  expect(p.root.find("part").length).toBe(1);
});
