import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { Preview } from "../src/envelope";
import { type Scene, sceneOf } from "../src/scene";
import { type Switch3d, wireSwitch3d } from "../src/switch_3d";
import type { Renderer3d } from "../src/viewer_3d";

const fixture = (name: string): Scene =>
  sceneOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", name + ".scene.json"), "utf8")));
const breadboard = fixture("button-light-xiao");
const perfboard = fixture("button-light.perfboard");
const preview: Preview = { words: "Moved.", written: false, parts: [], joins: [] };

type Button = { attributes: Record<string, string>; disabled: boolean; onclick: (() => unknown) | null; setAttribute(n: string, v: string): void; getAttribute(n: string): string | null };
const button = (pressed?: boolean): Button => {
  const attributes: Record<string, string> = pressed === undefined ? {} : { "aria-pressed": String(pressed) };
  return { attributes, disabled: false, onclick: null, setAttribute: (n, v) => void (attributes[n] = v), getAttribute: (n) => attributes[n] ?? null };
};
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
    caption: { ...box(), dataset: { turn: "Turn.", unknown: "Flat: {parts}.", assumed: "Assumed: {parts}.", guesses: "Guesses." } },
    none: box(),
    back: button(),
    left: button(),
    right: button(),
    above: button(),
    reset: button(),
  };
};
const fake = (fails = false) => {
  const calls: string[] = [];
  const renderer: Renderer3d = {
    show: async () => {
      calls.push("show");
      if (fails) throw new Error("tainted");
    },
    turn: (degrees) => void calls.push("turn " + degrees),
    fromAbove: () => void calls.push("fromAbove"),
    reset: () => void calls.push("reset"),
    clear: () => void calls.push("clear"),
  };
  return { renderer, calls };
};
const settle = () => new Promise((done) => setTimeout(done, 0));
const press = async (b: Button) => {
  await b.onclick!();
  await settle();
};
const wire = (parts: ReturnType<typeof shell>, scene: Scene, shown: Preview | null, renderer: Renderer3d, canDraw = true) =>
  wireSwitch3d(parts as unknown as Switch3d, scene, shown, renderer, () => canDraw);

describe("wireSwitch3d", () => {
  test("a breadboard with no preview shows the switch, both buttons free", () => {
    const parts = shell();
    wire(parts, breadboard, null, fake().renderer);
    expect([parts.control.hidden, parts.on.disabled, parts.reason.hidden]).toEqual([false, false, true]);
  });

  test("a perfboard and a move preview keep the switch in sight with 3D greyed out and its reason", () => {
    for (const [scene, shown, why] of [[perfboard, null, "A breadboard only."], [breadboard, preview, "Keep the move first."]] as const) {
      const parts = shell();
      wire(parts, scene, shown, fake().renderer);
      expect([parts.control.hidden, parts.on.disabled, parts.reason.hidden, parts.reason.textContent]).toEqual([false, true, false, why]);
    }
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
  });

  test("3D with WebGL sets the page's 3D state and draws once; its tools turn the camera", async () => {
    const parts = shell();
    const { renderer, calls } = fake();
    wire(parts, breadboard, null, renderer);
    await press(parts.on);
    expect([parts.body.attributes["data-view3d"], parts.stage.hidden, parts.view.hidden, parts.none.hidden, parts.on.attributes["aria-pressed"]]).toEqual(["on", false, false, true, "true"]);
    for (const tool of [parts.left, parts.right, parts.above, parts.reset]) await press(tool);
    expect(calls).toEqual(["show", "turn 30", "turn -30", "fromAbove", "reset"]);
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
    expect(calls).toEqual(["show", "clear"]);
    expect([parts.body.attributes["data-view3d"], parts.stage.hidden]).toEqual([undefined, true]);
  });

  test("a redraw keeps 3D on and draws the new scene; a redraw into a preview goes back to 2D", async () => {
    const parts = shell();
    const { renderer, calls } = fake();
    wire(parts, breadboard, null, renderer);
    await press(parts.on);
    wire(parts, breadboard, null, renderer);
    await settle();
    expect(calls).toEqual(["show", "show"]);
    expect(parts.body.attributes["data-view3d"]).toBe("on");
    wire(parts, breadboard, preview, renderer);
    await settle();
    expect(calls).toEqual(["show", "show", "clear"]);
    expect([parts.body.attributes["data-view3d"], parts.on.disabled]).toEqual([undefined, true]);
  });

  test("P1889 step 6: the caption names only what is still flat and what spark assumed", () => {
    const parts = shell();
    wire(parts, breadboard, null, fake().renderer);
    expect(parts.caption.textContent).toBe("Turn. Flat: board. Assumed: R1. Guesses.");
  });
});
