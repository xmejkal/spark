import { expect, test } from "bun:test";
import { elFor, refusalParts } from "../src/view_parts";
import { doc } from "./fake_dom";

test("P1809: the refusal strip is a red status box with the sentence, and the fix is its own muted line outside it", () => {
  const [strip, fix, none] = refusalParts(elFor(doc), ["Not kept.", "Press Keep."]) as unknown as import("./fake_dom").El[];
  expect([strip.name, strip.has("outcome"), strip.has("problems"), strip.has("refusal-strip"), strip.attrs.get("role")]).toEqual(["div", true, true, true, "status"]);
  expect(strip.children.map((p) => [p.name, p.textContent])).toEqual([["p", "Not kept."]]);
  expect([fix.name, fix.className, fix.textContent, none]).toEqual(["p", "refusal-fix", "Press Keep.", undefined]);
});

test("P1809: a refusal with no fix is the strip alone", () => {
  expect(refusalParts(elFor(doc), ["Not kept."]).length).toBe(1);
});
