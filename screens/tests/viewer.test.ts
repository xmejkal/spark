import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { sceneOf } from "../src/scene";
import { firstStep, lastStep, partsAt, stepFrom, wordsAt } from "../src/player";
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

describe("a perfboard with its parts", () => {
  const board = sceneOf(
    JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light.perfboard.scene.json"), "utf8")),
  );
  test("it opens at step 1 of 5 with no part, and each Next puts one part on its pads", () => {
    expect([firstStep(board), lastStep(board)]).toEqual([1, 5]);
    expect(partsAt(board, 1)).toEqual([]);
    expect([2, 3, 4, 5].map((n) => partsAt(board, n))).toEqual([
      ["board"],
      ["board", "TactileButton"],
      ["board", "TactileButton", "LedRed5mm"],
      ["board", "TactileButton", "LedRed5mm", "R1"],
    ]);
    expect([stepFrom(board, 1, 1), stepFrom(board, 5, 1), stepFrom(board, 1, -1)]).toEqual([2, 5, 1]);
  });
  test("each step says which part goes on which pads", () => {
    expect(wordsAt(board, 1)).toContain("Lay the perfboard");
    expect(wordsAt(board, 5)).toBe("Put R1 on the perfboard, its pins on the pads a22, a28.");
  });
  test("it is a perfboard with its picture, a dot on each pin and no join", () => {
    expect(board.surface.kind).toBe("perfboard");
    expect(board.svg).toContain("<circle");
    expect(board.svg).toContain('data-pin="1"');
    expect(board.joins).toEqual([]);
  });
});
