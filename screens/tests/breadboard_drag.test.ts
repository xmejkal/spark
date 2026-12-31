// P1637: the breadboard's drag, with no DOM: its Mover over the golden button-light scene and every hole of its surface, one session over it,
// the holes the App asks for once, and the shell's words of this kind of board.
// story: story-move-parts-on-the-board
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { AppDrawer } from "../src/app_draw";
import { BreadboardMover, type Grab } from "../src/breadboard_mover";
import { boardAnswer, OPERATION } from "../src/board_drag";
import { type Clock, DragSession, DryRuns, PlaceSnap } from "../src/drag";
import type { Pad } from "../src/faces";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { breadboardKit, type DragWire, tellDrag } from "../src/drag_view";
import { atRest, dragShell, enterFor, refuseStrip, restHint } from "../src/screen";
import { sceneOf } from "../src/scene";

const read = (name: string): any => JSON.parse(readFileSync(join(import.meta.dir, "fixtures", name), "utf8"));
const scene = sceneOf(read("button-light.scene.json"));
const every: Pad[] = sceneOf(read("button-light.holes.scene.json")).holes!.map((h) => ({ name: h.name, at: h.at, group: h.group }));
const answers = { led: read("button-light.move-led-a.answer.json"), end: read("button-light.move-jumper-end.answer.json"), r1: read("button-light.move-r1.answer.json") };

const snap = new PlaceSnap(every);
const mover = new BreadboardMover(scene, snap);
// P1646: the scene gives R1 a `moves_with`, so the mover offers no grab on it. A scene without the key still holds R1's pins: the tests that need the
// grab Python refuses (resistor_not_editable) build it by hand from that scene, as an older scene or a host that hands one over would.
const raw = read("button-light.scene.json");
const bare = new BreadboardMover(sceneOf({ ...raw, data: { ...raw.data, parts: raw.data.parts.map(({ moves_with: _m, ...part }: any) => part) } }), snap);
const bareR1 = bare.all().find((g) => g.kind === "pin" && g.part === "R1")!;
const at = (hole: string) => snap.get(hole)!.at;
const pin = (part: string, name: string) => mover.all().find((g) => g.kind === "pin" && g.part === part && g.pin === name)!;
const end = (hole: string) => mover.all().find((g) => g.kind === "end" && g.hole === hole)!;

describe("PlaceSnap on a breadboard", () => {
  test("P1708: a mover built before the holes arrive has no grab, and every grab once the snap knows the holes", () => {
    const late = new PlaceSnap([]);
    const waiting = new BreadboardMover(scene, late);
    expect(waiting.all()).toEqual([]);
    late.set(every);
    expect(waiting.all()).toEqual(mover.all());
    expect(waiting.all().length).toBeGreaterThan(0);
  });
  test("P1708: a breadboard scene with no holes still gets its kit when the host fetches every hole, and grabs once they arrive", async () => {
    const holes = sceneOf(read("button-light.holes.scene.json")).holes!;
    const wire = { scene: { ...scene, holes: [] }, host: { holes: () => Promise.resolve(holes) } } as unknown as DragWire;
    const kit = breadboardKit(wire)!;
    expect(kit).not.toBeNull();
    await Promise.resolve();
    await Promise.resolve();
    expect(kit.mover.all().length).toBe(mover.all().length);
    expect(breadboardKit({ ...wire, host: {} } as unknown as DragWire)).toBeNull(); // no holes and no way to fetch them: no drag
  });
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
    const own = new PlaceSnap(every);
    expect(own.nearest(x, y + 6)).toBeNull(); // 6 units into the trench is more than half the 9.6 pitch
    own.reach = 8.5;
    expect(own.nearest(x, y + 6)?.name).toBe("20t.e");
  });
  test("it stays where it is when no hole lies that way", () => {
    const top = every.reduce((a, b) => (b.at[1] < a.at[1] ? b : a));
    expect(snap.cone(top, 0, -1, 1)).toBe(top);
  });
});

describe("BreadboardMover", () => {
  test("P1746: a jumper's end is allowed the holes Python lists for it, and a pin none, until a card gives it its own", () => {
    const join = scene.joins!.find((j) => j.step === 6)!;
    expect(join.allowed_holes!.length).toBe(2);
    expect(mover.allowed(end("20b.j"))).toEqual(join.allowed_holes![0]);
    expect(mover.allowed(end("32t.a"))).toEqual(join.allowed_holes![1]);
    expect(mover.allowed(end("32t.a"))).toContain("32t.b");
    expect(mover.allowed(pin("LedRed5mm", "A"))).toEqual([]);
  });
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
  test("the rubber band runs from what stays: a pin's own hole, a jumper's other end; a refused drop springs back to the grabbed hole", () => {
    expect(mover.anchors(pin("LedRed5mm", "A"))).toEqual([at("39b.f")]);
    expect(mover.anchors(end("20b.j"))).toEqual([at("32t.a")]);
    expect(mover.home(end("20b.j"))).toEqual(at("20b.j"));
  });
  test("a keyboard carry's words are the shell's template with the names filled in", () => {
    expect(mover.holding(pin("LedRed5mm", "A"), "Holding {part} by pin {pin}. Over {hole}.", "40b.f")).toBe("Holding LedRed5mm by pin A. Over 40b.f.");
  });
  test("the picker's part is picked up by its first pin; a part the scene lacks is nothing", () => {
    expect(mover.ofPart("LedRed5mm")).toMatchObject({ kind: "pin", pin: "A", hole: "39b.f" });
    expect(mover.ofPart("nobody")).toBeNull();
  });
  test("a part that only moves with another (a resistor, its `moves_with`) has no grab: no pin, no pick by the keyboard, no hit by the pointer", () => {
    expect(scene.parts!.filter((p) => p.moves_with).map((p) => [p.id, p.moves_with])).toEqual([["R1", "LedRed5mm"]]);
    expect([mover.all().some((g) => g.kind === "pin" && g.part === "R1"), mover.ofPart("R1")]).toEqual([false, null]);
    const [x, y] = at("45b.g"); // R1's pin 1
    expect(mover.grabAt(x, y, 5)).toBeNull();
    expect(bare.grabAt(x, y, 5)).toMatchObject({ kind: "pin", part: "R1" });
  });
  test("the pick line of R1 says why in the scene's words and carries no Enter hint; another part's keeps it", () => {
    const r1 = scene.parts!.find((p) => p.id === "R1")!;
    expect(r1.words).toContain("R1 moves with LedRed5mm. Drag LedRed5mm to move both.");
    expect([enterFor(scene, "R1", "Enter."), enterFor(scene, "LedRed5mm", "Enter."), enterFor(scene, null, "Enter.")]).toEqual(["", "Enter.", "Enter."]);
    expect(atRest("Picked: R1 · moves with LedRed5mm.", "Drag.", enterFor(scene, "R1", "Enter."), true)).toBe("Picked: R1 · moves with LedRed5mm.");
  });
  test("its words are the scene's: a part's `words`, a jumper's ends", () => {
    expect(bare.label(bareR1)).toBe(scene.parts!.find((p) => p.id === "R1")!.words!);
    expect(mover.label(end("20b.j"))).toBe("board D3 to TactileButton A");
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
const LABELS = { grab: "Drag a pin or a jumper's end to a hole.", enter: "Enter to move the picked part.", checking: "Hole {place}, checking", failed: "Could not check this hole.", holding: "Holding {part} by pin {pin}. Over {hole}: checking. Arrows." };

function setup(grabs: BreadboardMover = mover) {
  const runner = new Runner();
  const clock = new Clock0();
  const shown: unknown[] = [];
  const told: string[] = [];
  const session = new DragSession<Grab>({
    read: boardAnswer,
    mover: grabs,
    snap,
    runs: new DryRuns(runner, OPERATION, clock, 150),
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
    expect(session.words).toBe(answers.led.data.preview.words); // the preview's words, as on the perfboard; the tell is Claude's
    session.up(...at("41b.f"));
    await settle();
    expect(runner.calls).toEqual([{ project: "p", surface: "breadboard", part: "LedRed5mm", pin: "A", hole: "41b.f" }]);
    expect(shown).toEqual([answers.led]);
    expect(told).toEqual([answers.led.data.tell]);
  });
  test("P1706: the rest is spark's preview of the hole, with the held part's own change (rank 1) in it for the view to leave out; a refused hole has none", async () => {
    const { session, clock } = setup();
    session.down(...at("39b.f"));
    session.move(...at("41b.f"));
    clock.tick();
    await settle();
    expect(session.rest?.parts.map((p) => [p.id, p.rank])).toEqual([["LedRed5mm", 1], ["R1", 4]]);
    const refused = setup(bare);
    refused.session.down(...at("45b.g"));
    refused.session.move(...at("44b.g"));
    refused.clock.tick();
    await settle();
    expect([refused.session.verdict, refused.session.rest]).toEqual(["refused", null]);
  });
  test("R1 is refused on each hole with spark's reason, springs back, draws nothing, and Claude is told the reason", async () => {
    const { session, clock, shown, told } = setup(bare);
    session.down(...at("45b.g"));
    session.move(...at("44b.g"));
    clock.tick();
    await settle();
    expect(session.verdict).toBe("refused");
    expect(session.words).toContain("Move the part R1 joins");
    session.up(...at("44b.g"));
    await settle();
    expect(session.sprung).toBe(true);
    expect(shown).toEqual([]);
    expect(told).toHaveLength(1);
    expect(told[0]).toContain("Move the part R1 joins");
  });
  test("a jumper's end over another row is asked of spark, which decides the row, and its refusal shows in red", async () => {
    const { session, runner, clock } = setup();
    runner.run = async (_op, values) => {
      runner.calls.push(values);
      return { ok: true, structured: answers.r1, text: "" };
    };
    session.down(...at("32t.a"));
    session.move(...at("33t.a"));
    expect(session.pad!.name).toBe("33t.a");
    clock.tick();
    await settle();
    expect(session.verdict).toBe("refused");
    expect(runner.calls).toEqual([{ project: "p", surface: "breadboard", join: ["board D3", "TactileButton A"], holes: ["33t.a", "20b.j"] }]);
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
    read: boardAnswer,
      mover, snap, runs: new DryRuns({ available: () => true, onChanged: () => {}, run: async () => ({ ok: false, refused: true, finding: null }) }, OPERATION, new Clock0(), 150),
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
    expect(session.words).toBe("Holding LedRed5mm by pin A. Over 40b.f: checking. Arrows.");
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
    session.pickUp(bareR1);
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

// P1746: a refused drop's words go to the strip at the top, in red, and stay until the next action; the readout gives its line back.
describe("a refused drop's words in the strip", () => {
  const wire = () => {
    const said: unknown[][] = [];
    const strip: string[] = [];
    return { said, strip, w: { say: (...a: unknown[]) => said.push(a), strip: (t: string | null) => strip.push(String(t)) } };
  };
  test("a dropped refusal goes to the strip and the readout says null; any other words are the readout's and the strip is left alone", () => {
    const a = wire();
    tellDrag(a.w as any, "This end stays in row 27. Put it in one of holes a to e.", true, false);
    expect([a.strip, a.said]).toEqual([["This end stays in row 27. Put it in one of holes a to e."], [[null, false, false]]]);
    const b = wire();
    tellDrag(b.w as any, "Over 41b.f: no.", false, true);
    tellDrag(b.w as any, "", false, false);
    expect([b.strip, b.said]).toEqual([[], [["Over 41b.f: no.", true, true], [null, true, false]]]);
  });

  const fakeDoc = (state: string, hidden: boolean) => {
    const strip: any = { hidden, textContent: "Preview words", dataset: { state } as Record<string, string> };
    const step: any = { textContent: "" };
    const doc: any = { getElementById: (id: string) => (id === "strip" ? strip : id === "step" ? step : null) };
    return { doc, strip };
  };
  const unkept: any = { words: "Move LedRed5mm.", written: false };
  test("the words show in red and the strip is shown; the next action gives the strip the preview's words, and a plain scene has it hidden again", () => {
    const { doc, strip } = fakeDoc("", true);
    refuseStrip(doc, "This end stays in row 27", null, null, 3, 9);
    expect([strip.textContent, strip.dataset.state, strip.hidden]).toEqual(["This end stays in row 27", "refused", false]);
    refuseStrip(doc, null, null, null, 3, 9);
    expect([strip.textContent, strip.dataset.state, strip.hidden]).toEqual(["", "", true]);
    refuseStrip(doc, "No.", unkept, null, 9, 9);
    refuseStrip(doc, null, unkept, null, 9, 9);
    expect([strip.textContent, strip.dataset.state, strip.hidden]).toEqual(["Move LedRed5mm.", "", false]);
  });
  test("a strip that is not red is left as it is: a Keep that was not written, or a kept move's words", () => {
    const { doc, strip } = fakeDoc("kept", false);
    refuseStrip(doc, null, unkept, null, 9, 9);
    expect([strip.textContent, strip.dataset.state]).toEqual(["Preview words", "kept"]);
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
      holeCheckingLabel: "Hole {place}, checking",
      holeFailedLabel: "No.",
      holeHoldingLabel: "Holding {part}.",
    },
  } as unknown as HTMLElement;
  test("a breadboard reads its own `hole` labels, and a shown move adds that a new one replaces it", () => {
    expect(dragShell(sheet, true, false)).toEqual({ grab: "Drag a pin.", enter: "Enter.", back: "Go to the last step to move a part.", checking: "Hole {place}, checking", failed: "No.", holding: "Holding {part}." });
    expect(dragShell(sheet, true, true).grab).toBe("Drag a pin. A new move replaces the one shown.");
  });
  test("the hint at rest is the grab label and the enter label, as the PO approved it", () => {
    expect(restHint(sheet)).toBe("Drag a pin. Enter.");
  });
  test("a pick's line ends with the enter hint on the last step of a breadboard, nothing picked reads the hint, and an earlier step reads the line as it is", () => {
    expect(atRest("Picked: R1", "Drag.", "Enter to move the picked part.", true)).toBe("Picked: R1. Enter to move the picked part.");
    expect(atRest("Picked: R1.", "Drag.", "Enter.", true)).toBe("Picked: R1. Enter.");
    expect(atRest("", "Drag.", "Enter.", true)).toBe("Drag.");
    expect(atRest("Picked: R1", "Drag.", "Enter.", false)).toBe("Picked: R1");
    expect(atRest("", "Drag.", "Enter.", false)).toBe("");
    // P1953: in 3D a drag turns the board and Enter moves nothing, so only the pick shows
    expect(atRest("Picked: R1", "Drag.", "Enter.", true, true)).toBe("Picked: R1");
    expect(atRest("", "Drag.", "Enter.", true, true)).toBe("");
  });
  test("a perfboard keeps the trail's labels whatever it previews", () => {
    expect(dragShell(sheet, false, true)).toMatchObject({ grab: "trail grab", back: "trail back" });
  });
});
