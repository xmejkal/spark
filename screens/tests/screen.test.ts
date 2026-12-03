import { expect, test } from "bun:test";
import { refuse } from "../src/screen";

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
