import { expect, test } from "bun:test";
import { fitWords } from "../src/screen";

// Fakes: a words box with its class, and a ghost that cloneNode(false) copies from it, laid out by the text's length.
test("the ghost carries the box's class (its font and line height), and the tallest step's height is set", () => {
  const ghosts: any[] = [];
  const words: any = {
    className: "words",
    clientWidth: 300,
    style: { height: "" },
    cloneNode() {
      const ghost: any = {
        className: this.className,
        style: { cssText: "", width: "" },
        textContent: "",
        removeAttribute() {},
        remove() {},
        get offsetHeight() {
          return Math.ceil(this.textContent.length / 10) * 24;
        },
      };
      ghosts.push(ghost);
      return ghost;
    },
  };
  const doc: any = { body: { appendChild() {} }, defaultView: null };
  const scene: any = { steps: [{ words: "short" }, { words: "a".repeat(35) }, { words: "twelve chars" }] };
  fitWords(doc, words, scene);
  expect(ghosts[0].className).toBe(words.className);
  expect(ghosts[0].style.cssText).not.toMatch(/font|line-height/); // nothing overrides the class's
  expect(ghosts[0].style.width).toBe("300px");
  expect(words.style.height).toBe("96px"); // 35 chars: 4 lines of 24 px
});

test("P1854: the finished board's sentence is measured with the steps' words, so it is never cut", () => {
  const words: any = {
    clientWidth: 300,
    style: { height: "" },
    cloneNode: () => ({ style: {}, textContent: "", removeAttribute() {}, remove() {}, get offsetHeight() { return Math.ceil(this.textContent.length / 10) * 24; } }),
  };
  const doc: any = { body: { appendChild() {} }, defaultView: null };
  fitWords(doc, words, { steps: [{ words: "short" }], finished_words: "a".repeat(45) } as any);
  expect(words.style.height).toBe("120px");
});
