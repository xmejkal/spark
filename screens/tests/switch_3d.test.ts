// story: story-turn-the-board-in-3d
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { Preview } from "../src/move_envelope";
import { type Scene, sceneOf } from "../src/scene";
import { cannot3d, type Switch3d, wireSwitch3d } from "../src/switch_3d";
import { board3dOf, step3dAt } from "../src/board_3d";
import type { Renderer3d, View3d } from "../src/viewer_3d";

const fixture = (name: string): Scene =>
  sceneOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", name + ".scene.json"), "utf8")));
const breadboard = fixture("button-light-xiao");
// The half board as it was before P1892: no record, so no thickness and no outline, and the caption says "Board flat."
const flatBoard: Scene = { ...breadboard, surface: { ...breadboard.surface, thickness_mm: null, outline: null } };
const perfboard = fixture("button-light.perfboard");
// P2037: the words here are not the core's FLAT_WORDS ("Flat, as its shape or size is not known: {parts}."): the test only needs a sentence with `{parts}`.
// The core's answer that `ids` lie flat: each gets a body no maker gave, and the scene's note names them, in the core's words.
const flatAs = (scene: Scene, ids: string[]): Scene => ({
  ...scene,
  parts: scene.parts!.map((part) => (ids.includes(part.id) ? { ...part, body: { made_by: null, declines: [{ maker: "family", reason: "x", missing: [] }] } } : part)),
  body_notes: [{ words: "Flat: {parts}.", parts: ids }],
});
const preview: Preview = { words: "Moved.", written: false, parts: [], joins: [] };

type Button = { attributes: Record<string, string>; focused: boolean; onclick: (() => unknown) | null; focus(): void; setAttribute(n: string, v: string): void; getAttribute(n: string): string | null };
const button = (pressed?: boolean): Button => {
  const attributes: Record<string, string> = pressed === undefined ? {} : { "aria-pressed": String(pressed) };
  const made: Button = { attributes, focused: false, onclick: null, focus: () => void (made.focused = true), setAttribute: (n, v) => void (attributes[n] = v), getAttribute: (n) => attributes[n] ?? null };
  return made;
};
const greyed = (b: Button) => b.attributes["aria-disabled"] === "true";
const box = () => ({ hidden: true as boolean | string, textContent: "" as string | null });
const shell = () => {
  const body: Record<string, string> = {};
  return {
    body: { attributes: body, setAttribute: (n: string, v: string) => void (body[n] = v), removeAttribute: (n: string) => void delete body[n] },
    control: { hidden: true as boolean | string, dataset: { breadboardOnly: "A breadboard only.", preview: "Keep the move first." } },
    off: button(true),
    on: button(false),
    reason: box(),
    stage: box(),
    view: box(),
    caption: { ...box(), dataset: { turn: "Turn.", assumed: "Assumed: {parts}.", flatBoard: "Board flat.", flatWires: "Wires flat." } },
    none: box(),
    back: button(),
    left: button(),
    right: button(),
    above: button(),
    reset: button(),
    nearer: button(),
    farther: button(),
  };
};
const fake = (fails = false, gate?: Promise<void>) => {
  const calls: string[] = [];
  const views: View3d[] = [];
  const renderer: Renderer3d = {
    show: async () => {
      calls.push("show");
      if (gate) await gate;
      if (fails) throw new Error("tainted");
    },
    step: async (view) => {
      calls.push("step");
      views.push(view);
    },
    turn: (degrees) => void calls.push("turn " + degrees),
    fromAbove: () => void calls.push("fromAbove"),
    reset: () => void calls.push("reset"),
    zoom: (factor) => void calls.push("zoom " + factor),
    clear: () => void calls.push("clear"),
    partAt: () => null,
  };
  return { renderer, calls, views };
};
let at = 3; // the step the walk is at
const view = (): View3d => ({ step: step3dAt(breadboard, at, false, 9), picture: {} as Element, line: `Step ${at} of 9` });
const settle = () => new Promise((done) => setTimeout(done, 0));
const press = async (b: Button) => {
  await b.onclick!();
  await settle();
};
const wire = (parts: ReturnType<typeof shell>, scene: Scene, shown: Preview | null, renderer: Renderer3d, canDraw = true, switched?: () => void) =>
  wireSwitch3d(parts as unknown as Switch3d, scene, shown, renderer, () => canDraw, view, switched);
// the scene's own view of the step, for a scene other than the fixture
const wireOwn = (parts: ReturnType<typeof shell>, scene: Scene) =>
  wireSwitch3d(parts as unknown as Switch3d, scene, null, fake().renderer, () => true, () => ({ step: step3dAt(scene, at, false, 9), picture: {} as Element, line: `Step ${at} of 9` }));

describe("wireSwitch3d", () => {
  test("P1953: a press on 3D and a press on 2D each call switched", async () => {
    const parts = shell();
    const seen: string[] = [];
    wire(parts, breadboard, null, fake().renderer, true, () => void seen.push(parts.body.attributes["data-view3d"] ?? "off"));
    await press(parts.on);
    await press(parts.off);
    expect(seen).toEqual(["on", "off"]);
  });

  test("P1953: wired with 3D on and a scene with no 3D, it calls switched at once and does not throw", () => {
    const parts = shell();
    parts.on.setAttribute("aria-pressed", "true");
    let calls = 0;
    expect(() => wire(parts, perfboard, null, fake().renderer, true, () => void calls++)).not.toThrow();
    expect(calls).toBe(1);
  });

  test("a breadboard with no preview shows the switch, both buttons free", () => {
    const parts = shell();
    wire(parts, breadboard, null, fake().renderer);
    expect([parts.control.hidden, greyed(parts.on), parts.reason.hidden]).toEqual([false, false, true]);
  });

  test("a perfboard and a move preview keep the switch in sight with 3D greyed out and its reason", () => {
    for (const [scene, shown, why] of [[perfboard, null, "A breadboard only."], [breadboard, preview, "Keep the move first."]] as const) {
      const parts = shell();
      wire(parts, scene, shown, fake().renderer);
      expect([parts.control.hidden, greyed(parts.on), parts.reason.hidden, parts.reason.textContent]).toEqual([false, true, false, why]);
    }
  });

  test("a greyed 3D is aria-disabled only, never disabled, so it stays in the tab order; its press does nothing", async () => {
    const parts = shell();
    const { renderer, calls } = fake();
    wire(parts, perfboard, null, renderer);
    expect("disabled" in parts.on).toBe(false);
    await press(parts.on);
    expect([calls, parts.body.attributes["data-view3d"], parts.stage.hidden]).toEqual([[], undefined, true]);
  });

  test("3D in a window with no WebGL shows the no-3D state and draws nothing; Show 2D goes back", async () => {
    const parts = shell();
    const { renderer, calls } = fake();
    wire(parts, breadboard, null, renderer, false);
    await press(parts.on);
    expect([parts.none.hidden, parts.view.hidden, parts.body.attributes["data-view3d"]]).toEqual([false, true, "on"]);
    expect(calls).not.toContain("show");
    await press(parts.back);
    expect([parts.stage.hidden, parts.body.attributes["data-view3d"], parts.off.attributes["aria-pressed"]]).toEqual([true, undefined, "true"]);
    expect(parts.off.focused).toBe(true); // Show 2D hid itself, so the focus is on the 2D button
  });

  test("a context lost while 3D shows puts the no-3D state in place of the view", async () => {
    const parts = shell();
    wire(parts, breadboard, null, fake().renderer);
    await press(parts.on);
    cannot3d(parts as unknown as Switch3d);
    expect([parts.none.hidden, parts.view.hidden]).toEqual([false, true]);
  });

  test("3D with WebGL sets the page's 3D state and draws once; its tools turn the camera", async () => {
    const parts = shell();
    const { renderer, calls } = fake();
    wire(parts, breadboard, null, renderer);
    await press(parts.on);
    expect([parts.body.attributes["data-view3d"], parts.stage.hidden, parts.view.hidden, parts.none.hidden, parts.on.attributes["aria-pressed"]]).toEqual(["on", false, false, true, "true"]);
    for (const tool of [parts.left, parts.right, parts.above, parts.reset, parts.nearer, parts.farther]) await press(tool);
    expect(calls).toEqual(["show", "step", "turn 30", "turn -30", "fromAbove", "reset", "zoom 0.8", "zoom 1.25"]);
  });

  test("a renderer that throws shows the no-3D state", async () => {
    const parts = shell();
    wire(parts, breadboard, null, fake(true).renderer);
    await press(parts.on);
    expect([parts.none.hidden, parts.view.hidden]).toEqual([false, true]);
  });

  test("2D clears the 3D board and gives the page back its 2D", async () => {
    const parts = shell();
    const { renderer, calls } = fake();
    wire(parts, breadboard, null, renderer);
    await press(parts.on);
    await press(parts.off);
    expect(calls).toEqual(["show", "step", "clear"]);
    expect([parts.body.attributes["data-view3d"], parts.stage.hidden]).toEqual([undefined, true]);
  });

  test("a redraw keeps 3D on and draws the new scene; a redraw into a preview goes back to 2D", async () => {
    const parts = shell();
    const { renderer, calls } = fake();
    wire(parts, breadboard, null, renderer);
    await press(parts.on);
    wire(parts, breadboard, null, renderer);
    await settle();
    expect(calls).toEqual(["show", "step", "show", "step"]);
    expect(parts.body.attributes["data-view3d"]).toBe("on");
    wire(parts, breadboard, preview, renderer);
    await settle();
    expect(calls).toEqual(["show", "step", "show", "step", "clear"]);
    expect([parts.body.attributes["data-view3d"], greyed(parts.on)]).toEqual([undefined, true]);
  });

  test("P1889 step 6: the caption names only what is still flat and what spark assumed, by the sheet's names, never the dev board", () => {
    const parts = shell();
    wire(parts, flatBoard, null, fake().renderer); // P1892: on the flat copy; the fixture now has a thickness
    expect(parts.caption.textContent).toBe("Turn. Assumed: R1. Board flat. Wires flat.");
    wire(parts, flatAs(flatBoard, ["TactileButton"]), null, fake().renderer); // P2037: the core says it lies flat
    expect(parts.caption.textContent).toBe("Turn. Flat: 6x6 mm tactile push button. Assumed: R1. Board flat. Wires flat.");
  });
});

describe("a part with a model that this screen does not show lies flat and says so (P2037 PR 2b-1, 2b-2)", () => {
  const whole = fixture("button-light-model");
  const model = { ...whole, surface: { ...whole.surface, relief: null } }; // these tests are of the parts' notes, so the board's own words (its relief's) are left out
  const name = board3dOf(model)!.parts.find((part) => part.id === "board")!.name;
  // a renderer that keeps the `failed` callback that the switch gives its show, as the viewer calls it for a model that did not load
  const failing = () => {
    const { renderer } = fake();
    const heard: { failed: (id: string) => void } = { failed: () => {} };
    return { heard, renderer: { ...renderer, show: async (_scene: Scene, failed?: (id: string) => void) => void (heard.failed = failed ?? heard.failed) } };
  };

  test("a stored body has its look while its model loads: flat_note names nothing, and the core's other notes (not verified, on the face) stay", () => {
    const parts = shell();
    wire(parts, model, null, fake().renderer);
    expect(model.body_notes!.map((note) => note.words).join(" ")).toContain("not verified");
    expect(parts.caption.textContent).not.toContain(model.flat_note!.replace("{parts}", name));
    expect(parts.caption.textContent).toContain("not verified");
  });

  test("a model that failed to load is named in flat_note, and its other notes leave", async () => {
    const parts = shell();
    const { heard, renderer } = failing();
    wire(parts, model, null, renderer);
    await press(parts.on);
    heard.failed("board");
    await settle();
    expect(parts.caption.textContent).toContain(model.flat_note!.replace("{parts}", name));
    expect(parts.caption.textContent).not.toContain("not verified");
    expect(parts.caption.textContent).not.toContain("header height");
  });

  test("a failure of a part that the scene does not hold changes nothing, and the known part is named", async () => {
    const parts = shell();
    const { heard, renderer } = failing();
    wire(parts, model, null, renderer);
    await press(parts.on);
    const before = parts.caption.textContent;
    heard.failed("nothing");
    await settle();
    expect(parts.caption.textContent).toBe(before);
    expect(parts.caption.textContent).not.toContain(model.flat_note!.replace("{parts}", name)); // an id check that clears every look would name the board here
    heard.failed("board"); // the pair: the known part is named
    await settle();
    expect(parts.caption.textContent).toContain(model.flat_note!.replace("{parts}", name));
  });

  test("a failure of one show is not the next show's: fail, back to 2D, 3D again with a good load, and flat_note names nothing", async () => {
    const parts = shell();
    const { renderer } = fake();
    let good = false;
    wire(parts, model, null, { ...renderer, show: async (_scene: Scene, failed?: (id: string) => void) => void (good || failed?.("board")) });
    await press(parts.on);
    expect(parts.caption.textContent).toContain(model.flat_note!.replace("{parts}", name));
    await press(parts.back);
    good = true;
    await press(parts.on);
    expect(parts.caption.textContent).not.toContain(model.flat_note!.replace("{parts}", name));
  });

  test("a renderer that tells failed before its show returns (a host with no runner) still gives the flat_note caption", async () => {
    const parts = shell();
    const { renderer } = fake();
    wire(parts, model, null, { ...renderer, show: async (_scene: Scene, failed?: (id: string) => void) => void failed?.("board") });
    await press(parts.on);
    expect(parts.caption.textContent).toContain(model.flat_note!.replace("{parts}", name));
    expect(parts.caption.textContent).not.toContain("not verified");
  });

  test("a part whose family gave it a look is not named in flat_note", () => {
    const parts = shell();
    wire(parts, breadboard, null, fake().renderer);
    expect(parts.caption.textContent).not.toContain("model is not shown");
  });
});

describe("a part whose size is not known lies flat and says so (P1893)", () => {
  test("the LED that the core laid flat is named in the note's words, by the sheet's name (P2037)", () => {
    const parts = shell();
    wire(parts, flatAs(flatBoard, ["LedRed5mm"]), null, fake().renderer);
    expect(parts.caption.textContent).toContain("Flat: Kingbright L-7113ID 5 mm red LED.");
  });

  test("a flat resistor is named, never drawn wrong, and only from the step that shows it (P2037)", async () => {
    const parts = shell();
    wire(parts, flatAs(flatBoard, ["R1"]), null, fake().renderer);
    expect(parts.caption.textContent).toBe("Turn. Flat: R1. Board flat. Wires flat.");
    at = 3; // R1 goes in at step 4: at step 3 the note names no part, so it is left out
    await press(parts.on);
    expect(parts.caption.textContent).not.toContain("Flat:");
  });
});

describe("the caption says what lies flat (P1891)", () => {
  test("a layout with no jumper has no wire sentence, before a step and at the last", async () => {
    const bare = { ...flatBoard, joins: [] }; // P1892: on the flat copy
    const parts = shell();
    wireOwn(parts, bare);
    expect(parts.caption.textContent).toBe("Turn. Assumed: R1. Board flat.");
    at = 9;
    await press(parts.on);
    expect(parts.caption.textContent).toBe("Turn. Assumed: R1. Board flat.");
    at = 3;
  });

  test("step 1 has the board sentence and no wire sentence; the first jumper's step has both", async () => {
    const parts = shell();
    const follow = wire(parts, flatBoard, null, fake().renderer); // P1892: on the flat copy
    at = 1;
    await press(parts.on);
    expect(parts.caption.textContent).toBe("Turn. Board flat.");
    at = 5;
    follow();
    await settle();
    expect(parts.caption.textContent).toBe("Turn. Assumed: R1. Board flat. Wires flat.");
    at = 3;
  });

  test("a scene that gives the board a thickness has no board sentence", () => {
    const parts = shell();
    const bare = { ...breadboard, surface: { ...breadboard.surface, relief: null } }; // P2037 PR 7a-2: a board with a relief says which of its sizes nobody verified (the next test)
    wire(parts, { ...bare, surface: { ...bare.surface, thickness_mm: 2.5 } }, null, fake().renderer);
    expect(parts.caption.textContent).toBe("Turn. Assumed: R1. Wires flat.");
    wire(parts, bare, null, fake().renderer); // P1892: the fixture itself stands on its record's 8.3 mm
    expect(parts.caption.textContent).toBe("Turn. Assumed: R1. Wires flat.");
  });

  test("a board drawn with its relief says the core's words for the sizes that nobody verified, and a flat one or a verified one does not (P2037 PR 7a-2)", () => {
    const parts = shell();
    const relief = breadboard.surface.relief!;
    expect(relief.words).toBe("Breadboard: channel mouth, hole mouth, hole inside, corners, hole depth and funnel not verified.");
    const said = (surface: Partial<Scene["surface"]>) => {
      wire(parts, { ...breadboard, surface: { ...breadboard.surface, ...surface } }, null, fake().renderer);
      return parts.caption.textContent;
    };
    const note = breadboard.picture_note!; // the table is plain, so the sheet's note is said here
    expect(note).toStartWith("The sheet's note: ");
    expect(said({})).toBe(`Turn. Assumed: R1. ${relief.words} ${note} Wires flat.`);
    expect(said({ relief: { ...relief, words: null } })).toBe(`Turn. Assumed: R1. ${note} Wires flat.`);
    expect(said({ relief: null })).toBe("Turn. Assumed: R1. Wires flat."); // the plain slab lies on the plate, which holds the note
    expect(said({ thickness_mm: null })).toBe("Turn. Assumed: R1. Board flat. Wires flat.");
  });

  test("a thickness with no outline still lies flat, so the board sentence stays (P1892)", () => {
    const parts = shell();
    wire(parts, { ...breadboard, surface: { ...breadboard.surface, thickness_mm: 2.5, outline: null } }, null, fake().renderer);
    expect(parts.caption.textContent).toBe("Turn. Assumed: R1. Board flat. Wires flat.");
  });
});

describe("the 3D view follows the step (P1948)", () => {
  test("show draws the step's view once; follow draws it again only while 3D is on", async () => {
    const parts = shell();
    const { renderer, calls, views } = fake();
    const follow = wire(parts, breadboard, null, renderer);
    follow();
    expect(calls).toEqual([]); // 3D is off
    await press(parts.on);
    expect(calls).toEqual(["show", "step"]);
    at = 6;
    follow();
    await settle();
    expect(calls).toEqual(["show", "step", "step"]);
    expect(views.map((v) => v.line)).toEqual(["Step 3 of 9", "Step 6 of 9"]);
    await press(parts.off);
    follow();
    expect(calls).toEqual(["show", "step", "step", "clear"]);
  });

  test("follow does nothing while a show is pending, and the step is drawn once when it ends", async () => {
    const parts = shell();
    let open!: () => void;
    const { renderer, calls } = fake(false, new Promise<void>((done) => (open = done)));
    const follow = wire(parts, breadboard, null, renderer);
    const pending = parts.on.onclick!();
    follow();
    expect(calls).toEqual(["show"]);
    open();
    await pending;
    expect(calls).toEqual(["show", "step"]);
  });

  test("two overlapping shows: follow waits until both ended", async () => {
    const parts = shell();
    const gates: (() => void)[] = [];
    const calls: string[] = [];
    const renderer: Renderer3d = {
      ...fake().renderer,
      show: () => new Promise<void>((done) => void gates.push(done)),
      step: async () => void calls.push("step"),
    };
    const follow = wire(parts, breadboard, null, renderer);
    const first = parts.on.onclick!();
    await parts.off.onclick!();
    const second = parts.on.onclick!();
    gates[0]();
    await first;
    follow();
    expect(calls).toEqual([]); // the second show is still pending
    gates[1]();
    await second;
    expect(calls).toEqual(["step"]);
  });

  test("a leave of 3D during a pending show draws no step", async () => {
    const parts = shell();
    let open!: () => void;
    const { renderer, calls } = fake(false, new Promise<void>((done) => (open = done)));
    wire(parts, breadboard, null, renderer);
    const pending = parts.on.onclick!();
    await parts.off.onclick!();
    open();
    await pending;
    expect(calls).toEqual(["show", "clear"]);
  });

  test("a step that fails shows the no-3D state", async () => {
    const parts = shell();
    const { renderer } = fake();
    wire(parts, breadboard, null, { ...renderer, step: async () => Promise.reject(new Error("tainted")) });
    await press(parts.on);
    expect([parts.none.hidden, parts.view.hidden]).toEqual([false, true]);
  });

  test("the caption names only the parts placed by the step", async () => {
    const unshaped = flatAs(flatBoard, ["TactileButton", "LedRed5mm", "R1"]); // P1892: on the flat copy; P2037: the core lays them flat
    const flat = shell();
    at = 2;
    wire(flat, unshaped, null, fake().renderer);
    await press(flat.on);
    expect(flat.caption.textContent).toBe("Turn. Flat: 6x6 mm tactile push button. Board flat.");
    at = 3;
  });

  test("a written preview does not grey 3D out", () => {
    const parts = shell();
    wire(parts, breadboard, { ...preview, written: true }, fake().renderer);
    expect([greyed(parts.on), parts.reason.hidden]).toEqual([false, true]);
  });
});

test("in 3D the arrows step the walk: the key handler has no 3D guard", () => {
  const source = readFileSync(join(import.meta.dir, "..", "src", "screen.ts"), "utf8");
  expect(source.slice(source.indexOf("doc.onkeydown = (e) =>"))).not.toContain("stage3d");
});

test("paint() tells the 3D view of the step after it drew the veil, so the plate is the 2D picture of that step; render() paints after the preview (P1949)", () => {
  const source = readFileSync(join(import.meta.dir, "..", "src", "screen.ts"), "utf8");
  const paint = source.slice(source.indexOf("function paint(): void {"), source.indexOf("function render(): void {"));
  expect(paint.indexOf("follow3d();")).toBeGreaterThan(paint.indexOf("drawVeil(mounted"));
  const render = source.slice(source.indexOf("function render(): void {"));
  expect(render.indexOf("paint();")).toBeGreaterThan(render.indexOf("showPreview("));
  expect(render).not.toContain("drawVeil(");
});

test("P1949: a press of the step view calls paint() only, never render() (it would drop a held drag, hide a refused drop's strip and rewrite the readout)", () => {
  const source = readFileSync(join(import.meta.dir, "..", "src", "screen.ts"), "utf8");
  expect(source).toContain("wireFocus(focusParts, storageOf(doc), () => paint())");
  expect(source).not.toContain("() => render()");
});

test("P1949: paint() passes the view to drawVeil and to the 3D view, and the renderer lights with the view's dim", () => {
  const dir = join(import.meta.dir, "..", "src");
  const screen = readFileSync(join(dir, "screen.ts"), "utf8");
  expect(screen).toContain('words.dataset.unsafe ?? "", !wholeBoard());');
  expect(screen).toContain("dim: !wholeBoard(),");
  expect(readFileSync(join(dir, "viewer_3d.ts"), "utf8")).toContain("light(board, view.step, view.dim);");
  expect(readFileSync(join(dir, "viewer_3d.ts"), "utf8")).toContain("this.stage.outline(outlined(board, view.step)"); // P1949: the outline follows the step
  expect(readFileSync(join(dir, "stage3d.ts"), "utf8")).toContain("this.ring.selectedObjects = [];"); // and a board that is dropped leaves nothing outlined
});

test("P2049: draw() renders the world first and the outline's ring on top, and no EffectComposer is left (a composer blended the see-through LED glass in linear light and turned it pink; bun has no GPU, so only the pictures test the colour)", () => {
  const source = readFileSync(join(import.meta.dir, "..", "src", "stage3d.ts"), "utf8");
  const draw = source.slice(source.indexOf("private draw(): void {"));
  expect(draw.indexOf("this.renderer.render(this.world, this.camera);")).toBeGreaterThan(-1);
  expect(draw.indexOf("this.ring.render(this.renderer,")).toBeGreaterThan(draw.indexOf("this.renderer.render(this.world, this.camera);"));
  expect(source).not.toContain("EffectComposer");
  expect(source).toContain("this.ring.setSize(width * ratio, height * ratio);"); // fit() sizes the ring's buffers in device pixels
});
