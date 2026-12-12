import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { ImageView } from "../src/image_view";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { ToolScreen, type ListedTool, type ToolView } from "../src/tool_screen";
import { doc, El } from "./fake_dom";

const tools: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;
const fixture = () => JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "p1691", "flash-image.reaction-game.json"), "utf8"));
const WORDS = { refused: "Not passed on.", imageStopped: "Stopped.", imageRun: "Make the image", imageAgain: "Again", imageWaiting: "Waiting", cancel: "Cancel", yesSays: "{effects}: {project}", yesFills: "Touches", outcomeWritten: "Done. {status}", imageEmpty: "Before: no image yet.", imageMicropython: "MicroPython", imageFilesystem: "Your files", imageMicropythonAt: "bytes {from} to {to}", imageFilesystemAt: "start at byte {at}", yesFillFiles: "Files read from", yesFillOutput: "Image written to" };

class Gate implements OperationRunner {
  constructor(private answer: () => RunResult | Promise<RunResult>) {}
  available = () => true;
  onChanged = () => {};
  async run(): Promise<RunResult> { return this.answer(); }
}
function page(answer: () => RunResult | Promise<RunResult>) {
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
  expect(p.root.withData("imageMicropython").filter((e) => e !== p.root)[0].textContent).toBe("bytes 0 to 1964944");
  expect(p.root.withData("imageFiles").filter((e) => e !== p.root)[0].textContent).toBe("start at byte 2097152");
  expect(p.root.find("block").map((b) => b.style.flexGrow)).toEqual(["1964944", "3071", "2575", "29", "454"]); // the interpreter's end first, then each file by its bytes;
});

test("the before slot exists before the press and keeps the same box after it", async () => {
  const p = page(ok);
  p.screen.open("flash-image");
  expect(p.root.find("image-slot")[0].has("before")).toBe(true);
  expect(p.root.find("image-slot")[0].dataset.imageEmpty).toBe("");
  await p.screen.submit({});
  await p.screen.yes();
  expect(p.root.find("image-slot").length).toBe(1);
  expect(p.root.find("image-slot")[0].has("after")).toBe(true);
});

test("the yes card shows firmware and sim/flash-with-firmware.bin", async () => {
  const p = page(ok);
  p.screen.open("flash-image");
  await p.screen.submit({});
  expect(p.root.find("yes-fills")[0].children.map((c) => c.textContent)).toEqual(["Files read from: firmware", "Image written to: sim/flash-with-firmware.bin"]);
});

test("a refusal shows its findings first, keeps the slot dashed and draws no bar", async () => {
  const refused = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "p1691", "flash-image.no-firmware.json"), "utf8")); // a real run on a project with no firmware/
  const p = page(() => ({ ok: true, structured: refused, text: "" }));
  await make(p);
  const order = p.root.all();
  expect(order.indexOf(p.root.find("findings")[0])).toBeLessThan(order.indexOf(p.root.find("image-slot")[0]));
  expect(p.root.find("image-slot")[0].has("before")).toBe(true);
  expect(p.root.find("image-bar").length).toBe(0);
});

test("P1854: after a refusal the button does not say Make it again, because this page made no image", async () => {
  const refused = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "p1691", "flash-image.no-firmware.json"), "utf8"));
  const p = page(() => ({ ok: false, refused: false, finding: "No firmware yet.", code: "files_not_folder", structured: refused }));
  await make(p);
  const buttons = p.root.all().filter((e) => e.name === "button" && e.has("image-again"));
  expect(buttons.map((b) => b.textContent)).toEqual(["Make the image"]);
});

test("P1852: a press that opens the tool while the image builds shows the working button, not a live yes card", async () => {
  let land: (r: RunResult) => void = () => {};
  let calls = 0; // the first call is the run: the yes card has no preview behind it
  const p = page(() => (++calls === 1 ? new Promise<RunResult>((r) => (land = r)) : ok()));
  p.screen.open("flash-image");
  await p.screen.submit({});
  const out = p.screen.yes();
  for (let i = 0; i < 20; i++) await Promise.resolve();
  p.screen.open("show-flow");
  p.screen.open("flash-image", true);
  for (let i = 0; i < 20; i++) await Promise.resolve();
  const buttons = (key: string) => p.root.withData(key).filter((e) => e.name === "button");
  expect([p.root.find("yes-says").length, buttons("imageRun").length]).toEqual([0, 0]);
  expect([buttons("imageWorking").length, buttons("imageWorking")[0].disabled]).toEqual([1, true]);
  land(ok());
  await out;
  expect([p.root.find("image-name").length, buttons("imageAgain").length]).toEqual([1, 1]);
});

test("write_running disables the button", async () => {
  const p = page(() => ({ ok: false, refused: false, finding: "flash-image: another run is still running", code: "write_running" }));
  await make(p);
  const waiting = p.root.withData("imageWaiting").filter((e) => e !== p.root);
  expect([waiting.length, waiting[0].disabled]).toEqual([1, true]);
});

test("a call that lands on another tool comes back as the answer state with its done word and Make it again", async () => {
  const p = page(ok);
  p.screen.open("flash-image");
  await p.screen.submit({});
  const done = p.screen.yes();
  p.screen.open("show-flow");
  await done;
  p.screen.open("flash-image");
  expect(p.root.find("outcome")[0].textContent).toContain("Done");
  expect(p.root.withData("imageAgain").filter((e) => e !== p.root).length).toBe(1);
  expect(p.root.find("yes-says").length).toBe(0);
  expect(p.root.find("image-slot")[0].focused).toBe(1);
});

test("the bar's first block is the interpreter's end and the files are blocks of their own", async () => {
  const p = page(ok);
  await make(p);
  expect(p.root.find("block").map((b) => b.has("micropython"))).toEqual([true, false, false, false, false]);
});

test("a legend ties the grey part of the bar to MicroPython and the teal part to the files", async () => {
  const p = page(ok);
  await make(p);
  const legend = p.root.find("image-legend")[0].children;
  expect(legend.map((l) => [l.children[0].className, l.textContent])).toEqual([["swatch micropython", "MicroPython"], ["swatch files", "Your files"]]);
});

const settle = async () => { for (let i = 0; i < 20; i++) await Promise.resolve(); };
const here = (p: ReturnType<typeof page>, key: string) => p.root.withData(key).filter((e) => e !== p.root);

test("P1828: Make it again shows the yes card, and Cancel brings the last image back", async () => {
  const p = page(ok);
  await make(p);
  here(p, "imageAgain")[0].click();
  await settle();
  expect([p.root.find("yes-says").length, here(p, "imageRun").length]).toEqual([1, 1]);
  p.root.find("image-cancel")[0].click();
  expect(p.root.find("image-name")[0].textContent).toBe("flash-with-firmware.bin");
  expect(here(p, "imageAgain").length).toBe(1);
});

test("P1828: the home's press after an image shows the yes card", async () => {
  const p = page(ok);
  await make(p);
  p.screen.open("show-flow");
  p.screen.open("flash-image", true);
  await settle();
  expect(p.root.find("yes-says").length).toBe(1);
});

// P1758: the slot before a press says what is true with an image on disk and with none; its words are the shell's, none are in the code.
test("P1758: the slot before a press shows the shell's words, which do not say that there is no image", () => {
  const shell = readFileSync(join(import.meta.dir, "..", "shells", "app.html"), "utf8");
  const shown = shell.match(/data-image-empty="([^"]*)"/)![1];
  expect(shown).toBe("Your new image shows here.");
  const p = page(ok);
  p.root.dataset.imageEmpty = shown;
  p.screen.open("flash-image");
  expect(p.root.find("image-empty")[0].textContent).toBe(shown);
  expect(readFileSync(join(import.meta.dir, "..", "src", "image_view.ts"), "utf8")).not.toContain("no image");
});

test("P1758: the step after the image is a green next button in a list marked image-next", async () => {
  const answer = fixture();
  answer.next = [{ op: "look", why: "Look at the board", label: "Look at the board", pressable: true, effects: [], argv: [] }];
  const p = page(() => ({ ok: true, structured: answer, text: "" }));
  await make(p);
  expect(p.root.find("steps").map((e) => e.has("image-next"))).toEqual([true]);
  expect(p.root.find("image-next")[0].all().filter((e) => e.name === "button").map((e) => e.textContent)).toEqual(["Look at the board"]);
});
