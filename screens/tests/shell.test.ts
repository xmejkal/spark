import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { collectFaces } from "../src/faces";
import { sceneOf } from "../src/scene";

// The fixture's own face names, from its svg text.
const perfboard = sceneOf(
  JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light.perfboard.scene.json"), "utf8")),
);
const groups = [...(perfboard.svg ?? "").matchAll(/<g data-face="([^"]*)"([^>]*)>/g)].map((m) => ({
  dataset: { face: m[1], box: m[2].match(/data-box="([^"]*)"/)?.[1] },
  setAttribute() {},
  removeAttribute() {},
}));
const faceKeys = [...collectFaces(groups).keys()];

// The one stylesheet of both shells (P1460): a CSS assert finds its rule in it, a markup assert in the shell.
const css = readFileSync(join(import.meta.dir, "..", "shells", "viewer.css"), "utf8");

for (const name of ["app.html", "page.html"]) {
  const html = readFileSync(join(import.meta.dir, "..", "shells", name), "utf8") + "\n" + css;
  // P1705: the change list, hidden until a preview shows it, under the board and before Back and Next, with the shell's words.
  test(`${name}: the change list holds the shell's labels, stands under the board, and its buttons are the PO's look`, () => {
    expect(html).toMatch(/<div id="changes" data-label="Changes:" data-looking-label="Looking at \(preview, not kept\):" data-hint="Click it again, press Esc, or click the empty board: all changes come back\." hidden><\/div>/);
    expect(html.indexOf('id="sheet"')).toBeLessThan(html.indexOf('id="changes"'));
    expect(html.indexOf('id="changes"')).toBeLessThan(html.indexOf("<nav>"));
    expect(html).toMatch(/#changes button\[aria-pressed="true"\] \{[^}]*border-color: #15181D/);
  });
  test(`${name}: P1636 the sheet holds the shell's words of the trail drag, and the refused readout is red`, () => {
    expect(html).toMatch(/<div id="sheet"[^>]*data-grab-label="Drag to lay this trail through another pad\."/);
    expect(html).toMatch(/<div id="sheet"[^>]*data-back-label="Show the back face to move a trail\."/);
    expect(html).toMatch(/<div id="sheet"[^>]*data-enter-label="Enter to move\."/);
    expect(html).toMatch(/<div id="sheet"[^>]*data-checking-label="Through \{place\}, checking"/);
    expect(html).toMatch(/<div id="sheet"[^>]*data-failed-label="Could not check this pad: the chat did not pass the call to spark\."/);
    expect(html).toMatch(/#readout\.refused \{ color: #B00020; \}/);
  });
  test(`${name}: P1637 the sheet holds the shell's words of the breadboard drag, with the word hole`, () => {
    expect(html).toMatch(/<div id="sheet"[^>]*data-hole-grab-label="Drag a pin or a jumper's end to a hole\."/);
    expect(html).toMatch(/<div id="sheet"[^>]*data-hole-enter-label="Enter to move the picked part\."/);
    expect(html).toMatch(/<div id="sheet"[^>]*data-hole-last-label="Go to the last step to move a part\."/);
    expect(html).toMatch(/<div id="sheet"[^>]*data-hole-again-label="A new move replaces the one shown\."/);
    expect(html).toMatch(/<div id="sheet"[^>]*data-hole-holding-label="Holding \{part\} by pin \{pin\}\. Over \{hole\}: checking\. Arrows move it, Enter drops it, Esc puts it back\."/);
    expect(html).toMatch(/<div id="sheet"[^>]*data-hole-checking-label="Hole \{place\}, checking"/);
    expect(html).toMatch(/<div id="sheet"[^>]*data-hole-failed-label="Could not check this hole: /);
  });
  test(`${name}: the step line stands above the words, in 17 px bold, and nothing is clamped`, () => {
    expect(html.indexOf('id="step"')).toBeGreaterThan(-1);
    expect(html.indexOf('id="step"')).toBeLessThan(html.indexOf('id="words"'));
    expect(html).toMatch(/\.words \{[^}]*font-size: 17px;[^}]*font-weight: bold;/);
    expect(html).toMatch(/<p id="words" class="words"/);
    expect(html).not.toMatch(/\.words \{[^}]*(line-clamp|ellipsis)/); // P1460: the title below is clamped, the words never
    expect(html).not.toMatch(/\.words \{[^}]*(max-height|overflow: hidden)/);
  });
  // P1524: the top row and the faces control.
  test(`${name}: a top row holds the step line at its left and the faces control at its right, above the words`, () => {
    const header = html.match(/<header id="top">([\s\S]*?)<\/header>/);
    expect(header).not.toBeNull();
    expect(html.indexOf('<header id="top">')).toBeLessThan(html.indexOf('id="words"'));
    const row = header![1];
    expect(row.indexOf('id="step"')).toBeGreaterThan(-1);
    expect(row.indexOf('id="step"')).toBeLessThan(row.indexOf('id="faces"'));
    expect(row).toMatch(/<div id="faces" role="group" aria-label="Faces" hidden>/);
  });
  // P1545: the board's title, an h1 at the top row's left, over the step line.
  test(`${name}: the top row's h1 holds the board's title, over the step line`, () => {
    const row = html.match(/<header id="top">([\s\S]*?)<\/header>/)![1];
    expect(row).toMatch(/<h1 id="title"/);
    expect(row.indexOf('id="title"')).toBeLessThan(row.indexOf('id="step"'));
    expect(row.indexOf('id="step"')).toBeLessThan(row.indexOf('id="faces"'));
  });
  test(`${name}: three native buttons, Both faces, Front face, Back face, with the fixture's face names as data-face`, () => {
    const buttons = [...html.matchAll(/<button type="button" data-face="([^"]*)" aria-pressed="(true|false)">([^<]*)<\/button>/g)];
    expect(buttons.map((m) => m[3])).toEqual(["Both faces", "Front face", "Back face"]);
    expect(buttons.map((m) => m[1])).toEqual(["", ...faceKeys]);
    expect(buttons.map((m) => m[2])).toEqual(["true", "false", "false"]);
  });
  test(`${name}: [hidden] hides the control, the chosen state beats hover, and the buttons have the 44 px look`, () => {
    expect(html).toMatch(/\[hidden\] \{ ?display: none/);
    expect(html).toMatch(
      /#faces button\[aria-pressed="true"\],\s*#faces button\[aria-pressed="true"\]:hover \{[^}]*background: #15181D;[^}]*color: #FFFFFF/,
    );
    expect(html.indexOf("#faces button:hover")).toBeGreaterThan(-1);
    expect(html.indexOf("#faces button:hover")).toBeLessThan(html.indexOf('#faces button[aria-pressed="true"]'));
    expect(html).toMatch(/min-height: 44px/);
    expect(html).toMatch(/outline: 2px solid #0F766E; outline-offset: 2px/);
    expect(html).toMatch(/dashed #C9C3B6/);
  });
  test(`${name}: #faces[hidden] hides the control after the #faces rule, whose display would win, and #faces does not clip its buttons' focus ring`, () => {
    const rule = html.indexOf("#faces {");
    expect(rule).toBeGreaterThan(-1);
    expect(html.indexOf("#faces[hidden] { display: none; }")).toBeGreaterThan(rule);
    expect(html.match(/#faces \{([^}]*)\}/)![1]).not.toMatch(/overflow/);
    expect(html).toMatch(/#faces button:first-child \{[^}]*border-radius: 7px 0 0 7px/);
    expect(html).toMatch(/#faces button:last-child \{[^}]*border-radius: 0 7px 7px 0/);
  });
  // P1460: the body is the card, and a long title takes two lines at most (its tooltip, set by screen.ts, holds it whole)
  test(`${name}: the body is the white card with its rim, the step line is 13 px 600 #5B6270, the title clamps to two lines`, () => {
    expect(html).toMatch(/body \{[^}]*background: #FFFFFF;[^}]*border: 1px solid #E4E1D8;[^}]*border-radius: 12px/);
    expect(html).toMatch(/#step \{[^}]*font: 600 13px[^}]*color: #5B6270/);
    expect(html).toMatch(/#heading \{[^}]*flex: 1 1 12rem;[^}]*min-width: 0/);
    expect(html).toMatch(/#top h1 \{[^}]*-webkit-line-clamp: 2/);
  });
  test(`${name}: the picture sits in the canvas's box`, () => {
    expect(html).toMatch(/#sheet \{[^}]*background: #ECEAE4;[^}]*padding: 8px;[^}]*border-radius: 12px/);
  });
  // P1768: the plain show-layout opens on the finished board; this button, hidden at step 1, walks it from the first.
  test(`${name}: a "Wire it step by step" button follows Back and Next, a real button, hidden until screen.ts shows it`, () => {
    expect(html).toMatch(/<button id="next" type="button">Next<\/button>\s*<button id="steps" type="button" hidden>Wire it step by step<\/button>\s*<\/nav>/);
  });
  // P1483: the pick's words that the shell holds, and the order a Tab walks.
  test(`${name}: the picture names its radiogroup, and a polite readout with its label follows it, before Back and Next`, () => {
    expect(html).toMatch(/<div id="sheet" data-pick-label="Pick a part"[^>]*>/);
    expect(html).toMatch(/<p id="readout"[^>]* data-label="Picked" aria-live="polite">/);
    expect(html.indexOf('id="sheet"')).toBeLessThan(html.indexOf('id="readout"'));
    expect(html.indexOf('id="readout"')).toBeLessThan(html.indexOf('id="back"'));
  });
  test(`${name}: the readout holds the label for the part under the pointer (P1460)`, () => {
    expect(html).toMatch(/<p id="readout"[^>]* data-hover-label="Under the pointer"/);
  });
  // P1592: the action row, only in the App's shell (the dev page has no runner): one quiet toggle, its two context lines are the shell's data.
  if (name === "app.html") {
    test(`${name}: the action row, hidden, holds Keep this move (P1577) and the kept-board toggle with its two context lines; it sits after the pickbar and before Back and Next`, () => {
      expect(html).toMatch(/<div id="moves" hidden>\s*<button id="keep" type="button" data-busy="Keeping…" data-keeping="Keeping this move…" data-failed="Could not keep it: the chat did not pass the call to spark\. Check the layout before you go on\." data-told-refused="Keep refused \(scene_changed\): the layout changed since the preview\. Nothing kept\." data-told-failed="Keep failed: the host refused the App's call\. It is not known that anything was kept\.">Keep this move<\/button>\s*<button id="kept" type="button" aria-pressed="false" data-told-kept="[^"]+" data-told-move="[^"]+">Show the kept board<\/button>\s*<span id="keepnote" role="status" data-on-page="Keep is not available here: spark reports a problem with this board, so it cannot tell whether the layout changed\. Nothing is kept yet: press Show the kept board to see it where it was\." hidden>Keep is not available here: [^<]+ Ask Claude to keep it\.<\/span>\s*<\/div>/);
      expect(html.indexOf('id="pickbar"')).toBeLessThan(html.indexOf('id="moves"'));
      expect(html.indexOf('id="moves"')).toBeLessThan(html.indexOf('id="back"'));
      expect(html).toMatch(/body:has\(#moves\[data-board="kept"\]\) #strip\[hidden\] \{ display: block; visibility: hidden; \}/);
      expect(html).toMatch(/#moves\[hidden\] \{ display: none; \}/);
      expect(html).toMatch(/#kept\[aria-pressed="true"\][^{]*\{[^}]*background: #EEF0F3;[^}]*border-color: #15181D/);
    });
    // P1629: the History line, hidden, after Back and Next; each button holds its own words and its why is a span it describes it by.
    test(`${name}: the History line holds Undo and Redo with their words, each with the why of a button that cannot run, after Back and Next`, () => {
      expect(html).toMatch(/<div id="history" hidden>\s*<span id="history-words" data-nothing="Nothing to undo\. No layout edit is kept yet\."><\/span>\s*<button id="undo" type="button" aria-describedby="undo-why" data-busy="Undoing…"[^>]* data-failed="Could not undo it:[^"]+" data-told-refused="Undo refused \(scene_changed\)[^"]+" data-told-failed="Undo failed:[^"]+">Undo<\/button>\s*<span id="undo-why" hidden data-none="[^"]+" data-proof="[^"]+" data-listing="[^"]+"><\/span>\s*<button id="redo" type="button" aria-describedby="redo-why" data-busy="Redoing…"[^>]*>Redo<\/button>\s*<span id="redo-why" hidden data-none="[^"]+" data-proof="[^"]+" data-listing="[^"]+"><\/span>\s*<\/div>/);
      expect(html.indexOf('id="next"')).toBeLessThan(html.indexOf('id="history"'));
      expect(html).toMatch(/#undo\[aria-disabled="true"\], #redo\[aria-disabled="true"\] \{ border: 1px dashed/);
    });
  }
  test(`${name}: Tell Claude and Copy follow the readout, hidden until a pick, and the failure's words are the button's own`, () => {
    expect(html).toMatch(/<div id="pickbar" hidden>\s*<button id="tell" type="button" data-failed="Not sent, use Copy">Tell Claude<\/button>\s*<button id="copy" type="button">Copy<\/button>\s*<span id="told" role="status"><\/span>\s*<\/div>/);
    expect(html.indexOf('id="readout"')).toBeLessThan(html.indexOf('id="pickbar"'));
    expect(html.indexOf('id="pickbar"')).toBeLessThan(html.indexOf('id="back"'));
    expect(html).toMatch(/#pickbar\[hidden\] \{ display: none; \}/);
    expect(html).toMatch(/#pickbar button \{[^}]*min-height: 44px/);
  });
  test(`${name}: a focused part shows the teal outline, and the page's other live region is the step's words`, () => {
    expect(html).toMatch(/#sheet g\[role="radio"\]:focus-visible \{ outline: 2px solid #0F766E; outline-offset: 2px; \}/);
    expect(html.match(/aria-live="polite"/g)).toHaveLength(2);
  });
}

// P1689: each label the needs page reads is on the journey's root in app.html (the page's own words, never TypeScript's).
// P1901: each label the shopping list page reads is on the journey's root too.
test("app.html holds every data-shopping label that ShoppingView.paint reads", () => {
  const html = readFileSync(join(import.meta.dir, "..", "shells", "app.html"), "utf8");
  const source = readFileSync(join(import.meta.dir, "..", "src", "shopping_view.ts"), "utf8");
  const read = new Set([...source.matchAll(/(?:words\.|")(shopping[A-Z][A-Za-z]+)/g)].map((m) => m[1]));
  for (const key of ["shoppingPrint", "shoppingBack", "shoppingQty", "shoppingPart", "shoppingMaker", "shoppingFor", "shoppingWhere"]) expect(read.has(key)).toBe(true);
  for (const key of read) expect(html).toContain("data-" + key.replace(/[A-Z]/g, (c) => "-" + c.toLowerCase()) + '="');
  expect(html).toContain('data-needs-shopping="Shopping list (print)"');
  expect(html).not.toContain("data-shopping-title"); // the title is Python's data, "Shopping list for lamp"
});

test("app.html holds every data-needs label that NeedsView.paint reads", () => {
  const html = readFileSync(join(import.meta.dir, "..", "shells", "app.html"), "utf8");
  const source = ["needs_view.ts", "part_pictures.ts"].map((name) => readFileSync(join(import.meta.dir, "..", "src", name), "utf8")).join("\n"); // P1690: the picture words moved to part_pictures.ts
  const read = new Set([...source.matchAll(/(?:label\(|words\.|words\[)"(needs[A-Za-z]+)"/g)].map((m) => m[1]));
  const dataName = (key: string) => "data-" + key.replace(/[A-Z]/g, (c) => "-" + c.toLowerCase());
  for (const key of ["needsPickThis", "needsKeep", "needsNotNow", "needsNoCandidates", "needsFree", "needsHeldBy", "needsPickedFor", "needsHeldHere", "needsToGet", "needsAside", "needsUnsafe", "needsNow", "needsAfter", "needsBusy", "needsNoPicture", "needsUsedIn", "needsWorkFold", "needsOwnedNow", "needsOwnedCount", "needsOwnedYes", "needsOwnedNo"]) expect(read.has(key)).toBe(true);
  read.delete("needsIn"); // the "in" word is built from Python's `in`: shelf, project, library, catalog (below)
  for (const key of read) expect(html).toContain(dataName(key) + '="');
  for (const where of ["Shelf", "Project", "Library", "Catalog"]) expect(html).toContain(dataName("needsIn" + where) + '="'); // P1769: catalog, which the needs page showed raw
});

// P1690: each label the build page reads is on the journey's root in app.html.
test("app.html holds every data-build label that BuildView.paint reads", () => {
  const html = readFileSync(join(import.meta.dir, "..", "shells", "app.html"), "utf8");
  const source = readFileSync(join(import.meta.dir, "..", "src", "build_view.ts"), "utf8");
  const read = new Set([...source.matchAll(/(?:words\.|words, ")(build[A-Za-z]+)/g)].map((m) => m[1]));
  expect([...read].sort()).toEqual(["buildAgain", "buildBoard", "buildBuilt", "buildCameBack", "buildFailed", "buildLastEnded", "buildMissing", "buildRun", "buildStopped", "buildThen", "buildUnserved", "buildWaiting", "buildWorking"]);
  for (const key of read) expect(html).toContain("data-" + key.replace(/[A-Z]/g, (c) => "-" + c.toLowerCase()) + '="');
  expect(html).toMatch(/data-build-stopped="[^"]*Start spark again/);
});

// P1732: each label the home and the maker's bar read is on the journey's root in app.html, with the shell's own words.
test("app.html holds every data-home label that FlowView and the Home bar read", () => {
  const html = readFileSync(join(import.meta.dir, "..", "shells", "app.html"), "utf8");
  const read = new Set([
    ...readFileSync(join(import.meta.dir, "..", "src", "flow_view.ts"), "utf8").matchAll(/words\.(home[A-Za-z]*)/g),
    ...readFileSync(join(import.meta.dir, "..", "src", "maker_mode.ts"), "utf8").matchAll(/words\.(home)\b/g),
  ].map((m) => m[1]));
  expect([...read].sort()).toEqual(["home", "homeDev", "homeDrawer", "homeNext", "homeProjects", "homeStations"]);
  expect(html).toMatch(/data-home="Home" data-home-next="NEXT" data-home-stations="Where the project stands" data-home-dev="For developers"/);
});

// P1769: each label the store screen reads is on the journey's root in app.html, the chips' names too (built from Python's filter names).
test("app.html holds every data-drawer label that DrawerView.paint reads", () => {
  const html = readFileSync(join(import.meta.dir, "..", "shells", "app.html"), "utf8");
  const source = readFileSync(join(import.meta.dir, "..", "src", "drawer_view.ts"), "utf8");
  const dataName = (key: string) => "data-" + key.replace(/[A-Z]/g, (c) => "-" + c.toLowerCase());
  const read = new Set([...source.matchAll(/label\("((?:drawer|home)[A-Za-z]+)"/g)].map((m) => m[1]));
  read.delete("drawerFilter"); // built from the chips' filter names (below)
  for (const key of ["homeDrawer", "drawerYes", "drawerNo", "drawerClear", "drawerFree", "drawerInNamed", "drawerUnknown", "drawerChange", "drawerPreview"]) expect(read.has(key)).toBe(true);
  for (const key of read) expect(html).toContain(dataName(key) + '="');
  for (const chip of ["All", "Held", "Known", "Unsure"]) expect(html).toContain(dataName("drawerFilter" + chip) + '="');
  expect(html).toContain('data-home-drawer="Your drawer"');
});

// P1690: each label the requirements page reads is on the journey's root in app.html.
test("app.html holds every data-requirements label that RequirementsView.paint reads", () => {
  const html = readFileSync(join(import.meta.dir, "..", "shells", "app.html"), "utf8");
  const source = readFileSync(join(import.meta.dir, "..", "src", "requirements_view.ts"), "utf8");
  const read = new Set([...source.matchAll(/label\("(requirements[A-Za-z]+)"\)/g)].map((m) => m[1]));
  expect([...read].sort()).toEqual(["requirementsBoard", "requirementsBuild", "requirementsKeep", "requirementsMine", "requirementsParts", "requirementsRemove", "requirementsShelved", "requirementsUnplaced", "requirementsUnserved", "requirementsWritten"]);
  for (const key of read) expect(html).toContain("data-" + key.replace(/[A-Z]/g, (c) => "-" + c.toLowerCase()) + '="');
});

// P1791: the add screen's labels and the scenario row's words for the page are on the journey's root, and the App keeps its own scenario words.
test("app.html holds the add screen's labels and the scenario row's page words, and the App's scenario words stay", () => {
  const html = readFileSync(join(import.meta.dir, "..", "shells", "app.html"), "utf8");
  const source = readFileSync(join(import.meta.dir, "..", "src", "add_surface_view.ts"), "utf8");
  const read = new Set([...source.matchAll(/words\.(addSurface[A-Za-z]+)/g)].map((m) => m[1]));
  expect([...read].sort()).toEqual(["addSurfaceHeading", "addSurfaceKept", "addSurfaceLine", "addSurfaceSentence"]);
  for (const key of read) expect(html).toContain("data-" + key.replace(/[A-Z]/g, (c) => "-" + c.toLowerCase()) + '="');
  expect(html).toContain('data-add-surface-heading="Add a perfboard"');
  expect(html).toContain('data-scenario-none-found="This project has no scenario yet. Ask Claude to write one."');
  expect(html).toContain('data-scenario-none-found-on-page="This project has no scenario yet. A scenario is a file under sim/scenarios/ that says what the simulation does. Write one there, or open Claude Code in this project and ask it."');
});

// P1691: each label the firmware pages read is on the journey's root in app.html.
test("app.html holds every data-check, data-scenario and data-image label that the firmware views read", () => {
  const html = readFileSync(join(import.meta.dir, "..", "shells", "app.html"), "utf8");
  const dataName = (key: string) => "data-" + key.replace(/[A-Z]/g, (c) => "-" + c.toLowerCase());
  const read = (file: string, prefix: string) => {
    const source = readFileSync(join(import.meta.dir, "..", "src", file), "utf8");
    return new Set([...source.matchAll(new RegExp(`(?:words\\.|words, "|name, ")(${prefix}[A-Za-z]+)`, "g"))].map((m) => m[1]));
  };
  for (const [file, prefix] of [["check_view.ts", "check"], ["scenario_view.ts", "scenario"], ["image_view.ts", "image"]] as const)
    for (const key of read(file, prefix)) if (key !== "checkState") expect(html).toContain(dataName(key) + '="');
  const design = readFileSync(join(import.meta.dir, "..", "src", "design_check_view.ts"), "utf8"); // P1790: the design page's labels, the toolbar's (the view builds their keys from its prefix) and the body's
  for (const key of ["designRun", "designAgain", "designWaiting", "designStopped", "designWritten", ...new Set([...design.matchAll(/words\.(design[A-Za-z]+)/g)].map((m) => m[1]))]) expect(html).toContain(dataName(key) + '="');
  for (const key of ["checkStateNoneRecorded", "checkStateNotChecked", "yesFills", "scenarioNoneFound", "scenarioStopped", "imageStopped", "checkStopped"]) expect(html).toContain(dataName(key) + '="');
});

// P1692: each label the deploy and look pages read is on the journey's root in app.html, and the strip and the pre-wrapped findings keep their box in the stylesheet.
test("app.html holds every data-deploy and data-look label that the two views read, and viewer.css reserves the strip", () => {
  const html = readFileSync(join(import.meta.dir, "..", "shells", "app.html"), "utf8");
  const dataName = (key: string) => "data-" + key.replace(/[A-Z]/g, (c) => "-" + c.toLowerCase());
  for (const [file, prefix] of [["deploy_view.ts", "deploy"], ["look_view.ts", "look"]] as const) {
    const source = readFileSync(join(import.meta.dir, "..", "src", file), "utf8");
    const read = new Set([...source.matchAll(new RegExp(`(?:words\\.|words, ")(${prefix}[A-Za-z]+)`, "g"))].map((m) => m[1]));
    expect(read.size).toBeGreaterThan(3);
    for (const key of read) expect(html).toContain(dataName(key) + '="');
  }
  expect(html).toContain('data-deploy-dry-run="Checks the plan only. Nothing is flashed."');
  expect(html).toMatch(/data-look-erase-warning="This line erases ALL of the board's flash/);
  expect(css).toMatch(/#journey \.deploy-strip \{[^}]*min-height: 3\.4em/);
  expect(css).toMatch(/#journey \.field\.checkbox \{[^}]*display: flex[^}]*row-reverse/); // a checkbox stands beside its label
  expect(css).toMatch(/#journey \.findings \{ white-space: pre-wrap; \}/);
});

// P1807: one stylesheet for the home and the tool screens. Its named values head the file; one set of rules styles links, fields, ring, main action, refusal.
test("P1807: the journey's named values head the file and hold the five names", () => {
  const blocks = css.match(/^#journey \{ --[^}]*\}/gm) ?? [];
  expect(blocks.length).toBe(1);
  for (const name of ["--ink", "--muted", "--edge", "--focus", "--red-ink", "--radius-button", "--bg"]) expect(blocks[0]).toContain(name + ":");
  expect(css.indexOf(blocks[0])).toBeLessThan(css.indexOf("#journey .drawer-find input"));
});
test("P1807: the For developers link is the quiet ink link with a gap, never the browser's blue", () => {
  expect(css).toMatch(/#journey a \{ color: var\(--ink\);/);
  expect(css).not.toMatch(/#0000EE|\bblue\b/i);
  expect(css).toMatch(/#journey \.home-dev \{ margin-left: var\(--space-l\); \}/);
});
test("P1807: a field is bordered, rounded and 14 px system font", () => {
  const rule = css.match(/#journey input\[type="search"\], #journey select, #journey textarea \{([^}]*)\}/)?.[1] ?? "";
  expect(rule).toContain("border: 1px solid var(--edge);");
  expect(rule).toContain("border-radius: var(--radius-button);");
  expect(rule).toContain("font: 14px system-ui");
  expect(css).not.toMatch(/#journey textarea \{ font: 13px ui-monospace/);
});
test("P1807: the focus ring is teal on links, fields and buttons", () => {
  const list = css.match(/#journey :is\(([^)]*)\):focus-visible \{([^}]*)\}/);
  expect(list?.[1]).toMatch(/input, select, textarea/);
  expect(list?.[1]).toMatch(/\ba\b/);
  expect(list?.[2]).toContain("var(--focus)");
});
test("P1807: the main action is filled dark: a submit, a Keep, a yes card's first of two, the removal's Remove", () => {
  const rule = css.match(/(#journey form > button\[type="submit"\][^{]*)\{([^}]*)\}/);
  expect(rule?.[1]).toContain("#journey .keep");
  expect(rule?.[1]).toContain("#journey .yes-card button:first-of-type:not(:last-of-type)");
  expect(rule?.[1]).toContain("#journey .removal button:first-of-type");
  expect(rule?.[2]).toContain("background: var(--ink);");
});
test("P1807: a refusal is P1809's red strip, the design verdict is a dark box and the removal question has a box", () => {
  expect(css).toMatch(/#journey \.outcome, #journey \.refusal \{[^}]*border: 1px solid/);
  expect(css).toMatch(/#journey \.outcome\.problems, #journey \.outcome\.could-not-run, #journey \.refusal \{[^}]*var\(--red-ink\)/);
  expect(css).toMatch(/#journey \.verdict-box \{[^}]*background: var\(--ink\)/);
  expect(css).toMatch(/#journey \.removal \{[^}]*border: 1px solid/);
});

// P1807 review: exact values, the shared names and the fixes the look found.
test("P1807: the named values are exact", () => {
  const block = css.match(/^#journey \{ --[^}]*\}/m)?.[0] ?? "";
  for (const pair of ["--ink: #15181D;", "--edge: #8A8F99;", "--focus: #0F766E;", "--red-ink: #B00020;", "--radius-button: 8px;", "--border-button: #C9C3B6;"]) expect(block).toContain(pair);
});
test("P1807: the dark button has white text and the hover #2B3038", () => {
  expect(css).toMatch(/#journey \.removal button:first-of-type \{ background: var\(--ink\); border-color: var\(--ink\); color: #FFFFFF; \}/);
  expect(css).toMatch(/#journey \.removal button:first-of-type:hover \{ background: #2B3038; \}/);
});
test("P1807: no teal Keep comes back, and the dark rule is the one that styles it", () => {
  for (const rule of css.matchAll(/#journey \.keep[^{]*\{([^}]*)\}/g)) expect(rule[1]).not.toMatch(/0F766E|var\(--focus\)/i);
});
test("P1807: the refusal and the buttons use the named values", () => {
  expect(css).toMatch(/#journey \.outcome, #journey \.refusal \{[^}]*border: 1px solid var\(--focus\); border-radius: var\(--radius-button\);/);
  expect(css).toMatch(/#journey button:where\(:not\(\.station-step\)\) \{[^}]*border: 1px solid var\(--border-button\); border-radius: var\(--radius-button\);/);
});
test("P1807: the removal box shares the yes card's rule, and its two buttons do not touch", () => {
  expect(css).toMatch(/#journey \.yes-card, #journey \.removal \{ padding: 10px 12px;/);
  expect(css).not.toMatch(/^#journey \.removal \{/m);
  expect(css).toMatch(/#journey \.removal button \+ button \{ margin-left: 8px; \}/);
});
test("P1807: a field is named by its types, not by what it is not", () => {
  expect(css).toContain('#journey input[type="text"], #journey input[type="number"], #journey input[type="search"], #journey select, #journey textarea {');
  expect(css).not.toMatch(/:not\(\[type="checkbox"\]\)/);
});
test("P1807: the drawer's count field keeps room for three digits", () => {
  expect(css).toMatch(/#journey \.drawer-step input \{ width: 4em; padding: 6px 4px; \}/);
});
test("P1807: the verdict box holds both lines, the counts in light grey; a field's help is muted 13 px", () => {
  expect(css).toMatch(/#journey \.verdict-box \{ margin: 0 0 8px; padding: 8px 12px; border-radius: var\(--radius-button\); background: var\(--ink\); color: #FFFFFF; \}/);
  expect(css).toMatch(/#journey \.verdict-box \.counts-line \{[^}]*color: #C9CDD3;/);
  expect(css).toMatch(/#journey \.field \.hint \{ color: var\(--muted\); font-size: 13px; font-weight: 400; \}/);
});
test("P1807 re-look: the tool's description is muted 13 px and a field's label is ink 14 px, as on the board", () => {
  expect(css).toMatch(/#journey \.description, #journey \.refusal-fix \{ color: #5B6270; margin: 0 0 10px; font-size: 13px; \}/);
  expect(css).toMatch(/#journey \.field label \{ color: var\(--ink\); font-size: 14px; \}/);
});
test("P1844: the home's general button box skips a station's button, so no box covers the line", () => {
  expect(css).toContain("#journey button:where(:not(.station-step)) {");
  expect(css).not.toMatch(/#journey button \{/);
  // P1808: a station's button must fit its cell: `all:unset` leaves it no padding or border, and no viewer rule adds one
  expect(css).not.toMatch(/\.station-step \{[^}]*(padding|border)/);
});
test("P1844: the home's line takes one row on a wide screen and shows the names on a phone", () => {
  expect(css).toMatch(/@media \(width > 1100px\) \{\s*#journey \.stations \{ display: flex; \}/);
  expect(css).toMatch(/#journey \.stations \{ display: grid; grid-template-columns: repeat\(4,minmax\(0,1fr\)\);/);
  expect(css).toMatch(/#journey \.stations \.name, #journey \.stations \.note, #journey \.stations \.station-go \{ position: static;/);
  // the segments: back before station 7 on one row, none at the start of a phone row, level with the 28 px marks
  expect(css).toMatch(/#journey \.stations>li:nth-child\(6n\+1\):not\(:first-child\)::before \{ content: ""; \}/);
  expect(css).toMatch(/#journey \.stations>li:nth-child\(4n\+1\)::before \{ content: none; \}/);
  expect(css).toMatch(/#journey \.stations>li::before \{ content: ""; top: 13px; \}/);
});
test("P1831: the label line of a pressable station is a block, 13 px and underlined, thicker on hover", () => {
  expect(css).toMatch(/#journey \.stations \.station-go \{ display: block; font-size: 13px; line-height: 1\.3; text-decoration: underline; \}/);
  expect(css).toMatch(/#journey \.stations \.station-step:hover \.station-go \{ text-decoration-thickness: 2px; \}/);
});

// P1889: the 2D / 3D switch in the top row, the 3D stage under the board, and the rule that hides the 2D parts while 3D is on.
for (const name of ["app.html", "page.html"]) {
  const html = readFileSync(join(import.meta.dir, "..", "shells", name), "utf8");
  test(`${name}: P1949 the step view group stands after the switch and before its reason, with two buttons and a reason line`, () => {
    const row = html.match(/<header id="top">([\s\S]*?)<\/header>/)![1];
    expect(row).toMatch(/<div id="focus" role="group" aria-label="Step view" data-no-veil="[^"]+" hidden>/);
    expect(row).toMatch(/data-focus="step" aria-pressed="true"[^>]*>This step</);
    expect(row).toMatch(/data-focus="whole" aria-pressed="false"[^>]*>Whole board</);
    expect(row.indexOf('id="switch3d"')).toBeLessThan(row.indexOf('id="focus"'));
    expect(row).toContain('<button type="button" id="names" aria-pressed="false" hidden>Part names</button>');
    expect(row.indexOf('id="reasonFocus"')).toBeLessThan(row.indexOf('id="reason3d"'));
    expect(css).toContain('#focus button[aria-disabled="true"], #focus button[aria-disabled="true"]:hover { background: #F6F5F1; color: #9AA0A8; cursor: default; }');
  });
  test(`${name}: P1889 the top row holds the View switch after the faces, and the stage its tools, caption and no-3D state`, () => {
    const row = html.match(/<header id="top">([\s\S]*?)<\/header>/)![1];
    expect(row.indexOf('id="faces"')).toBeLessThan(row.indexOf('id="switch3d"'));
    expect(row).toMatch(/<div id="switch3d" role="group" aria-label="View" data-breadboard-only="[^"]+" data-preview="[^"]+" hidden>/);
    expect(row).toMatch(/data-view3d="off" aria-pressed="true">2D</);
    expect(row).toMatch(/data-view3d="on" aria-pressed="false"[^>]*>3D</);
    expect(html.indexOf('id="sheet"')).toBeLessThan(html.indexOf('id="stage3d"'));
    for (const [id, words] of [["left3d", "Turn left"], ["right3d", "Turn right"], ["above3d", "From above"], ["reset3d", "Reset view"], ["nearer3d", "Zoom in"], ["farther3d", "Zoom out"], ["back3d", "Show 2D"]]) {
      expect(html).toContain(`id="${id}">${words}</button>`);
    }
    expect(html).toContain('<p id="caption3d" data-turn="Drag to turn it. To zoom, pinch, hold Ctrl and scroll, or use Zoom in and Zoom out." data-assumed="Assumed, as the 2D sheet says: the family of {parts}." data-flat-board="The board lies flat: its size is not known." data-flat-wires="The wires lie flat, as on the 2D sheet: their thickness is not known."></p>');
    expect(html).not.toContain("data-unknown"); // P2037: the flat parts' words are the core's, in the scene's body_notes
    expect(html).toContain("3D is not available here. This window cannot draw it. The 2D view shows the same layout.");
    expect(html).toMatch(/<div id="stage3d" hidden>/);
    expect(html).toMatch(/<div id="no3d" role="status" hidden>/);
  });
}
test("P1889: with 3D on, the board's 2D parts hide, and the switch shares the faces control's look", () => {
  expect(css).toContain('body[data-view3d="on"] :is(#sheet, #strip, #changes, #moves, #faces) { display: none; }'); // P1953: the readout and the pick bar stay in 3D
  expect(css).not.toMatch(/body\[data-view3d="on"\] :is\([^)]*(#words|#step|nav|#history)/); // P1948: the walk stays in 3D
  expect(css).toContain('body[data-view3d="on"] :is(#stage3d, #view3d):not([hidden]) { display: contents; }'); // a hidden view stays hidden in the no-3D state
  expect(css).toContain('body[data-view3d="on"] nav { order: 2; }'); // under the canvas, above the 3D tools
  expect(css).toContain('body[data-view3d="on"] :is(#readout, #pickbar) { order: 2; }'); // P1953: the same order as nav, so the page's own order holds: the readout, the pick bar, then the nav, as in 2D
  expect(css).not.toMatch(/body\[data-view3d="on"\] :is\([^)]*#(readout|pickbar)[^)]*\) \{ display: none/);
  expect(css).toMatch(/#switch3d \{ display: inline-flex; border: 1px solid #C9C3B6; border-radius: 8px; background: #FFFFFF; \}/);
  expect(css).toMatch(/#stage3d button \{ min-height: 44px; min-width: 44px;/);
  // aria-disabled, never disabled: a greyed 3D stays in the tab order, so a keyboard reaches it and its reason
  expect(css).toContain('#switch3d button[aria-disabled="true"], #switch3d button[aria-disabled="true"]:hover { background: #F6F5F1; color: #9AA0A8; cursor: default; }');
  expect(css).not.toContain("#switch3d button:disabled");
});

// P1717: the line under the picture for the jumpers not drawn, right under the sheet, hidden until a scene gives its sentence; in 3D it stays, under the canvas.
for (const name of ["app.html", "page.html"]) {
  test(`${name}: P1717 the undrawn line is hidden, empty and right under the sheet`, () => {
    const html = readFileSync(join(import.meta.dir, "..", "shells", name), "utf8");
    expect(html).toMatch(/<div id="sheet"[^>]*><\/div>\n<p id="undrawn" hidden><\/p>\n/);
  });
}
test("P1717: the undrawn line stays in 3D, after the canvas", () => {
  expect(css).toContain('body[data-view3d="on"] #undrawn { order: 2; }');
  expect(css).not.toMatch(/body\[data-view3d="on"\] :is\([^)]*#undrawn/);
});
