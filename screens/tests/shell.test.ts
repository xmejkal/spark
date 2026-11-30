import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";

for (const name of ["app.html", "page.html"]) {
  const html = readFileSync(join(import.meta.dir, "..", "shells", name), "utf8");
  test(`${name}: the step line stands above the words, and the words have a fixed height`, () => {
    expect(html.indexOf('id="step"')).toBeGreaterThan(-1);
    expect(html.indexOf('id="step"')).toBeLessThan(html.indexOf('id="words"'));
    expect(html).toMatch(/#words \{[^}]*font-size: 17px;[^}]*font-weight: bold;[^}]*height: 72px;[^}]*overflow: hidden/);
  });
}
