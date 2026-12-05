// P1637: the breadboard's drag, with no DOM: its Mover over the golden button-light scene and every hole of its surface, one session over it,
// the holes the App asks for once, and the shell's words of this kind of board.
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { AppDrawer } from "../src/app_draw";
import { BreadboardMover, type Grab } from "../src/breadboard_mover";
import { type Clock, DragSession, DryRuns, HoleSnap, type Pad } from "../src/drag";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { dragShell, restHint } from "../src/screen";
import { sceneOf } from "../src/scene";

const read = (name: string): any => JSON.parse(readFileSync(join(import.meta.dir, "fixtures", name), "utf8"));
const scene = sceneOf(read("button-light.scene.json"));
const every: Pad[] = sceneOf(read("button-light.holes.scene.json")).holes!.map((h) => ({ name: h.name, at: h.at, group: h.group }));
const answers = { led: read("button-light.move-led-a.answer.json"), end: read("button-light.move-jumper-end.answer.json"), r1: read("button-light.move-r1.answer.json") };

const snap = new HoleSnap(every);
const mover = new BreadboardMover(scene, snap);
const at = (hole: string) => snap.get(hole)!.at;
const pin = (part: string, name: string) => mover.all().find((g) => g.kind === "pin" && g.part === part && g.pin === name)!;
const end = (hole: string) => mover.all().find((g) => g.kind === "end" && g.hole === hole)!;

describe("HoleSnap on a breadboard", () => {
  test("the pitch is 9.6 once every hole is known, and the taken holes alone give the same", () => {
    expect(snap.pitch).toBeCloseTo(9.6, 1);
    expect(every.length).toBeGreaterThan(scene.holes!.length);
  });
  test("an arrow goes to the next hole within 45 degrees, over the trench and to the rail", () => {
    const e = snap.get("20t.e")!;
    expect(snap.cone(e, 0, 1, 1).name).toBe("20b.f"); // down over the trench: the next hole is the other half's first
    expect(snap.cone(e, 1, 0, 1).at[0]).toBeGreaterThan(e.at[0]);
    expect(snap.cone(e, 1, 0, 1).at[1]).toBe(e.at[1]);
    expect(snap.cone(e, 0, 1, 5).name).not.toBe(snap.cone(e, 0, 1, 1).name);
  });
  test("a hit lands on the nearest hole within the mouse's reach when that is more than half a pitch (6.8 px is under 12 px)", () => {
    const [x, y] = at("20t.e");
    const own = new HoleSnap(every);
    expect(own.nearest(x, y + 6)).toBeNull(); // 6 units into the trench is more than half the 9.6 pitch
    own.reach = 8.5;
    expect(own.nearest(x, y + 6)?.name).toBe("20t.e");
  });
  test("it stays where it is when no hole lies that way, and honours the limit", () => {
    const top = every.reduce((a, b) => (b.at[1] < a.at[1] ? b : a));
    expect(snap.cone(top, 0, -1, 1)).toBe(top);
    expect(snap.cone(snap.get("20t.e")!, 0, 1, 1, (p) => p.group === "20t").name).toBe("20t.e");
  });
});

describe("BreadboardMover", () => {
  test("a part is grabbed by a pin, a jumper by an end, a pin before an end, and empty board by nothing", () => {
    const [x, y] = at("32t.e"); // TactileButton A
    expect(mover.grabAt(x + 1, y, 5)).toMatchObject({ kind: "pin", part: "TactileButton", pin: "A" });
    const [jx, jy] = at("20b.j");
    expect(mover.grabAt(jx, jy, 5)).toMatchObject({ kind: "end", hole: "20b.j", other: "32t.a" });
    expect(mover.grabAt(x + 4.7, y + 50, 5)).toBeNull();
  });
  test("a call is the pin's part, pin and hole, or the jumper's ends with the new hole first and the other end's after", () => {
    expect(mover.values(pin("LedRed5mm", "A"), "41b.f")).toEqual({ part: "LedRed5mm", pin: "A", hole: "41b.f" });
    expect(mover.values(end("20b.j"), "20b.j")).toEqual({ join: ["board D3", "TactileButton A"], holes: ["20b.j", "32t.a"] });
  });
  test("a jumper's end keeps its row, a pin goes to any hole", () => {
    const j = end("32t.a");
    expect(mover.allows(j, snap.get("32t.c")!)).toBe(true);
    expect(mover.allows(j, snap.get("33t.c")!)).toBe(false);
    expect(mover.allows(pin("LedRed5mm", "A"), snap.get("33t.c")!)).toBe(true);
  });
  test("the picker's part is picked up by its first pin; a part the scene lacks is nothing", () => {
    expect(mover.ofPart("LedRed5mm")).toMatchObject({ kind: "pin", pin: "A", hole: "39b.f" });
    expect(mover.ofPart("nobody")).toBeNull();
  });
  test("its words are the scene's: a part's `words`, a jumper's ends", () => {
    expect(mover.label(pin("R1", "1"))).toBe(scene.parts!.find((p) => p.id === "R1")!.words!);
    expect(mover.label(end("20b.j"))).toBe("board D3 to TactileButton A");
  });
  test("an answer's tell is what it says, and a refusal says none", () => {
    expect(mover.says(answers.led)).toBe(answers.led.data.tell);
    expect(mover.says(answers.r1)).toBeNull();
  });
});

class Runner implements OperationRunner {
  calls: Record<string, unknown>[] = [];
  available = () => true;
  onChanged = () => {};
  async run(_op: string, values: Record<string, unknown>): Promise<RunResult> {
    this.calls.push(values);
    const structured = values.part === "R1" ? answers.r1 : values.join ? answers.end : answers.led;
    return { ok: true, structured, text: "" };
  }
}
class Clock0 implements Clock {
  fns: Array<() => void> = [];
  set(fn: () => void): unknown {
    this.fns.push(fn);
    return this.fns.length - 1;
  }
  clear(h: unknown): void {
    this.fns[h as number] = () => {};
  }
  tick(): void {
    const run = this.fns;
    this.fns = [];
    run.forEach((f) => f());
  }
}
const settle = () => new Promise((r) => setTimeout(r, 0));
const LABELS = { grab: "Drag a pin or a jumper's end to a hole.", enter: "Enter to move the picked part.", checking: "Hole {pad}, checking", failed: "Could not check this hole." };

function setup() {
  const runner = new Runner();
  const clock = new Clock0();
  const shown: unknown[] = [];
  const told: string[] = [];
  const session = new DragSession<Grab>({
    mover,
    snap,
    runs: new DryRuns(runner, clock, 150),
    base: () => ({ project: "p", surface: "breadboard" }),
    labels: LABELS,
    radius: 12,
    preview: (e) => shown.push(e),
    told: (w) => told.push(w),
    render: () => {},
  });
  return { runner, clock, shown, told, session };
}

describe("a drag on a breadboard", () => {
  test("a pin dropped on a free hole asks spark once, draws the answer, then tells Claude spark's tell", async () => {
    const { session, runner, clock, shown, told } = setup();
    expect(session.down(...at("39b.f"))).toBe(true);
    session.move(...at("41b.f"));
    expect(session.words).toBe("Hole 41b.f, checking");
    clock.tick();
    await settle();
    expect(session.verdict).toBe("ok");
    expect(session.words).toBe(answers.led.data.tell);
    session.up(...at("41b.f"));
    await settle();
    expect(runner.calls).toEqual([{ project: "p", surface: "breadboard", part: "LedRed5mm", pin: "A", hole: "41b.f" }]);
    expect(shown).toEqual([answers.led]);
    expect(told).toEqual([answers.led.data.tell]);
  });
  test("R1 is refused on each hole with spark's reason, springs back, draws nothing, and Claude is told the reason", async () => {
    const { session, clock, shown, told } = setup();
    session.down(...at("45b.g"));
    session.move(...at("44b.g"));
    clock.tick();
    await settle();
    expect(session.verdict).toBe("refused");
    expect(session.words).toContain("move the part R1 joins");
    session.up(...at("44b.g"));
    await settle();
    expect(session.sprung).toBe(true);
    expect(shown).toEqual([]);
    expect(told).toHaveLength(1);
    expect(told[0]).toContain("move the part R1 joins");
  });
  test("a jumper's end snaps only to holes of its row: another row is no pad, and a drop there springs back with no run", async () => {
    const { session, runner } = setup();
    session.down(...at("32t.a"));
    session.move(...at("33t.a"));
    expect(session.pad).toBeNull();
    session.up(...at("33t.a"));
    expect(session.sprung).toBe(true);
    expect(runner.calls).toEqual([]);
  });
  test("a jumper's end dropped in its row sends the new hole first and the other end", async () => {
    const { session, runner, clock } = setup();
    session.down(...at("32t.a"));
    session.move(...at("32t.c"));
    clock.tick();
    await settle();
    session.up(...at("32t.c"));
    await settle();
    expect(runner.calls).toEqual([{ project: "p", surface: "breadboard", join: ["board D3", "TactileButton A"], holes: ["32t.c", "20b.j"] }]);
  });
  test("a run that could not run tells Claude nothing: the shell's failed label is the App's sentence, never Claude's", async () => {
    const told: string[] = [];
    const session = new DragSession<Grab>({
      mover, snap, runs: new DryRuns({ available: () => true, onChanged: () => {}, run: async () => ({ ok: false, refused: true, finding: null }) }, new Clock0(), 150),
      base: () => ({}), labels: LABELS, radius: 12, preview: () => {}, told: (w) => told.push(w), render: () => {},
    });
    session.down(...at("39b.f"));
    session.up(...at("41b.f"));
    await settle();
    expect(session.words).toBe(LABELS.failed);
    expect(told).toEqual([]);
  });
  test("Esc lets go with no run and no word to Claude", async () => {
    const { session, runner, clock, told } = setup();
    session.down(...at("39b.f"));
    session.move(...at("41b.f"));
    session.key({ key: "Escape" });
    clock.tick();
    await settle();
    expect(session.state).toBe("idle");
    expect(runner.calls).toEqual([]);
    expect(told).toEqual([]);
  });
  test("the keyboard: the picker's part is picked up, Enter holds it by its first pin, an arrow steps within 45 degrees, Enter drops", async () => {
    const { session, runner, clock, shown } = setup();
    session.pickUp(mover.ofPart("LedRed5mm")!);
    expect(session.state).toBe("picked");
    expect(session.words).toBe(`${scene.parts!.find((p) => p.id === "LedRed5mm")!.words}. ${LABELS.grab} ${LABELS.enter}`);
    session.key({ key: "Enter" });
    expect(session.state).toBe("held");
    expect(session.pad!.name).toBe("39b.f");
    session.key({ key: "ArrowRight" });
    expect(session.pad!.at[0]).toBeGreaterThan(at("39b.f")[0]);
    expect(session.pad!.at[1]).toBe(at("39b.f")[1]);
    clock.tick();
    await settle();
    session.key({ key: "Enter" });
    await settle();
    expect(runner.calls).toHaveLength(1);
    expect(shown).toHaveLength(1);
  });
  test("a part that is not idle or picked is not picked up over the drag in the air", () => {
    const { session } = setup();
    session.down(...at("39b.f"));
    session.pickUp(pin("R1", "1"));
    expect(session.grab).toBe(pin("LedRed5mm", "A"));
  });
});

describe("the holes the App asks for", () => {
  function app(runner: OperationRunner) {
    let host: any;
    const d = new AppDrawer({
      doc: {} as Document,
      host: { runner, sink: { tell: (t: string) => void told.push(t) } as any },
      revalidator: { track: () => {}, untrack: () => {} },
      open: ((_s: any, _d: any, h: any) => {
        host = h;
        return () => 1;
      }) as any,
      refuse: (() => {}) as any,
      tell: () => {},
      afterDraw: () => {},
    });
    const told: string[] = [];
    d.use({ project: "/p" });
    d.draw({ structuredContent: read("button-light.scene.json") });
    return { host: host.drag, told };
  }

  test("show-layout with holes all runs once for each surface and project, and its holes are the scene's", async () => {
    const calls: any[] = [];
    const runner: OperationRunner = {
      available: () => true,
      onChanged: () => {},
      run: async (op, values) => {
        calls.push([op, values]);
        return { ok: true, structured: read("button-light.holes.scene.json"), text: "" };
      },
    };
    const { host } = app(runner);
    const [a, b] = await Promise.all([host.holes(scene), host.holes(scene)]);
    expect(calls).toEqual([["show-layout", { project: "/p", surface: "breadboard", holes: "all" }]]);
    expect(a).toBe(b);
    expect(a.length).toBeGreaterThan(scene.holes!.length);
  });
  test("a failed ask is asked again next time", async () => {
    let n = 0;
    const runner: OperationRunner = {
      available: () => true,
      onChanged: () => {},
      run: async () => (++n === 1 ? { ok: false, refused: true, finding: null } : { ok: true, structured: read("button-light.holes.scene.json"), text: "" }),
    };
    const { host } = app(runner);
    await expect(host.holes(scene)).rejects.toThrow();
    expect((await host.holes(scene)).length).toBeGreaterThan(0);
  });
  test("what Claude is told after a drop goes quietly through the sink", () => {
    const { host, told } = app({ available: () => true, onChanged: () => {}, run: async () => ({ ok: false, refused: true, finding: null }) });
    host.told("Keep it.");
    expect(told).toEqual(["Keep it."]);
  });
});

describe("the shell's words of the breadboard drag", () => {
  const sheet = {
    dataset: {
      grabLabel: "trail grab",
      backLabel: "trail back",
      holeGrabLabel: "Drag a pin.",
      holeEnterLabel: "Enter.",
      holeLastLabel: "Go to the last step to move a part.",
      holeAgainLabel: "A new move replaces the one shown.",
      holeCheckingLabel: "Hole {pad}, checking",
      holeFailedLabel: "No.",
    },
  } as unknown as HTMLElement;
  test("a breadboard reads its own `hole` labels, and a shown move adds that a new one replaces it", () => {
    expect(dragShell(sheet, true, false)).toEqual({ grab: "Drag a pin.", enter: "Enter.", back: "Go to the last step to move a part.", checking: "Hole {pad}, checking", failed: "No." });
    expect(dragShell(sheet, true, true).grab).toBe("Drag a pin. A new move replaces the one shown.");
  });
  test("the hint at rest is the grab label and the enter label, as the PO approved it", () => {
    expect(restHint(sheet)).toBe("Drag a pin. Enter.");
  });
  test("a perfboard keeps the trail's labels whatever it previews", () => {
    expect(dragShell(sheet, false, true)).toMatchObject({ grab: "trail grab", back: "trail back" });
  });
});
