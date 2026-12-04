import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { sceneOf } from "../src/scene";
import { firstStep, joinsAt, lastStep, partsAt, stepFrom, wordsAt } from "../src/player";
import { nameAt } from "../src/viewer";

const scene = sceneOf(
  JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light-xiao.scene.json"), "utf8")),
);

describe("the name under the pointer", () => {
  test("a part's id gives the part's own record, with its pins' holes", () => {
    const r1 = nameAt(scene, "R1");
    expect(r1).toEqual(scene.parts!.find((p) => p.id === "R1")!);
    expect(r1 && "pins" in r1 && r1.pins.length).toBe(2);
  });
  test("a join's step gives the join's own record, with its ends and holes", () => {
    const join = nameAt(scene, 5);
    expect(join).toEqual(scene.joins!.find((j) => j.step === 5)!);
    expect(join && "ends" in join && join.holes.length).toBeGreaterThan(0);
  });
  test("an id the scene lacks gives null", () => {
    expect(nameAt(scene, "nothing")).toBeNull();
    expect(nameAt(scene, 99)).toBeNull();
  });
  test("a scene of a stopped plan gives null", () => {
    expect(nameAt({ ...scene, parts: null, joins: null }, "R1")).toBeNull();
  });
});

describe("a perfboard with its parts and its solder trails", () => {
  const board = sceneOf(
    JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light.perfboard.scene.json"), "utf8")),
  );
  test("it opens at step 1 of 10 with no part, and each Next puts one part on its pads, then one trail", () => {
    expect([firstStep(board), lastStep(board)]).toEqual([1, 10]);
    expect(partsAt(board, 1)).toEqual([]);
    expect([2, 3, 4, 5].map((n) => partsAt(board, n))).toEqual([
      ["board"],
      ["board", "TactileButton"],
      ["board", "TactileButton", "LedRed5mm"],
      ["board", "TactileButton", "LedRed5mm", "R1"],
    ]);
    expect(partsAt(board, 10)).toEqual(["board", "TactileButton", "LedRed5mm", "R1"]);
    expect([stepFrom(board, 1, 1), stepFrom(board, 10, 1), stepFrom(board, 1, -1)]).toEqual([2, 10, 1]);
  });
  test("each step says which part goes on which pads, and each trail where it runs", () => {
    expect(wordsAt(board, 1)).toContain("Lay the perfboard");
    expect(wordsAt(board, 5)).toBe("Put R1 on the perfboard, its pins on pads a22 and a28.");
    expect(wordsAt(board, 10)).toContain("Solder a trail on the back face from pad a22 (R1 end 1)");
  });
  test("each trail shows at its own step and after it, and none before", () => {
    expect(board.joins!.map((j) => j.step)).toEqual([6, 7, 8, 9, 10]);
    expect([5, 6, 7, 10].map((n) => joinsAt(board, n))).toEqual([[], [6], [6, 7], [6, 7, 8, 9, 10]]);
  });
  test("it is a perfboard with its picture, a dot on each pin and a trail on each face for each join", () => {
    expect(board.surface.kind).toBe("perfboard");
    expect(board.svg).toContain("<circle");
    expect(board.svg).toContain('data-pin="1"');
    expect(board.svg!.match(/class="trail"/g)).toHaveLength(10);
    expect(board.svg!.match(/data-face="(front|back)"/g)).toHaveLength(2);
    for (const step of [6, 7, 8, 9, 10]) expect(board.svg!.match(new RegExp(`data-step="${step}"`, "g"))).toHaveLength(2);
    expect(board.joins!.every((j) => j.kind === "bare-wire")).toBe(true);
  });
});

// The App holds the host's channel, so a picture that can run code is not drawn (D2 on #2139).
import { type Node_, unsafeIn } from "../src/viewer";
const el = (localName: string, attrs: Record<string, string> = {}, ...children: Node_[]): Node_ => ({
  localName,
  attributes: Object.entries(attrs).map(([name, value]) => ({ name, value })),
  children,
});
describe("a picture that can run code is refused", () => {
  const wrap = (...c: Node_[]) => el("svg", { viewBox: "0 0 1 1" }, el("g", { "data-part": "R1" }, ...c));
  test("a plain picture passes, its data- and class attributes too", () => {
    expect(unsafeIn(wrap(el("rect", { class: "part", "data-step": "2", width: "3" }), el("title")))).toBe(false);
  });
  test("a script, a foreignObject, at any depth and in any case", () => {
    expect(unsafeIn(wrap(el("script")))).toBe(true);
    expect(unsafeIn(wrap(el("foreignObject")))).toBe(true);
    expect(unsafeIn(wrap(el("g", {}, el("SCRIPT"))))).toBe(true);
  });
  test("an event attribute, on the root or deep, in any case", () => {
    expect(unsafeIn(wrap(el("image", { onerror: "parent.postMessage(1,'*')" })))).toBe(true);
    expect(unsafeIn(wrap(el("rect", { onClick: "x" })))).toBe(true);
    expect(unsafeIn(el("svg", { onload: "x" }))).toBe(true);
  });
  test("a javascript: link, with its disguises", () => {
    expect(unsafeIn(wrap(el("a", { href: "javascript:alert(1)" })))).toBe(true);
    expect(unsafeIn(wrap(el("a", { "xlink:href": " JaVa\tScript:alert(1)" })))).toBe(true);
    expect(unsafeIn(wrap(el("a", { href: "#part" })))).toBe(false);
  });
  test("an animation that sets an event attribute", () => {
    expect(unsafeIn(wrap(el("set", { attributeName: "onmouseover", to: "x" })))).toBe(true);
    expect(unsafeIn(wrap(el("set", { attributeName: "opacity", to: "0" })))).toBe(false);
  });
  test("every picture spark draws passes", () => {
    for (const name of ["button-light-xiao.scene.json", "button-light.perfboard.scene.json", "edit-layout-preview.answer.json"]) {
      const svg = (JSON.parse(readFileSync(join(import.meta.dir, "fixtures", name), "utf8")) as any);
      const text: string = svg.data.svg ?? svg.data.scene.svg;
      expect(/<script|<foreignObject|\son[a-z]+=|javascript:/i.test(text)).toBe(false);
    }
  });
});
