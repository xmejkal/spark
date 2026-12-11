// P1839: walk the free path of spark's --web page with Bun.WebView (built into bun, no install). tools/browser_walk.py runs it.
// Usage: bun browser_walk.ts URL_FILE   (the file that `--web --url-file` writes; the token is never printed)
// Prints one line per step, "ok   1.2 s  <phase> | <step>", and exits 1 at the first step that does not show what it expects.
// The phase is a flow phase the walk records, or "-" for a step that is not recorded. Exit 2: could-not-run.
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
});
await step("build", "home shows the board files done", async () => {
  await home();
  await expect(/Board files : done, ok/);
});
// P1827: the project was set up before its build, so its rails are empty and the physics check could not look. The --web home has no button for init-project yet
// (flow_view.ts draws a step with no view of its own as a line card), so the walk runs the line project_setup.py gives, "build, then re-run init with --force".
await step("-", "init again after the build, for the rails", async () => {
  const again = Bun.spawn(JSON.parse(process.env.INIT_AGAIN ?? "[]"), { stdout: "pipe", stderr: "pipe" });
  if ((await again.exited) !== 0) throw new Error("init_project --force said: " + (await new Response(again.stderr).text()).slice(-200));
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
await free("firmware", "check the firmware", /^Check the firmware$/, /spark answers: ok[\s\S]*2 of 2 imported[\s\S]*Firmware uses 2 pin names/, /Make the image/);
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
await step("-", "your drawer opens", async () => {
  await press(/^Your drawer$/);
  await until("the drawer's rows, or its empty words", () => js(`${BUTTONS}.some(b => b.textContent.trim() === "Change") || /Your drawer is empty/.test(document.body.innerText)`));
  await home();
});
console.log(`all steps: ${((performance.now() - t0) / 1000).toFixed(1)} s`);
