import { expect, test } from "bun:test";
import { modelsOf, open, refuse, showPreview, showTitle, showUndrawn } from "../src/screen";
import type { OperationRunner } from "../src/operation_runner";
import type { Scene } from "../src/scene";
import type { Preview } from "../src/move_envelope";

// refuse() over a plain-object document: it reads only getElementById.
test("a refusal hides the faces control, so no control stands over the old picture, and puts the words where the step's go", () => {
  const words = { style: { height: "40px" }, textContent: "", classList: { add: (c: string) => void (words.refused = c) }, refused: "" };
  const faces = { hidden: false };
  const doc = { getElementById: (id: string) => (id === "words" ? words : id === "faces" ? faces : null) };
  refuse(doc as unknown as Document, "The call failed.");
  expect(faces.hidden).toBe(true);
  expect(words.textContent).toBe("The call failed.");
  expect(words.refused).toBe("refused");
  expect(words.style.height).toBe("");
});

test("P1949: a refusal hides the step view and its reason, as it hides the 2D / 3D switch", () => {
  const words = { style: { height: "" }, textContent: "", classList: { add: () => {} } };
  const els: Record<string, { hidden: boolean }> = { focus: { hidden: false }, reasonFocus: { hidden: false } };
  const doc = { getElementById: (id: string) => (id === "words" ? words : id === "faces" ? { hidden: false } : els[id] ?? null) } as unknown as Document;
  refuse(doc, "No.");
  expect([els.focus.hidden, els.reasonFocus.hidden]).toEqual([true, true]);
});

// P1595: a refusal over an open preview never leaves the unkept picture without its label.
const preview = { words: "Preview: nothing is kept yet.", written: false, tag_size: 9, parts: [], joins: [] } as unknown as Preview;
const shown = (written: boolean, n: number) => {
  const words = { style: { height: "" }, textContent: "", classList: { add: () => {} } };
  const strip = { hidden: true };
  const step = { textContent: "" };
  const els: Record<string, unknown> = { words, faces: { hidden: false }, strip, step };
  const doc = { getElementById: (id: string) => els[id] ?? null } as unknown as Document;
  showPreview(doc, null, { ...preview, written }, n, 9);
  refuse(doc, "The hole is taken.");
  return { strip, step, words };
};
test("a refusal over an unkept preview keeps the strip and the Preview line on every step", () => {
  for (const n of [9, 8, 1]) {
    const r = shown(false, n);
    expect([r.strip.hidden, r.step.textContent, r.words.textContent]).toEqual([false, `Preview · step ${n} of 9`, "The hole is taken."]);
  }
});
test("a refusal over a kept move hides the strip, as the picture is the layout", () => {
  expect(shown(true, 9).strip.hidden).toBe(true);
});

// P1595 review: a draw that throws (here: no svg, as an unsafe picture or bad marks throw below it) leaves no old label or strip to refuse over.
test("a refusal after a draw that throws hides the strip, though an unkept preview was on screen before", () => {
  const r = shown(false, 9);
  const els: Record<string, unknown> = { words: { ...r.words, dataset: {} }, sheet: {}, faces: { hidden: false }, strip: r.strip, step: r.step };
  const doc = { getElementById: (id: string) => els[id] ?? null } as unknown as Document;
  expect(r.strip.hidden).toBe(false);
  expect(() => open({ steps: [], svg: null } as unknown as Scene, doc, {}, preview)).toThrow();
  refuse(doc, "Not drawn.");
  expect([r.strip.hidden, r.step.textContent]).toEqual([true, ""]);
});

// P1545: the board's title is the top row's h1; a scene with no title shows none.
const titled = (title: string | null) => {
  const h1 = { textContent: "", title: "", hidden: false };
  const doc = { getElementById: (id: string) => (id === "title" ? h1 : null) } as unknown as Document;
  showTitle(doc, title);
  return { h1 };
};
test("the title is shown in the h1, and in its tooltip", () => {
  const { h1 } = titled("Breadboard");
  expect([h1.textContent, h1.title, h1.hidden]).toEqual(["Breadboard", "Breadboard", false]);
});
test("no title hides the h1", () => {
  const { h1 } = titled(null);
  expect([h1.textContent, h1.hidden]).toEqual(["", true]);
});

// P1621: a refusal stops the old walk: Back and Next are disabled and the arrows do nothing, so no next step's words are drawn over the refusal.
test("a refusal disables Back and Next, drops the arrow keys and moves the focus from a disabled Next to the words", () => {
  const words = { style: { height: "" }, textContent: "", classList: { add: () => {} }, tabIndex: 0, focused: 0, focus() { this.focused++; } };
  const back = { disabled: false };
  const next = { disabled: false };
  const els: Record<string, unknown> = { words, faces: { hidden: false }, back, next };
  const doc = { getElementById: (id: string) => els[id] ?? null, onkeydown: () => {}, activeElement: next } as unknown as Document;
  refuse(doc, "The hole is taken.");
  expect([back.disabled, next.disabled, doc.onkeydown, words.focused]).toEqual([true, true, null, 1]);
  const bare = { getElementById: (id: string) => (id === "words" ? words : id === "faces" ? { hidden: false } : null), onkeydown: () => {} } as unknown as Document;
  refuse(bare, "No back or next in this shell."); // a shell or a test with neither throws nothing
  expect(bare.onkeydown).toBeNull();
});

// P1705: the change list stands where the marks do, on the last step, and only when Python gave a list.
test("the change list shows on the last step of a preview that has groups, and on no earlier step or a preview with none", () => {
  const changes = { hidden: true };
  const els: Record<string, unknown> = { strip: { hidden: true }, step: { textContent: "" }, changes };
  const doc = { getElementById: (id: string) => els[id] ?? null } as unknown as Document;
  const listed = { ...preview, groups: [{ words: "Moved 1", members: [{ part: "A" }] }] } as unknown as Preview;
  showPreview(doc, null, listed, 9, 9);
  expect(changes.hidden).toBe(false);
  showPreview(doc, null, listed, 8, 9);
  expect(changes.hidden).toBe(true);
  showPreview(doc, null, preview, 9, 9);
  expect(changes.hidden).toBe(true);
  showPreview(doc, null, null, 9, 9);
  expect(changes.hidden).toBe(true);
});

// P1717: the line under the picture for the jumpers not drawn is the scene's own sentence; a new picture sets or hides it, a refusal leaves it as it is.
const undrawnLine = () => {
  const line = { textContent: "", hidden: true };
  const doc = { getElementById: (id: string) => (id === "undrawn" ? line : null) } as unknown as Document;
  return { line, doc };
};
test("the undrawn line shows the scene's sentence, and a picture with none hides it", () => {
  const { line, doc } = undrawnLine();
  showUndrawn(doc, "Step 8 still gives its two holes, so wire it from the steps.");
  expect([line.textContent, line.hidden]).toEqual(["Step 8 still gives its two holes, so wire it from the steps.", false]);
  showUndrawn(doc, null);
  expect([line.textContent, line.hidden]).toEqual(["", true]);
});
test("a refusal leaves the undrawn line as the old picture had it", () => {
  const { line, doc } = undrawnLine();
  showUndrawn(doc, "Step 8 still gives its two holes, so wire it from the steps.");
  const els: Record<string, unknown> = { words: { style: {}, textContent: "", classList: { add: () => {} } }, faces: { hidden: false }, undrawn: line };
  refuse({ getElementById: (id: string) => els[id] ?? null } as unknown as Document, "The hole is taken.");
  expect([line.textContent, line.hidden]).toEqual(["Step 8 still gives its two holes, so wire it from the steps.", false]);
});
test("a shell with no undrawn line shows none", () => {
  expect(() => showUndrawn({ getElementById: () => null } as unknown as Document, "Step 8 still gives its two holes, so wire it from the steps.")).not.toThrow();
});

// P1717: open() itself sets or hides the line. bun has no DOM, so a fake DOMParser and document give mount one empty svg, and the scene has no steps:
// open() then throws right after the line, which is all this checks (the walk of the steps is checked in Chrome).
const openedWith = (undrawn: string | null) => {
  const g = globalThis as unknown as { DOMParser: unknown; document: unknown };
  const saved = [g.DOMParser, g.document];
  const svg = { localName: "svg", namespaceURI: "http://www.w3.org/2000/svg", attributes: [], children: [] };
  const element = { ...svg, hasAttribute: () => true, setAttribute() {}, removeAttribute() {}, getAttribute: () => "", style: {}, querySelectorAll: () => [] };
  g.DOMParser = class { parseFromString() { return { getElementsByTagName: () => [], documentElement: svg }; } };
  g.document = { importNode: () => element };
  const line = { textContent: "stale", hidden: true };
  const els: Record<string, unknown> = {
    words: { dataset: {}, classList: { add() {}, remove() {} } }, sheet: { removeAttribute() {}, replaceChildren() {} }, faces: { querySelector: () => null },
    undrawn: line,
  };
  const doc = { getElementById: (id: string) => els[id] ?? null } as unknown as Document;
  try {
    expect(() => open({ steps: [], svg: "<svg/>", view_box: null, undrawn, surface: { title: null } } as unknown as Scene, doc)).toThrow("The scene has no steps.");
  } finally {
    [g.DOMParser, g.document] = saved;
  }
  return line;
};
test("open() shows the scene's undrawn sentence, and hides the line for a scene with none", () => {
  const shown = openedWith("Step 8 still gives its two holes, so wire it from the steps.");
  expect([shown.textContent, shown.hidden]).toEqual(["Step 8 still gives its two holes, so wire it from the steps.", false]);
  const none = openedWith(null);
  expect([none.textContent, none.hidden]).toEqual(["", true]);
});

// P2037 PR 2b-2: the --web page's project is "" (the server fills in its one project), and its model must still load
const runnerOf = (available: boolean): OperationRunner => ({ available: () => available, run: async () => ({ ok: false, refused: true, finding: null }), onChanged: () => {} });
const hostWith = (project: string | null, available = true) => ({ runner: runnerOf(available), drag: { project: () => project, preview: () => {}, settings: () => ({}) } });

test("modelsOf: a project of \"\" (the --web page) gets a loader; no project, no runner or a runner that is not available gets none", () => {
  expect(modelsOf(hostWith(""))).toBeDefined();
  expect(modelsOf(hostWith("/p"))).toBeDefined();
  expect(modelsOf(hostWith(null))).toBeUndefined();
  expect(modelsOf(hostWith("", false))).toBeUndefined();
  expect(modelsOf({})).toBeUndefined();
});

test("modelsOf: one loader for one runner and project, so a redraw asks no file twice; another project gets its own", () => {
  const host = hostWith("/q");
  expect(modelsOf(host)).toBe(modelsOf(host));
  expect(modelsOf(hostWith("/r"))).not.toBe(modelsOf(host));
});
