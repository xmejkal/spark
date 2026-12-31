// story: story-keep-my-picks-on-the-page
import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { viewOf } from "../src/envelope_view";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { previewOf, RequirementsView } from "../src/requirements_view";
import { ToolScreen, type ListedTool, type Mode, type ToolView } from "../src/tool_screen";
import { MAKER_MODE } from "../src/maker_mode";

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
  after(...c: El[]) { const list = this.parent!.children; for (const x of c) x.parent = this.parent; list.splice(list.indexOf(this) + 1, 0, ...c); }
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
const WORDS = { refused: "Not passed on.", keep: "Keep", requirementsBoard: "Board", requirementsParts: "Parts", requirementsUnserved: "Not on the board", requirementsBuild: "Build the board", requirementsKeep: "Keep requirements.json", requirementsRemove: "Remove", requirementsMine: "It is mine", requirementsWritten: "Kept.", needsNoPicture: "No picture", needsUnsafe: "Not drawn", preview: "Preview", homeDev: "For developers" };

function page(answer: ConstructorParameters<typeof Script>[0] = (op, v) => (op === "make-picture" ? picture(String(v.part_id)) : preview()), mode?: Mode, listed = tools) {
  const runner = new Script(answer);
  const view = new RequirementsView();
  const root = new El("section");
  root.dataset = { ...WORDS };
  const views: Record<string, ToolView> = { requirements: view };
  const screen: ToolScreen = new ToolScreen({ runner, tools: listed, render: (state) => screen.viewFor(state.tool.name).paint(doc, root as unknown as HTMLElement, state, screen, listed), views, draw: () => {}, refused: WORDS.refused, mode });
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

for (const [name, mode] of [["developer", undefined], ["maker", MAKER_MODE]] as const) {
  test(`P1696, P1809: on the ${name}'s page a Keep refused as changed since the preview shows the strip with Python's two lines above the new preview and its Keep, and nothing is written`, async () => {
    const sentence = "Not kept. requirements.json, its picks or your drawer changed since this preview, so nothing was written.";
    const fix = "The new preview is below. Press Keep to write it.";
    const stale = { ok: true, structured: { op: "requirements", status: "problems", data: null, problems: [{ code: "changed_since_preview", sentence, fix }], unchecked: [] }, text: "" } as RunResult;
    const p = page((op, v) => (op === "make-picture" ? picture(String(v.part_id)) : op === "requirements" ? stale : preview({ structured: { ...real, data: { ...real.data, fingerprint: "a".repeat(64) } } })), mode);
    p.screen.open("requirements");
    await p.screen.submit({});
    await settle();
    p.root.find("keep")[0].click();
    await settle();
    expect(p.runner.of("requirements").map((c) => c.values)).toEqual([{ seen: "a".repeat(64), yes_to: "requirements" }]);
    expect(p.runner.of("requirements-preview").length).toBe(2);
    const strips = p.root.find("refusal-strip");
    expect(strips.length).toBe(1); // one strip: no second refusal line
    expect([strips[0].className.split(" ").includes("problems"), strips[0].children.map((c) => c.textContent)]).toEqual([true, [sentence]]); // red, and the sentence only
    expect(p.root.find("refusal-fix").map((e) => e.textContent)).toEqual([fix]); // the fix under it, outside the box
    expect(p.root.all().some((e) => e.className.split(" ").includes("outcome") && !e.className.split(" ").includes("refusal-strip"))).toBe(false); // no green "spark answers: ok" line
    expect(p.root.find("findings").length).toBe(0);
    expect(p.root.find("keep").length).toBe(1);
    expect(p.root.find("part").length).toBe(1);
    const order = p.root.all();
    const previewButton = order.find((e) => e.name === "button" && e.textContent === "Preview");
    expect(order.indexOf(strips[0])).toBeLessThan(order.indexOf(p.root.find("refusal-fix")[0]));
    expect(order.indexOf(p.root.find("refusal-fix")[0])).toBeLessThan(order.indexOf(previewButton!)); // the strip and its fix come before the Preview button
  });
}

test("P1809: a refused Keep whose new preview has problems draws the strip and the red outcome line, and no Keep", async () => {
  const sentence = "Not kept. Your picks changed since this preview, so nothing was written.";
  const stale = { ok: true, structured: { op: "requirements", status: "problems", data: null, problems: [{ code: "changed_since_preview", sentence, fix: "The new preview is below. Press Keep to write it." }], unchecked: [] }, text: "" } as RunResult; // Python's PAGE_FIX
  let n = 0;
  const p = page((op, v) => (op === "make-picture" ? picture(String(v.part_id)) : op === "requirements" ? stale : preview({ structured: { ...real, status: ++n > 1 ? "problems" : "ok", data: { ...real.data, fingerprint: "a".repeat(64) } } })));
  p.screen.open("requirements");
  await p.screen.submit({});
  await settle();
  p.root.find("keep")[0].click();
  await settle();
  const strips = p.root.find("refusal-strip");
  expect(strips.length).toBe(1);
  expect(strips[0].children.map((c) => c.textContent)).toEqual([sentence]); // no Keep is drawn, so the fix "Press Keep" is left out
  expect(texts(p.root)).not.toContain("Press Keep");
  expect(p.root.find("outcome").map((e) => [e.className, e.textContent])).toEqual([["outcome problems refusal-strip", ""], ["outcome problems", "problems"]]);
  expect(p.root.find("keep").length).toBe(0);
});

test("P1809: a refusal line of the page's own (a failed call) does not take the maker's Preview from under the sentence", async () => {
  const p = page(() => ({ ok: false, refused: false, finding: "No project." }), MAKER_MODE);
  p.screen.open("requirements");
  await p.screen.submit({});
  await settle();
  const kids = p.root.children;
  const at = kids.findIndex((e) => e.name === "button" && e.textContent === "Preview");
  expect([kids[at - 1]?.className, kids.some((e) => e.className === "refusal")]).toEqual(["page-sentence", true]);
});

// P1798: the maker's page draws the approved board; the developer's page, which the tests above use, is unchanged.
const maker = (answer?: ConstructorParameters<typeof Script>[0]) => page(answer, MAKER_MODE);
const meta = tools.find((tool) => tool.name === "requirements")!._meta as Record<string, string>;
// the fake element's `name` is its tag, and `formOf` writes the field's name over it: the replies box is the element named "replies"
const formParts = (root: El) => root.all().filter((e) => ["input", "textarea", "form", "details", "replies"].includes(e.name)).map((e) => e.name);
const texts = (root: El) => root.all().map((e) => e.textContent).join("\n");
const previewButtons = (root: El) => root.all().filter((e) => e.name === "button" && e.textContent === "Preview");

test("P1798: the maker's preview shows the heading and the sentence after the bar, and no form, strip or CLI help", async () => {
  const p = await shown(maker());
  expect(formParts(p.root)).toEqual([]);
  expect(p.root.find("outcome")).toEqual([]);
  expect(texts(p.root)).not.toContain("--replies");
  expect(texts(p.root)).not.toContain('{"replies"');
  const [bar, heading, sentence, button, dev] = p.root.children;
  expect(bar.className).toBe("toolbar");
  expect([heading.name, heading.textContent]).toEqual(["h2", meta["spark/label"]]);
  expect([sentence.className, sentence.textContent]).toEqual(["page-sentence", meta["spark/summary_on_page"]]);
  expect([button.className, button.textContent]).toEqual(["preview", "Preview"]);
  expect([dev.className, dev.textContent, dev.attrs.get("href")]).toEqual(["home-dev", "For developers", "?dev"]);
  expect(p.root.find("part").length).toBe(1);
  expect(p.root.find("keep").length).toBe(1);
});

test("P1798: a tool with a label and no page sentence gets no heading, and Preview stands under the bar", () => {
  const bare = page(undefined, MAKER_MODE, tools.map((tool) => ({ ...tool, _meta: { ...tool._meta, "spark/summary_on_page": "" } })));
  bare.screen.open("requirements");
  expect(bare.root.children.slice(0, 3).map((e) => e.name)).toEqual(["div", "button", "a"]);
  expect(bare.root.children.filter((e) => e.name === "h2")).toEqual([]);
});

test("P1798: before a preview the maker has one Preview and no input, and a press runs the preview with no value", async () => {
  const p = maker();
  p.screen.open("requirements");
  expect(formParts(p.root)).toEqual([]);
  expect(previewButtons(p.root).length).toBe(1);
  previewButtons(p.root)[0].click();
  expect(previewButtons(p.root)[0].disabled).toBe(true); // while it runs
  await settle();
  expect(p.runner.of("requirements-preview").map((c) => c.values)).toEqual([{}]);
});

test("P1798: the maker can preview again after a refusal, after a problems preview and after a written Keep", async () => {
  const again = (root: El) => expect(previewButtons(root).map((b) => b.disabled)).toEqual([false]);
  again((await shown(maker(() => ({ ok: false, refused: true, finding: null })))).root);
  again((await shown(maker(() => preview({ structured: { ...real, status: "problems", problems: [{ sentence: "no board" }] } })))).root);
  const kept = await shown(maker((op, v) => (op === "make-picture" ? picture(String(v.part_id)) : op === "requirements" ? keptAnswer() : preview())));
  kept.root.find("keep")[0].click();
  await settle();
  expect(kept.root.find("written").length).toBe(1);
  again(kept.root);
});

test("P1798: the maker sees no step of the removal question", async () => {
  const why = "run this with --replies <that file>";
  const step = { op: "requirements", argv: ["<project>", "--replies", "<file>"], why, effects: ["reads", "writes"], needs_yes: false, env: null };
  const p = await shown(maker((op, v) => (op === "make-picture" ? picture(String(v.part_id)) : preview({ structured: { ...real, data: { ...real.data, remove_key: "k" }, next: [step] } }))));
  expect(p.root.find("steps")).toEqual([]);
  expect(texts(p.root)).not.toContain("--replies");
});

test("P1798: the developer's page keeps the form with replies and the tool's description under its name", async () => {
  const p = await shown();
  expect(formParts(p.root)).toEqual(["form", "replies"]);
  expect(p.root.children.find((e) => e.name === "h2")?.textContent).toBe("Write the parts list");
  expect(p.root.find("description")[0].textContent).toBe(tools.find((tool) => tool.name === "requirements")!.description!);
  expect(p.root.find("page-sentence")).toEqual([]);
  expect([...p.root.find("home-dev"), ...p.root.find("preview")]).toEqual([]);
});

// P1821: the removal question under the note of the entry that is gone.
const KEY = "requirements.remove_entries.0a1b2c3d";
const QUESTION = "spark added this for a part you no longer pick. Remove it, or keep it as yours? One answer covers every entry listed here.";
const GONE = "written for a pick that is gone: led-red-5mm (need light)";
const asked = (data: Record<string, unknown> = {}): RunResult => preview({ structured: { ...real, notes: [{ subject: null, sentence: GONE }], data: { ...real.data, remove_key: KEY, remove_question: QUESTION, ...data } } });
// the answered preview holds no key, and its own fingerprint says which of the two previews Keep sends
const answering = (stale?: RunResult) => (op: string, v: Record<string, unknown>): RunResult =>
  op === "make-picture" ? picture(String(v.part_id)) : op === "requirements" ? stale ?? keptAnswer() : v.reply ? asked({ remove_key: null, fingerprint: "b".repeat(64) }) : asked({ fingerprint: "a".repeat(64) });
const press = async (p: ReturnType<typeof page>, text: string) => {
  p.root.all().find((e) => e.name === "button" && e.textContent === text)!.click();
  await settle();
};
const previews = (p: ReturnType<typeof page>) => p.runner.of("requirements-preview").map((c) => c.values);

for (const [name, mode] of [["developer", undefined], ["maker", MAKER_MODE]] as const) {
  test(`P1821: the ${name}'s question comes right after the notes, in Python's words`, async () => {
    const p = await shown(page(answering(), mode));
    const at = p.root.children.findIndex((e) => e.className === "notes");
    const block = p.root.children[at + 1];
    expect([block.className, block.attrs.get("role")]).toEqual(["removal", "group"]);
    expect(block.children.map((e) => [e.name, e.textContent])).toEqual([["p", QUESTION], ["button", "Remove"], ["button", "It is mine"]]);
  });
}

test("P1821: Remove and It is mine run the preview again with the reply, and write nothing", async () => {
  for (const [text, verdict] of [["Remove", "true"], ["It is mine", "false"]]) {
    const p = await shown(page(answering(), MAKER_MODE));
    await press(p, text);
    expect(previews(p)).toEqual([{}, { reply: KEY + "=" + verdict }]);
    expect(p.runner.of("requirements").length).toBe(0);
    expect(p.root.find("removal").length).toBe(0); // the answered preview holds no key
  }
});

test("P1821: Keep after an answer sends the reply and the second preview's seen", async () => {
  const p = await shown(page(answering()));
  await press(p, "Remove");
  await press(p, "Keep requirements.json");
  expect(p.runner.of("requirements").map((c) => c.values)).toEqual([{ reply: KEY + "=true", seen: "b".repeat(64), yes_to: "requirements" }]);
});

test("P1821: a stale Keep shows the new preview with the same reply, and Preview drops it", async () => {
  const stale = { ok: true, structured: { op: "requirements", status: "problems", data: null, problems: [{ code: "changed_since_preview", sentence: "Not kept." }], unchecked: [] }, text: "" } as RunResult;
  // the stale preview still holds a key, so the removal block is drawn again under the refusal
  const p = await shown(page((op, v) => (op === "requirements-preview" && v.reply ? asked({ fingerprint: "b".repeat(64) }) : answering(stale)(op, v))));
  await press(p, "Remove");
  await press(p, "Keep requirements.json");
  expect(previews(p)[2]).toEqual({ reply: KEY + "=true" });
  expect(texts(p.root)).toContain("Not kept.");
  expect(p.root.find("removal").length).toBe(1);
  await p.screen.submit({});
  await settle();
  expect(previews(p)[3]).toEqual({});
  expect(p.root.find("removal").length).toBe(1);
});

test("P1821: no question without a key, and none after the preview was kept", async () => {
  const none = await shown(page((op, v) => (op === "make-picture" ? picture(String(v.part_id)) : asked({ remove_key: null }))));
  expect(none.root.find("removal").length).toBe(0);
  const p = await shown(page((op, v) => (op === "make-picture" ? picture(String(v.part_id)) : op === "requirements" ? asked({ written: true }) : asked())));
  await press(p, "Keep requirements.json");
  expect(p.screen.state?.stage).toBe("answer");
  expect(p.root.find("removal").length).toBe(0);
});

test("P1821: the maker's page with the question shows no --reply text", async () => {
  const p = await shown(page(answering(), MAKER_MODE));
  expect(texts(p.root)).not.toContain("--reply");
  expect(formParts(p.root)).toEqual([]);
});

test("P1854: a row says the part's name for its id, and the page's sentence about the added parts follows the parts", async () => {
  const data = { ...real.data, part_names: { "firebeetle2-esp32c6": "FireBeetle 2", "epaper-2in9-bwr-mh-et-live": "e-paper 2.9 in" }, parts_grow: "The build adds small parts." };
  const p = await shown(page((op, v) => (op === "make-picture" ? picture(String(v.part_id)) : preview({ structured: { ...real, data } }))));
  expect([...p.root.find("board"), ...p.root.find("part")].map((r) => r.children[1].textContent)).toEqual(["FireBeetle 2", "e-paper 2.9 in"]);
  expect(p.root.find("parts-grow").map((e) => e.textContent)).toEqual(["The build adds small parts."]);
  expect(p.runner.of("make-picture").map((c) => c.values.part_id)).toEqual(["firebeetle2-esp32c6", "epaper-2in9-bwr-mh-et-live"]); // the id stays the key
});
