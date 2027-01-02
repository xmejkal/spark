// P2135 PR 3b: the pure parts of the page's picture. The drawing itself needs a browser.
import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { scalesOf, smallEnough, stuckBy, stylesFor, xmlSafe } from "../src/page_picture";

const png = (bytes: number) => "data:image/png;base64," + "A".repeat((bytes / 3) * 4);

test("the picture is as sharp as the device up to 2, and a long page is made smaller until a canvas holds it", () => {
  expect(scalesOf(400, 800, 3)[0]).toBe(2);
  expect(scalesOf(400, 800, 1)).toEqual([1, 0.5, 0.25, 0.125]);
  const [first] = scalesOf(1000, 40000, 2);
  expect(first * 40000).toBeLessThanOrEqual(8192);
  const [wide] = scalesOf(8000, 8000, 1);
  expect(wide * 8000 * (wide * 8000)).toBeLessThanOrEqual(16_000_001);
});

test("a picture too large for a note is tried smaller, and none is sent when no size fits or the canvas cannot be read", () => {
  const tried: number[] = [];
  expect(smallEnough([1, 0.5, 0.25], (scale) => (tried.push(scale), png(scale === 1 ? 3_000_000 : 3)))).toBe("AAAA");
  expect(tried).toEqual([1, 0.5]);
  expect(smallEnough([1, 0.5], () => png(3_000_000))).toBeNull();
  expect(smallEnough([1], () => "data:,")).toBeNull();
  expect(smallEnough([1], () => "")).toBeNull();
});

test("the cap is the note's own", () => {
  const kept = readFileSync(join(import.meta.dir, "../../scripts/platform_base/memory/feedback.py"), "utf8").match(/^PICTURE_MAX_BYTES = (.*?)( *#.*)?$/m)![1];
  const most = kept.split("*").reduce((all, n) => all * Number(n.trim().replaceAll("_", "")), 1);
  expect(smallEnough([1], () => png(Math.floor(most / 3) * 3))).not.toBeNull();
  expect(smallEnough([1], () => png((Math.floor(most / 3) + 2) * 3))).toBeNull();
});

test("a vh of the page's styles stays the height of the person's window", () => {
  expect(stylesFor("a { max-height: 55vh; min-height: .5vh } b { color: red }", 800)).toBe("a { max-height: 440px; min-height: 4px } b { color: red }");
});

test("a control character in the page's words does not lose the picture", () => {
  expect(xmlSafe("a\u0000b\u001bc\n\td")).toBe("abc\n\td");
});

test("a sticky row is measured from its own place and sticks again after", () => {
  const style = { position: "", top: "", bottom: "" };
  const row = { style, getBoundingClientRect: () => ({ top: style.position === "relative" ? 1900 : 400 }) } as unknown as HTMLElement;
  expect(stuckBy(row)).toBe(-1500);
  expect(style).toEqual({ position: "", top: "", bottom: "" });
});
