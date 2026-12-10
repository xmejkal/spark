import { expect, test } from "bun:test";
import { elFor, refusalStrip } from "../src/view_parts";
import { doc, type El } from "./fake_dom";

test("P1809: the refusal strip is a red status box with one line for each of Python's lines", () => {
  const strip = refusalStrip(elFor(doc), ["Not kept.", "Press Keep."]) as unknown as El;
  expect([strip.name, strip.has("outcome"), strip.has("problems"), strip.has("refusal"), strip.attrs.get("role")]).toEqual(["div", true, true, true, "status"]);
  expect(strip.children.map((p) => [p.name, p.textContent])).toEqual([["p", "Not kept."], ["p", "Press Keep."]]);
});
