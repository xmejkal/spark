import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { Pick } from "../src/picker";
import { type Scene, sceneOf } from "../src/scene";
import { partsAt } from "../src/screen";

// What spark gives the platform's picker (picker.ts, a copy: its own tests are platform-base's): the scene's parts at the step the person is at.
const scene = sceneOf(
  JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light-xiao.scene.json"), "utf8")),
);
// the parts appear one by one: board at 1, TactileButton at 2, LedRed5mm at 3, R1 at 4 (the walk test pins this)
const at = (n: number, of: Scene = scene): string[] => new Pick(() => partsAt(of, n)).order();

test("the parts that step n shows can be picked, in the scene's order", () => {
  expect(at(1)).toEqual(["board"]);
  expect(at(4)).toEqual(["board", "TactileButton", "LedRed5mm", "R1"]);
});

test("a part with no words is not pickable, though it is drawn", () => {
  const parts = scene.parts!.map((p) => (p.id === "R1" ? { ...p, words: undefined } : p));
  expect(at(9, { ...scene, parts })).toEqual(["board", "TactileButton", "LedRed5mm"]);
});

test("a stopped plan has no part to pick", () => {
  expect(at(9, { ...scene, parts: null })).toEqual([]);
});

test("the pick's words are Python's", () => {
  const pick = new Pick(() => partsAt(scene, 9));
  pick.choose("LedRed5mm");
  expect(pick.words()).toBe(scene.parts!.find((p) => p.id === "LedRed5mm")!.words!);
});

test("Back to a step that hides the picked part clears the pick, and says so once", () => {
  let n = 9;
  const pick = new Pick(() => partsAt(scene, n));
  pick.choose("R1");
  expect(pick.reconcile()).toBe(false);
  n = 3;
  expect([pick.reconcile(), pick.picked, pick.reconcile()]).toEqual([true, null, false]);
});
