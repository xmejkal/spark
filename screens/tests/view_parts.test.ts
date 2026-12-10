import { afterEach, expect, test } from "bun:test";
import { copyLine, elFor, refusalParts } from "../src/view_parts";
import { doc, type El } from "./fake_dom";

test("P1809: the refusal strip is a red status box with the sentence, and the fix is its own muted line outside it", () => {
  const [strip, fix, none] = refusalParts(elFor(doc), ["Not kept.", "Press Keep."]) as unknown as import("./fake_dom").El[];
  expect([strip.name, strip.has("outcome"), strip.has("problems"), strip.has("refusal-strip"), strip.attrs.get("role")]).toEqual(["div", true, true, true, "status"]);
  expect(strip.children.map((p) => [p.name, p.textContent])).toEqual([["p", "Not kept."]]);
  expect([fix.name, fix.className, fix.textContent, none]).toEqual(["p", "refusal-fix", "Press Keep.", undefined]);
});

test("P1809: a refusal with no fix is the strip alone", () => {
  expect(refusalParts(elFor(doc), ["Not kept."]).length).toBe(1);
});

// P1758: Copy says what happened on the button itself: "Copied.", or why not, and the button's own word comes back after a moment.
const WORDS = { copy: "Copy", copied: "Copied.", copyFailed: "Could not copy. Select the line and copy it." };
const world = globalThis as unknown as { navigator?: unknown; setTimeout: unknown; clearTimeout: unknown };
const realTimeout = world.setTimeout;
const realClear = world.clearTimeout;
const realNavigator = world.navigator;
afterEach(() => { // the moment and the clipboard are the test's only while it runs
  world.setTimeout = realTimeout;
  world.clearTimeout = realClear;
  world.navigator = realNavigator;
});
function copyOf(clipboard: unknown, words: Record<string, string | undefined> = WORDS) {
  world.navigator = { clipboard };
  const timers: Array<() => void> = [];
  world.setTimeout = (fn: () => void) => (timers.push(fn), fn); // the moment is the test's to end; the function is its id
  world.clearTimeout = (id: () => void) => void (timers.includes(id) && timers.splice(timers.indexOf(id), 1));
  const parts = copyLine(elFor(doc), words, "spark --go") as unknown as El[];
  const selected: unknown[] = [];
  (parts[0] as unknown as { ownerDocument: unknown }).ownerDocument = { defaultView: { getSelection: () => ({ selectAllChildren: (node: unknown) => void selected.push(node) }) } };
  return { line: parts[0], button: parts[1], selected, timers, count: parts.length };
}
const settled = async () => { for (let i = 0; i < 5; i++) await Promise.resolve(); };

test("P1758: a copy that works says Copied. on the button, then Copy again, with no new element", async () => {
  const wrote: string[] = [];
  const c = copyOf({ writeText: async (line: string) => void wrote.push(line) });
  c.button.click();
  await settled();
  expect([c.count, wrote, c.button.textContent]).toEqual([2, ["spark --go"], "Copied."]);
  c.timers.forEach((end) => end());
  expect(c.button.textContent).toBe("Copy");
});

test("P1758: a refused copy and a page with no clipboard say why on the button and select the line for a hand copy", async () => {
  for (const clipboard of [{ writeText: async () => { throw new Error("no permission"); } }, undefined]) {
    const c = copyOf(clipboard);
    c.button.click();
    await settled();
    expect([c.button.textContent, c.selected]).toEqual(["Could not copy. Select the line and copy it.", [c.line]]);
    c.timers.forEach((end) => end());
    expect(c.button.textContent).toBe("Copy");
  }
});

test("P1758: a second click clears the first moment, so one timer runs and the button is not reset early", async () => {
  const c = copyOf({ writeText: async () => {} });
  c.button.click();
  await settled();
  c.button.click();
  await settled();
  expect([c.timers.length, c.button.textContent]).toEqual([1, "Copied."]);
  c.timers.forEach((end) => end());
  expect(c.button.textContent).toBe("Copy");
});

test("P1758: a shell with no copied word still says Copied., and a clipboard that throws at once reaches the refusal", async () => {
  const ok = copyOf({ writeText: async () => {} }, { copy: "Copy" });
  ok.button.click();
  await settled();
  expect(ok.button.textContent).toBe("Copied.");
  const thrown = copyOf({ writeText: () => { throw new Error("sync"); } });
  thrown.button.click();
  await settled();
  expect([thrown.button.textContent, thrown.selected]).toEqual(["Could not copy. Select the line and copy it.", [thrown.line]]);
});
