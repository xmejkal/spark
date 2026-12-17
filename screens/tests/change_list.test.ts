import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { changeRows, escapeLooks, lookingLine, wireChangeList } from "../src/change_list";
import { FakeContextSink } from "../src/context_sink";
import { previewOf, type Preview } from "../src/move_envelope";
import { open } from "../src/screen";

const led = previewOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light.move-led-a-20b.answer.json"), "utf8"))) as Preview;

// A fake element: just what the list uses (children, attributes, a class set, dataset, listeners, querySelector by `.change-<i>`).
class El {
  children: El[] = [];
  attrs = new Map<string, string>();
  classes = new Set<string>();
  dataset: Record<string, string | undefined> = {};
  style: Record<string, string> = {};
  onclick: ((e: { target: unknown }) => void) | null = null;
  onpointerdown: ((e: { target: unknown }) => void) | null = null;
  parentNode: unknown = null;
  listeners: Record<string, (() => void)[]> = {};
  textContent = "";
  constructor(public name: string) {}
  setAttribute(k: string, v: string) { this.attrs.set(k, v); }
  removeAttribute(k: string) { this.attrs.delete(k); }
  appendChild(c: El) { this.children.push(c); return c; }
  append(...c: El[]) { this.children.push(...c); }
  replaceChildren(...c: El[]) { this.children = c; }
  addEventListener(n: string, f: () => void) { (this.listeners[n] ??= []).push(f); }
  click() { this.listeners.click?.forEach((f) => f()); }
  classList = { toggle: (c: string, on: boolean) => void (on ? this.classes.add(c) : this.classes.delete(c)) };
  querySelector(sel: string): El | null { return this.found.get(sel) ?? null; }
  found = new Map<string, El>();
  all(): El[] { return [this, ...this.children.flatMap((c) => c.all())]; }
}
const doc = { createElement: (n: string) => new El(n) } as unknown as Document;

const make = (preview: Preview = led) => {
  const list = new El("div"), marks = new El("g"), sheet = new El("div"), sink = new FakeContextSink();
  list.dataset = { label: "Changes:", lookingLabel: "Looking at (preview, not kept):", hint: "Back to all." };
  const rows = changeRows(preview).flatMap((g) => g.members);
  for (const r of rows) marks.found.set(`.change-${r.index}`, new El("g"));
  const svg = new El("svg");
  marks.parentNode = svg;
  const control = wireChangeList(doc, { list: list as unknown as HTMLElement, marks: marks as unknown as Element, sheet: sheet as unknown as HTMLElement, sink }, preview);
  const buttons = list.all().filter((e) => e.name === "button");
  return { list, marks, sheet, sink, control, buttons, rows, svg };
};

describe("the rows are Python's groups, in Python's order, and the viewer writes no sentence", () => {
  test("a group per Python group with its words, the members in its order, indexed through all of them", () => {
    const groups = changeRows(led);
    expect(groups.map((g) => g.label)).toEqual(led.groups!.map((g) => g.words));
    expect(groups.map((g) => g.members.length)).toEqual(led.groups!.map((g) => g.members.length));
    expect(groups.flatMap((g) => g.members).map((r) => r.index)).toEqual(led.groups!.flatMap((g) => g.members).map((_, i) => i));
    expect(groups[0].members.map((r) => r.part ?? r.step)).toEqual(led.groups![0].members.map((m) => ("part" in m ? m.part : m.step)));
  });
  test("each row's words and because are Python's, a join has its step and its wire color for a dot, and a part has neither", () => {
    const rows = changeRows(led).flatMap((g) => g.members);
    const join = rows.find((r) => r.step === 5)!;
    const source = led.joins.find((j) => j.step === 5)!;
    expect([join.words, join.because, join.color, join.parts]).toEqual([source.words!, source.because!, source.color!, source.parts!]);
    expect(join.label).toBe(source.subject!); // Python's subject: the viewer cuts no sentence
    const part = rows.find((r) => r.part === "R1")!;
    expect([part.step, part.color, part.words]).toEqual([null, null, led.parts.find((p) => p.id === "R1")!.words!]);
    expect(part.label).toBe("R1 moved to fit");
  });
  test("a preview with no groups has no rows", () => {
    expect(changeRows({ ...led, groups: undefined })).toEqual([]);
  });
});

describe("the list: one button per change, looking at one at a time", () => {
  test("a button per member in order, with a dot and the step number on a join's, and the shell's label first", () => {
    const f = make();
    expect(f.buttons.length).toBe(f.rows.length);
    expect(f.list.children[0].textContent).toBe("Changes:");
    const wire = f.buttons[f.rows.findIndex((r) => r.step === 5)];
    expect(wire.children.map((c) => [c.name, c.textContent])).toEqual([["i", ""], ["b", "5"], ["span", f.rows.find((r) => r.step === 5)!.label]]);
    expect(wire.children[0].attrs.get("aria-hidden")).toBe("true"); // the dot says nothing; the number and the subject are the button's name
    expect([f.list.attrs.get("role"), f.list.attrs.get("aria-labelledby"), f.list.children[0].attrs.get("id")]).toEqual(["group", "changes-label", "changes-label"]);
    expect(f.list.children[2].attrs.get("aria-live")).toBe("polite");
    expect(wire.children[0].style.background).toBe(led.joins.find((j) => j.step === 5)!.color);
    expect(f.buttons[0].children.map((c) => c.name)).toEqual(["span"]); // a part: no dot, no number
  });
  test("a click looks at one change: data-looking, the change is looked, a wire's end parts stay lit, aria-pressed and the words", () => {
    const f = make();
    const wire = f.rows.find((r) => r.step === 5)!; // R1 end 1 to A5: its ends are the board and R1
    f.buttons[wire.index].click();
    expect(f.marks.attrs.get("data-looking")).toBe(String(wire.index));
    const lit = f.rows.filter((r) => f.marks.found.get(`.change-${r.index}`)!.classes.has("looked")).map((r) => r.index).sort();
    const ends = f.rows.filter((r) => r.part !== null && wire.parts.includes(r.part)).map((r) => r.index);
    expect(lit).toEqual([wire.index, ...ends].sort());
    expect(ends.length).toBeGreaterThan(0);
    expect(f.buttons.map((b) => b.attrs.get("aria-pressed"))).toEqual(f.rows.map((r) => String(r.index === wire.index)));
    const said = f.list.children[2];
    expect(said.children[0].textContent).toBe(wire.words);
    expect(said.children.some((c) => c.textContent === wire.because)).toBe(true);
    expect(said.children[said.children.length - 1].textContent).toBe("Back to all.");
  });
  test("the hint of how to go back shows once for a preview, not at the next look", () => {
    const f = make();
    f.buttons[0].click();
    f.buttons[2].click();
    expect(f.list.children[2].children.some((c) => c.textContent === "Back to all.")).toBe(false);
  });
  test("a second click on it, and a click on the empty board, give back all the changes", () => {
    const f = make();
    f.buttons[1].click();
    f.buttons[1].click();
    expect([f.marks.attrs.has("data-looking"), f.buttons[1].attrs.get("aria-pressed")]).toEqual([false, "false"]);
    f.buttons[2].click();
    f.sheet.onpointerdown!({ target: f.svg });
    f.sheet.onclick!({ target: f.svg });
    expect(f.marks.attrs.has("data-looking")).toBe(false);
  });
  test("L8: a click that began on a part, or that ends a drag there, or lands on a part, keeps the look; one on the sheet or its svg clears it", () => {
    const f = make();
    const part = new El("g");
    f.buttons[1].click();
    f.sheet.onpointerdown!({ target: part }); // a part picked, or a drag begun on it
    f.sheet.onclick!({ target: f.svg }); // its click lands on the svg after the drag ends
    expect(f.marks.attrs.get("data-looking")).toBe("1");
    f.sheet.onpointerdown!({ target: f.svg });
    f.sheet.onclick!({ target: part }); // pressed on the board, released on a part: not a click on the empty board
    expect(f.marks.attrs.get("data-looking")).toBe("1");
    f.sheet.onpointerdown!({ target: f.sheet });
    f.sheet.onclick!({ target: f.sheet });
    expect(f.marks.attrs.has("data-looking")).toBe(false);
  });
  test("a kept move tells Claude nothing: the line is for a preview that is not kept", () => {
    const f = make({ ...led, written: true });
    f.buttons[0].click();
    expect(f.sink.told).toEqual([]);
  });
  test("another button moves the look to it", () => {
    const f = make();
    f.buttons[0].click();
    f.buttons[2].click();
    expect(f.marks.attrs.get("data-looking")).toBe("2");
    expect(f.marks.found.get(".change-0")!.classes.has("looked")).toBe(false);
  });
  test("Esc (the walk's clear) goes back to all, and the line to Claude is the shell's label and Python's words, then an empty line", () => {
    const f = make();
    f.buttons[3].click();
    expect(f.sink.told).toEqual([lookingLine("Looking at (preview, not kept):", f.rows[3])]);
    expect(f.sink.told[0].startsWith("Looking at (preview, not kept): ")).toBe(true);
    expect(f.sink.told[0].endsWith(f.rows[3].because ?? f.rows[3].words)).toBe(true);
    f.control.clear();
    expect(f.marks.attrs.has("data-looking")).toBe(false);
    expect(f.sink.told.length).toBe(2);
    expect(f.sink.told[1]).toBe("");
    f.control.clear(); // nothing was looked at: nothing is told again
    expect(f.sink.told.length).toBe(2);
  });
  test("a preview with no groups draws an empty list, marked", () => {
    const f = make({ ...led, groups: undefined });
    expect([f.buttons.length, f.list.dataset.empty]).toEqual([0, "true"]);
  });
});

test("the walk's Escape clears the look, and not when the drag that holds the board took the key (defaultPrevented)", () => {
  expect([escapeLooks({ key: "Escape", defaultPrevented: false }), escapeLooks({ key: "Escape", defaultPrevented: true }), escapeLooks({ key: "ArrowLeft", defaultPrevented: false })]).toEqual([true, false, false]);
  const source = readFileSync(join(import.meta.dir, "..", "src", "screen.ts"), "utf8");
  const handler = source.slice(source.indexOf("doc.onkeydown = (e) =>"));
  expect(handler.indexOf("inRadiogroup(e.target)")).toBeLessThan(handler.indexOf("if (escapeLooks(e)) looking?.clear()"));
  expect(typeof open).toBe("function");
});
