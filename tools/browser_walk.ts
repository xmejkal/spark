// P1839: walk the free path of spark's --web page with Bun.WebView (built into bun, no install). tools/browser_walk.py runs it.
// Usage: bun browser_walk.ts URL_FILE   (the file that `--web --url-file` writes; the token is never printed)
// Prints one line per step, "ok   1.2 s  <phase> | <step>", and exits 1 at the first step that does not show what it expects.
// The phase is a flow phase the walk records, or "-" for a step that is not recorded. Exit 2: could-not-run, also for a browser with no WebGL2
// (BACKEND=chrome, headless, has none), because the breadboard step presses 3D.
const url = (await Bun.file(process.argv[2]).text()).trim();
// BACKEND=chrome uses the installed Chrome, headless and apart from the person's own; the default on macOS is the system WebKit.
const backend = process.env.BACKEND === "chrome" ? ({ backend: { type: "chrome", url: false } } as any) : {};
const errors: string[] = []; // the page's own console errors fail the step that made them
const console_ = (type: string, ...args: unknown[]) => { if (type === "error") errors.push(args.map(String).join(" ")); };
if (typeof (Bun as any).WebView !== "function") { console.log("could-not-run: this bun has no Bun.WebView"); process.exit(2); }
let made: any;
try { made = new (Bun as any).WebView({ width: 900, height: 1000, console: console_, ...backend }); }
catch (e) { console.log(`could-not-run: Bun.WebView did not start: ${(e as Error).message}`); process.exit(2); }
await using view = made;

const js = (code: string) => view.evaluate(code) as Promise<any>;
const text = () => js(`document.body.innerText.replace(/\\n+/g, " ")`) as Promise<string>;
const BUTTONS = `[...document.querySelectorAll("button")].filter(b => b.offsetParent && !b.disabled)`;

async function until(what: string, test: () => Promise<boolean>, ms = Number(process.env.STEP_MS || 30_000)) {
  const end = Date.now() + ms;
  while (Date.now() < end) {
    if (await test()) return;
    await Bun.sleep(100);
  }
  throw new Error(`timed out waiting for ${what}; the page ends: …${(await text()).slice(-300)}`);
}

/** Press the first visible button whose text matches. */
async function press(re: RegExp) {
  const find = `${BUTTONS}.find(b => new RegExp(${JSON.stringify(re.source)}).test(b.textContent.trim()))`;
  await until(`button ${re}`, () => js(`!!${find}`), 15_000);
  await js(`${find}.click()`);
}

/** The yes card's confirm button is the one before Cancel. */
async function yes() {
  await until("the yes card", () => js(`${BUTTONS}.some(b => b.textContent.trim() === "Cancel")`), 15_000);
  // A card about a board on USB is never answered yes: the look restarts the board that is plugged in.
  if (/on USB/.test(await text())) throw new Error("the walk never presses yes on a card about a board on USB");
  await js(`(() => { const all = ${BUTTONS}; all[all.findIndex(b => b.textContent.trim() === "Cancel") - 1].click(); })()`);
}

async function expect(re: RegExp) {
  await until(`text ${re}`, async () => re.test(await text()));
}

async function home() {
  await press(/^Home$/);
  await until("the home", () => js(`document.querySelectorAll(".stations > li").length === 12`), 30_000);
}

const t0 = performance.now();
async function step(phase: string, name: string, run: () => Promise<void>) {
  const t = performance.now();
  try {
    await run();
    if (errors.length) throw new Error(`console errors: ${errors.join(" / ").slice(0, 300)}`);
    console.log(`ok   ${((performance.now() - t) / 1000).toFixed(1).padStart(5)} s  ${phase} | ${name}`);
  } catch (e) {
    console.log(`FAIL ${((performance.now() - t) / 1000).toFixed(1).padStart(5)} s  ${phase} | ${name}: ${(e as Error).message}`);
    if (process.env.SHOTS) await Bun.write(`${process.env.SHOTS}/walk-fail.png`, await view.screenshot());
    process.exit(1);
  }
}

await step("build", "home opens, build is the next step", async () => {
  await view.navigate(url);
  // The console hook misses uncaught errors, so the page reports them itself (those during the load show as a missing home).
  await js(`["error", "unhandledrejection"].forEach(k => addEventListener(k, e => console.error(k + ": " + (e.message || e.reason))))`);
  await until("12 stations", () => js(`document.querySelectorAll(".stations > li").length === 12`), 30_000);
  await expect(/NOW \(build\)/);
});
await step("build", "build the board", async () => {
  await press(/^Build the board$/);
  await yes();
  await until("the build to finish", async () => !/Building…/.test(await text()) && (await js(`${BUTTONS}.length > 1`)));
  await expect(/Done|built|spark answers: ok/i);
  // P1872: the project was set up before its build, so its rails were empty. The build names them, so no init runs again
  await expect(/merged\s+rules\.json/);
});
await step("build", "home shows the board files done", async () => {
  await home();
  await expect(/Board files : done, ok/);
});
/** One free step of the home: its button, the yes card, the answer on its screen, then the home again. */
async function free(phase: string, name: string, button: RegExp, shows: RegExp, then: RegExp) {
  await step(phase, name, async () => {
    await press(button);
    await yes();
    await expect(shows);
    if (process.env.VERBOSE) console.log("     page:", (await text()).slice(0, 330));
    await home();
    await expect(then);
  });
}
await free("build", "check the design", /^Check the design$/, /\b[3-9]( checks that ran)? found no problem/, /Check the firmware/);
await free("firmware", "check the firmware", /^Check the firmware$/, /spark answers: ok[\s\S]*2 of 2 imported[\s\S]*Firmware uses 2 pin names[\s\S]*Make the image/, /Make the image/);
await free("firmware", "make the flash image", /^Make the image$/, /flash-with-firmware\.bin/, /Look at the board/);
// The look reads a board on USB and restarts it. The walk stops at its yes card and never presses yes.
await step("-", "the look asks first (not run)", async () => {
  await press(/^Look at the board$/);
  await expect(/talks to the board on USB/);
  await press(/^Cancel$/);
  const back = await js(`${BUTTONS}.some(b => b.textContent.trim() === "Home")`);
  if (back) await home();
  await until("the home", () => js(`document.querySelectorAll(".stations > li").length === 12`), 30_000);
});
await step("breadboard", "the wiring view draws the parts", async () => {
  await press(/Wiring:/);
  await until("a drawing with parts", () => js(`document.querySelectorAll("svg [data-part], svg g.part").length >= 3`), 30_000);
  await expect(/Step \d+ of \d+/);
  await home();
});
// P2017: the 3D view on the breadboard step. It reads only what the page shows: the canvas, the step line, the readout and the switch.
const steppedTo = (before: string) => js(`document.getElementById("step").textContent !== ${JSON.stringify(before)}`);
const labelEnds = (line: string) => js(`document.querySelector("#canvas3d canvas")?.getAttribute("aria-label")?.endsWith(" " + ${JSON.stringify(line)} + ".") ?? false`);
const readout = () => js(`document.getElementById("readout").textContent`) as Promise<string>;
const PAGE_WORDS = `(() => { const d = document.getElementById("sheet").dataset, r = document.getElementById("readout").dataset; return { grab: d.holeGrabLabel, enter: d.holeEnterLabel, hover: r.hoverLabel, picked: r.label }; })()`;
// Move over the canvas on a grid until the page names a part under the pointer (its readout says so); null when no point does. The place is the page's own answer, never a pixel.
// The hover writes the readout in the same task as the event, so each point is read at once.
const FIND_PART = `(() => {
  const host = document.getElementById("canvas3d"), canvas = host.querySelector("canvas"), box = canvas.getBoundingClientRect(), says = document.getElementById("readout");
  const fire = (type, x, y, buttons) => host.dispatchEvent(new PointerEvent(type, { pointerId: 1, pointerType: "mouse", isPrimary: true, buttons, clientX: x, clientY: y, bubbles: true }));
  for (let j = 1; j < 40; j++) for (let i = 1; i < 60; i++) {
    const x = box.left + (box.width * i) / 60, y = box.top + (box.height * j) / 40;
    fire("pointermove", x, y, 0);
    if (says.textContent.startsWith(says.dataset.hoverLabel)) return [x, y];
  }
  return null;
})()`;
const CLICK_AT = ([x, y]: number[]) => `(() => {
  const host = document.getElementById("canvas3d");
  const fire = (type, buttons, make) => host.dispatchEvent(new make(type, { pointerId: 1, pointerType: "mouse", isPrimary: true, buttons, clientX: ${x}, clientY: ${y}, bubbles: true }));
  fire("pointerdown", 1, PointerEvent); fire("pointerup", 0, PointerEvent); fire("click", 0, MouseEvent);
})()`;
// The number of colours the canvas shows now. The drawing buffer is not kept (no preserveDrawingBuffer), so this reads in the task of a draw.
const COLOURS = `(() => {
  const small = document.createElement("canvas"); small.width = small.height = 16;
  const at = small.getContext("2d"); at.drawImage(document.querySelector("#canvas3d canvas"), 0, 0, 16, 16);
  const px = at.getImageData(0, 0, 16, 16).data, seen = new Set();
  for (let i = 0; i < px.length; i += 4) seen.add(px[i] + "," + px[i + 1] + "," + px[i + 2] + "," + px[i + 3]);
  return seen.size;
})()`;
await step("breadboard", "the 3D view draws, picks a part, follows the step line and gives 2D back", async () => {
  await press(/Wiring:/);
  await until("a drawing with parts", () => js(`document.querySelectorAll("svg [data-part], svg g.part").length >= 3`), 30_000);
  await expect(/Step \d+ of \d+/);
  if (!(await js(`!!document.createElement("canvas").getContext("webgl2")`))) {
    console.log("could-not-run: this browser has no WebGL2, so the walk cannot draw the 3D view");
    process.exit(2);
  }
  const words = await js(PAGE_WORDS);
  if (!words.hover || !words.picked || !words.grab || !words.enter) throw new Error(`the page has no readout words to read: ${JSON.stringify(words)}`);
  const why = await js(`document.getElementById("reason3d").textContent`);
  if (await js(`document.querySelector('#switch3d button[data-view3d="on"]').getAttribute("aria-disabled") === "true"`)) throw new Error(`the 3D button is greyed out: ${why}`);
  await press(/^3D$/);
  await until("the 3D view or its no-3D state", () => js(`!document.getElementById("no3d").hidden || !!document.querySelector("#canvas3d canvas")?.getAttribute("aria-label")?.endsWith(".")`));
  if (await js(`!document.getElementById("no3d").hidden`)) throw new Error(`the page shows its no-3D state in a browser that has WebGL2: ${await js(`document.getElementById("no3d").textContent.trim().replace(/\\s+/g, " ")`)}`);
  if (!(await js(`document.body.dataset.view3d === "on" && document.getElementById("sheet").offsetParent === null`))) throw new Error("the 3D view did not replace the 2D sheet");
  const colours = await js(`(() => { document.getElementById("left3d").click(); return ${COLOURS}; })()`);
  if (colours < 2) throw new Error(`the 3D canvas did not draw: ${colours} colour on the canvas`);
  const place = await js(FIND_PART);
  if (place === null) throw new Error("the 3D view names no part under the pointer anywhere on the canvas");
  await js(CLICK_AT(place));
  await until("the pick's line in the readout", async () => (await readout()).startsWith(words.picked));
  const picked3d = await readout();
  if (picked3d.includes(words.grab) || picked3d.includes(words.enter)) throw new Error(`the readout holds the 2D drag hint in 3D: "${picked3d}"`);
  // Back or Next, whichever is enabled, then the other: each time the step line changes and the canvas's label follows it.
  const stepTo = async (id: string) => {
    const before = (await js(`document.getElementById("step").textContent`)) as string;
    await js(`document.getElementById(${JSON.stringify(id)}).click()`);
    await until(`the step line to change from "${before}"`, () => steppedTo(before));
    const line = (await js(`document.getElementById("step").textContent`)) as string;
    await until("the 3D view to follow the step line", () => labelEnds(line)).catch(() => { throw new Error(`the 3D view did not follow the step line "${line}"`); });
  };
  const first = (await js(`!document.getElementById("back").disabled`)) ? "back" : "next";
  await stepTo(first);
  await stepTo(first === "back" ? "next" : "back");
  // The 3D view stays on when the board is drawn again (home and back to the wiring): the screen's wiring reads the switch as it is.
  await home();
  await press(/Wiring:/);
  const again = (await js(`document.getElementById("step").textContent`)) as string;
  await until("the 3D view to stay on", async () => (await js(`document.body.dataset.view3d === "on" && document.getElementById("no3d").hidden`)) && (await labelEnds(again))).catch(() => { throw new Error(`the 3D view did not stay on when the board was drawn again at "${again}"`); });
  // The new drawing's own follow must work, not the old label or the draw still pending: the first step may be drawn by that draw, the second only by follow.
  await stepTo(first);
  await stepTo(first === "back" ? "next" : "back");
  await press(/^2D$/);
  await until("2D back", () => js(`document.querySelector('#switch3d button[data-view3d="off"]').getAttribute("aria-pressed") === "true" && document.querySelector('#switch3d button[data-view3d="on"]').getAttribute("aria-pressed") === "false" && !document.body.hasAttribute("data-view3d") && document.getElementById("stage3d").hidden && !!document.getElementById("sheet").offsetParent && document.querySelectorAll("svg [data-part], svg g.part").length >= 3`)).catch(() => { throw new Error("the 2D / 3D switch did not give 2D back"); });
  // The readout is the 2D view's again: the drag's hint (the redraw cleared the pick), none of 3D's.
  await until("the 2D readout", async () => (await readout()).includes(words.enter)).catch(async () => { throw new Error(`the readout did not give the 2D drag hint back: "${await readout()}"`); });
  await home();
});
// P2135: the note's picture. Only a real browser draws it; the unit tests hold the arithmetic. It is read from what the page sends, as a note is private to the store.
await step("-", "a note keeps a picture of the 3D view", async () => {
  await press(/Wiring:/);
  await until("a drawing with parts", () => js(`document.querySelectorAll("svg [data-part], svg g.part").length >= 3`), 30_000);
  await press(/^3D$/);
  const line = (await js(`document.getElementById("step").textContent`)) as string;
  await until("the 3D view", () => labelEnds(line));
  await press(/^Note$/);
  await js(`(() => { const real = window.fetch; window.fetch = (to, made) => { if (String(made?.body).includes("picture_png_base64")) window.sentNote = made.body; return real(to, made); };
    const field = document.createElement("textarea"); field.id = "walk-field"; field.value = "\u2588".repeat(200); field.style = "display: block; width: 200px; height: 60px; color: black";
    document.getElementById("stage3d").after(field);
    const layer = document.getElementById("note-layer").getBoundingClientRect(), canvas = document.querySelector("#canvas3d canvas").getBoundingClientRect();
    window.noteBox = { tall: layer.height / layer.width, x: (canvas.left - layer.left) / layer.width, y: (canvas.top - layer.top) / layer.height, w: canvas.width / layer.width, h: canvas.height / layer.height };
    const words = document.getElementById("note-words"); words.value = "the walk's note"; })()`);
  // One line across the 3D view, and where the picture must stay blank: the note's own row and the inside of the filled field.
  await js(`(() => { const layer = document.getElementById("note-layer"), canvas = document.querySelector("#canvas3d canvas").getBoundingClientRect(), y = canvas.top + canvas.height / 2;
    layer.setPointerCapture = () => {}; // a made-up pointer cannot be captured
    const fire = (type, x) => layer.dispatchEvent(new PointerEvent(type, { pointerId: 1, isPrimary: true, button: 0, clientX: x, clientY: y, bubbles: true }));
    fire("pointerdown", canvas.left + 100); fire("pointermove", canvas.left + 300); fire("pointerup", canvas.left + 300);
    const all = layer.getBoundingClientRect(), inside = (id) => { const r = document.getElementById(id).getBoundingClientRect(); return [(r.left + 6 - all.left) / all.width, (r.top + 6 - all.top) / all.height, (r.width - 26) / all.width, (r.height - 12) / all.height]; };
    window.noteBlank = { row: inside("note-panel"), field: inside("walk-field") };
    window.noteLine = [(canvas.left + 200 - all.left) / all.width, (y - all.top) / all.height]; })()`);
  await press(/^Save note$/);
  await until("the note to be kept", () => js(`/^Kept as note/.test(document.getElementById("note-said").textContent)`));
  const said = (await js(`document.getElementById("note-said").textContent`)) as string;
  if (!/with a picture/.test(said)) throw new Error(`this browser gave no picture: "${said}"`);
  await js(`(() => { const image = new Image(); image.onload = () => { const box = window.noteBox, small = document.createElement("canvas"); small.width = small.height = 32;
      const at = small.getContext("2d"); at.drawImage(image, box.x * image.width, box.y * image.height, box.w * image.width, box.h * image.height, 0, 0, 32, 32);
      const px = at.getImageData(0, 0, 32, 32).data, seen = new Set(); for (let i = 0; i < px.length; i += 4) seen.add(px[i] + "," + px[i + 1] + "," + px[i + 2]);
      const whole = document.createElement("canvas"); whole.width = image.width; whole.height = image.height; const pen = whole.getContext("2d"); pen.drawImage(image, 0, 0);
      const marked = ([x, y, w, h]) => { const all = pen.getImageData(x * image.width, y * image.height, w * image.width, h * image.height).data; let dark = 0; for (let i = 0; i < all.length; i += 4) if (all[i] < 128) dark++; return dark; };
      const [red, green, blue] = pen.getImageData(window.noteLine[0] * image.width, window.noteLine[1] * image.height, 1, 1).data;
      window.notePicture = { colours: seen.size, tall: image.height / image.width - box.tall, line: red > 120 && green < 80 && blue < 80, row: marked(window.noteBlank.row), field: marked(window.noteBlank.field) };
      document.getElementById("walk-field").remove(); };
    image.src = "data:image/png;base64," + JSON.parse(window.sentNote).params.arguments.capture.picture_png_base64; })()`);
  await until("the picture to be read", () => js(`!!window.notePicture`));
  const { colours, tall, line: drawn, row, field } = await js(`window.notePicture`);
  if (colours < 20) throw new Error(`the 3D board is not in the note's picture: ${colours} colours where it stands`);
  if (!drawn) throw new Error("the line that was drawn is not in the note's picture, or not where it was drawn");
  if (row > 0) throw new Error("the note's own row is in the picture");
  if (field > 0) throw new Error("what a field holds is in the note's picture");
  if (Math.abs(tall) > 0.01) throw new Error(`the note's picture is not the box of its marks: its height is off by ${tall.toFixed(3)} of its width`);
  await press(/^2D$/);
  await home();
});
await step("-", "your drawer opens", async () => {
  await press(/^Your drawer$/);
  await until("the drawer's rows, or its empty words", () => js(`${BUTTONS}.some(b => b.textContent.trim() === "Change") || /Your drawer is empty/.test(document.body.innerText)`));
  await home();
});
console.log(`all steps: ${((performance.now() - t0) / 1000).toFixed(1)} s`);
