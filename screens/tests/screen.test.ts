import { expect, test } from "bun:test";
import { open, refuse, showPreview, showTitle } from "../src/screen";
import type { Scene } from "../src/scene";
import type { Preview } from "../src/envelope";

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

// P1595: a refusal over an open preview never leaves the unkept picture without its label.
const preview = { words: "Preview: nothing is kept yet.", written: false, parts: [], joins: [] } as unknown as Preview;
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

// P1545: the board's title is the top row's h1 and the document's title; a scene with no title shows none.
const titled = (title: string | null) => {
  const h1 = { textContent: "", title: "", hidden: false };
  const doc = { title: "spark layout", getElementById: (id: string) => (id === "title" ? h1 : null) } as unknown as Document;
  showTitle(doc, title);
  return { h1, doc };
};
test("the title is shown in the h1, in its tooltip and in the document's title", () => {
  const { h1, doc } = titled("Breadboard");
  expect([h1.textContent, h1.title, h1.hidden, doc.title]).toEqual(["Breadboard", "Breadboard", false, "Breadboard"]);
});
test("no title hides the h1 and leaves the document's title", () => {
  const { h1, doc } = titled(null);
  expect([h1.textContent, h1.hidden, doc.title]).toEqual(["", true, "spark layout"]);
});
