import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { ImageView } from "../src/image_view";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";
import { doc, El } from "./fake_dom";

const tools: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;
const fixture = () => JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "p1691", "flash-image.reaction-game.json"), "utf8"));
const WORDS = { refused: "Not passed on.", imageStopped: "Stopped.", imageRun: "Make the image", imageAgain: "Again", imageWaiting: "Waiting", cancel: "Cancel", yesSays: "{effects}: {project}", yesFills: "Touches" };

class Gate implements OperationRunner {
  constructor(private answer: () => RunResult) {}
  available = () => true;
  onChanged = () => {};
  async run(): Promise<RunResult> { return this.answer(); }
}
function page(answer: () => RunResult) {
  const root = new El("section");
  root.attached = true;
  root.dataset = { ...WORDS };
  const views: Record<string, ToolView> = { "flash-image": new ImageView() };
  const screen: ToolScreen = new ToolScreen({ runner: new Gate(answer), tools, render: (state) => screen.viewFor(state.tool.name).paint(doc, root as unknown as HTMLElement, state, screen, tools), views, draw: () => {}, refused: WORDS.refused });
  return { root, screen };
}
const ok = (): RunResult => ({ ok: true, structured: fixture(), text: "" });
const make = async (p: ReturnType<typeof page>) => { p.screen.open("flash-image"); await p.screen.submit({}); await p.screen.yes(); };

test("the real answer draws four chips, the slot's name, Python's numbers and one bar block for each file", async () => {
  const p = page(ok);
  await make(p);
  expect(p.root.find("chip").map((c) => c.children[0].textContent)).toEqual(["/effects.py", "/game.py", "/main.py", "/pins.py"]);
  expect(p.root.find("image-name")[0].textContent).toBe("flash-with-firmware.bin");
  expect(p.root.withData("imageMicropython")[0].textContent).toBe("0 - 1964944");
  expect(p.root.withData("imageFiles")[0].textContent).toBe("2097152");
  expect(p.root.find("block").map((b) => b.style.flexGrow)).toEqual(["3071", "2575", "29", "454"]);
});

test("the before slot exists before the press and keeps the same box after it", async () => {
  const p = page(ok);
  p.screen.open("flash-image");
  expect(p.root.find("image-slot")[0].has("before")).toBe(true);
  expect(p.root.find("image-slot")[0].dataset.imageNone).toBe("");
  await p.screen.submit({});
  await p.screen.yes();
  expect(p.root.find("image-slot").length).toBe(1);
  expect(p.root.find("image-slot")[0].has("after")).toBe(true);
});

test("the yes card shows firmware and sim/flash-with-firmware.bin", async () => {
  const p = page(ok);
  p.screen.open("flash-image");
  await p.screen.submit({});
  expect(p.root.find("yes-fills")[0].children.map((c) => c.textContent)).toEqual(["firmware", "sim/flash-with-firmware.bin"]);
});

test("a refusal shows its findings first, keeps the slot dashed and draws no bar", async () => {
  const refused = { ...fixture(), status: "could-not-run", data: null, unchecked: [{ code: "no_image", sentence: "no firmware", fix: "write main.py" }] };
  const p = page(() => ({ ok: true, structured: refused, text: "" }));
  await make(p);
  const order = p.root.all();
  expect(order.indexOf(p.root.find("findings")[0])).toBeLessThan(order.indexOf(p.root.find("image-slot")[0]));
  expect(p.root.find("image-slot")[0].has("before")).toBe(true);
  expect(p.root.find("image-bar").length).toBe(0);
});

test("write_running disables the button", async () => {
  const p = page(() => ({ ok: false, refused: false, finding: "flash-image: another run is still running", code: "write_running" }));
  await make(p);
  const waiting = p.root.withData("imageWaiting").filter((e) => e !== p.root);
  expect([waiting.length, waiting[0].disabled]).toEqual([1, true]);
});
