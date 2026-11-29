import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

const root = join(import.meta.dir, "..");
const built = Bun.spawnSync(["bun", join(root, "build_app.ts")]);
const html = readFileSync(join(root, "dist/app.html"), "utf8");

test("the build succeeded and made one file with the script inline", () => {
  expect(built.exitCode).toBe(0);
  expect(html).toContain("<script>");
  expect(html).not.toContain("<!--APP_SCRIPT-->");
});

test("no outside address: no src, href, @import, url() or http(s) address", () => {
  expect(html).not.toMatch(/\bsrc\s*=|\bhref\s*=|@import|url\(/);
  expect(html).not.toMatch(/https?:\/\//);
});

test("the label, Back, Next, no Keep, a system font", () => {
  expect(html).toContain("A mock, no spark call");
  expect(html).toContain('id="back"');
  expect(html).toContain('id="next"');
  expect(html).not.toMatch(/keep/i);
  expect(html).toContain("system-ui");
});

test("the one context text of a step", () => {
  expect(html).toContain("The person looks at step ");
  expect(html).toContain(" of the breadboard sheet.");
});
