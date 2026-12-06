import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { sceneOf } from "../src/scene";
import { firstStep, joinsAt, lastStep, partsAt, stepFrom, wordsAt } from "../src/player";
import { faceOrderOf, nameAt } from "../src/viewer";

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
    expect(wordsAt(board, 5)).toBe("Put R1, a 330Ω resistor: end 1 in pad a22, end 2 in pad a28.");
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
    for (const step of [6, 7, 8, 9, 10]) expect(board.svg!.match(new RegExp(`data-step="${step}"`, "g"))).toHaveLength(step === 7 ? 3 : 2); // step 7's second group is the button's part link (P1540)
    expect(board.svg!.match(/class="part-link" data-step="7"/g)).toHaveLength(1);
    expect(board.joins!.every((j) => j.kind === "bare-wire")).toBe(true);
  });
});

describe("each face's children as mount left them (P1631)", () => {
  test("every face group holds its own children in their order", () => {
    const front = { children: [{ name: "body" }, { name: "trail" }, { name: "part" }] };
    const back = { children: [{ name: "body" }, { name: "joint" }] };
    const svg = { querySelectorAll: () => [front, back] } as unknown as ParentNode;
    const order = [...faceOrderOf(svg).values()];
    expect(order.map((kids) => kids.map((c) => (c as unknown as { name: string }).name))).toEqual([["body", "trail", "part"], ["body", "joint"]]);
  });
});

