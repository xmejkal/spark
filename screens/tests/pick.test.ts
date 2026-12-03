import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { Pick } from "../src/pick";
import { sceneOf } from "../src/scene";

const scene = sceneOf(
  JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light-xiao.scene.json"), "utf8")),
);
// the parts appear one by one: board at 1, TactileButton at 2, LedRed5mm at 3, R1 at 4 (the walk test pins this)

describe("which parts can be picked", () => {
  test("the parts that step n shows, in the scene's order", () => {
    const pick = new Pick(scene);
    expect(pick.order(1)).toEqual(["board"]);
    expect(pick.order(4)).toEqual(["board", "TactileButton", "LedRed5mm", "R1"]);
  });
  test("a part with no words is not pickable, though it is drawn", () => {
    const parts = scene.parts!.map((p) => (p.id === "R1" ? { ...p, words: undefined } : p));
    expect(new Pick({ ...scene, parts }).order(9)).toEqual(["board", "TactileButton", "LedRed5mm"]);
  });
  test("a part the caller's own test refuses is left out", () => {
    expect(new Pick(scene, (id) => id !== "board").order(9)).toEqual(["TactileButton", "LedRed5mm", "R1"]);
  });
  test("a stopped plan has no part to pick", () => {
    expect(new Pick({ ...scene, parts: null }).order(9)).toEqual([]);
  });
});

describe("choosing", () => {
  test("choose picks a pickable part and says whether the pick changed", () => {
    const pick = new Pick(scene);
    expect(pick.choose("LedRed5mm", 9)).toBe(true);
    expect(pick.picked).toBe("LedRed5mm");
    expect(pick.words()).toBe(scene.parts!.find((p) => p.id === "LedRed5mm")!.words!);
  });
  test("choosing the picked part again keeps it and says nothing changed (a radio never clears)", () => {
    const pick = new Pick(scene);
    pick.choose("LedRed5mm", 9);
    expect(pick.choose("LedRed5mm", 9)).toBe(false);
    expect(pick.picked).toBe("LedRed5mm");
  });
  test("a part step n does not show, or the scene lacks, cannot be chosen", () => {
    const pick = new Pick(scene);
    expect(pick.choose("R1", 3)).toBe(false);
    expect(pick.choose("nobody", 9)).toBe(false);
    expect(pick.picked).toBeNull();
    expect(pick.words()).toBeNull();
  });
});

describe("the arrows", () => {
  test("next and previous wrap round the shown parts", () => {
    const pick = new Pick(scene);
    pick.choose("R1", 9);
    expect(pick.move(1, 9)).toBe("board");
    expect(pick.move(-1, 9)).toBe("R1");
    expect(pick.move(-1, 9)).toBe("LedRed5mm");
  });
  test("with nothing picked, the first arrow picks the first part, or the last one going back", () => {
    expect(new Pick(scene).move(1, 9)).toBe("board");
    expect(new Pick(scene).move(-1, 9)).toBe("R1");
  });
  test("a part not shown at the step is skipped", () => {
    const pick = new Pick(scene);
    pick.choose("TactileButton", 3);
    expect(pick.move(1, 3)).toBe("LedRed5mm");
    expect(pick.move(1, 3)).toBe("board");
  });
  test("the only shown part stays picked", () => {
    const pick = new Pick(scene);
    expect(pick.move(1, 1)).toBe("board");
    expect(pick.move(1, 1)).toBe("board");
  });
  test("with no part to pick the arrow picks nothing", () => {
    expect(new Pick({ ...scene, parts: null }).move(1, 9)).toBeNull();
  });
});

describe("a step that hides the pick", () => {
  test("Back to a step that hides the picked part clears the pick, and says so", () => {
    const pick = new Pick(scene);
    pick.choose("R1", 9);
    expect(pick.reconcile(9)).toBe(false);
    expect(pick.reconcile(3)).toBe(true);
    expect(pick.picked).toBeNull();
    expect(pick.reconcile(3)).toBe(false);
  });
});
