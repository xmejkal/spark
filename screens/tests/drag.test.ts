import { describe, expect, test } from "bun:test";
import { boardAnswer, OPERATION } from "../src/board_drag";
import { type Clock, DragSession, DryRuns, PlaceSnap, REST_MS, thingLine } from "../src/drag";
import type { OperationRunner, RunResult } from "../src/operation_runner";
import { TrailMover } from "../src/trail_mover";
import { pads, scene, subjects } from "./perfboard_fixture";

const snap = new PlaceSnap(pads);
const mover = new TrailMover(scene.joins ?? [], snap, subjects);
const at = (name: string) => snap.get(name)!.at;
const trail8 = mover.all()[2]; // TactileButton A to board D3: a12 a11 b11 c11 d11 d10

const ok = (words: string, joins: unknown[] = []): RunResult => ({
  ok: true,
  text: "",
  structured: { op: "edit-layout", status: "ok", data: { preview: { words, written: false, tag_size: 9, parts: [], joins: [] }, scene: { joins } } },
});
const refusedRun = (sentence: string): RunResult => ({
  ok: true,
  text: "",
  structured: { op: "edit-layout", status: "problems", problems: [{ sentence, fix: "Pick another pad." }], data: null },
});

// A runner that answers by the through pad, at once, or when a test says so.
class ScriptedRunner implements OperationRunner {
  calls: Record<string, unknown>[] = [];
  held: Array<{ values: Record<string, unknown>; settle: (r: RunResult) => void }> = [];
  constructor(private answer: (pad: string) => RunResult | null = () => null) {}
  available = () => true;
  onChanged = () => {};
  run(op: string, values: Record<string, unknown>): Promise<RunResult> {
    expect(op).toBe(OPERATION);
    this.calls.push(values);
    const now = this.answer(values.through as string);
    if (now) return Promise.resolve(now);
    return new Promise((settle) => this.held.push({ values, settle }));
  }
}

class FakeClock implements Clock {
  fns: Array<() => void> = [];
  set(fn: () => void): unknown {
    this.fns.push(fn);
    return this.fns.length - 1;
  }
  clear(handle: unknown): void {
    this.fns[handle as number] = () => {};
  }
  tick(): void {
    const run = this.fns;
    this.fns = [];
    run.forEach((f) => f());
  }
}
const settle = () => new Promise((r) => setTimeout(r, 0));
const LABELS = { grab: "Drag to lay this trail through another pad.", enter: "Enter to move.", checking: "Through {place}, checking", failed: "Could not check this pad: the chat did not pass the call to spark." };

function setup(answer: (pad: string) => RunResult | null, acted?: () => void) {
  const runner = new ScriptedRunner(answer);
  const clock = new FakeClock();
  const shown: Record<string, unknown>[] = [];
  const valuesShown: Record<string, unknown>[] = [];
  const session = new DragSession({
    read: boardAnswer,
    mover,
    snap,
    runs: new DryRuns(runner, OPERATION, clock, 150),
    base: () => ({ project: "p", surface: "perfboard" }),
    labels: LABELS,
    radius: 12,
    preview: (e, values) => (shown.push(e), valuesShown.push(values)),
    render: () => {},
    acted,
  });
  return { runner, clock, shown, valuesShown, session };
}
const pick = (s: DragSession<typeof trail8>) => s.down(...at("b11"));
const over = (s: DragSession<typeof trail8>, pad: string) => s.move(...at(pad));

describe("a pointer drag", () => {
  test("a press on a trail holds it; a press on nothing does not", () => {
    const { session } = setup(() => null);
    expect(session.down(5000, 5000)).toBe(false);
    expect(session.state).toBe("idle");
    expect(pick(session)).toBe(true);
    expect(session.state).toBe("held");
  });

  test("a pad is checked after the pause, one call with the card's values, and an allowed answer shows spark's words and the faint path", async () => {
    const joined = [{ kind: "bare-wire", ends: trail8.ends, holes: ["a12", "e9", "d10"], step: 8 }];
    const { session, runner, clock } = setup(() => ok("Keep the join through pad e9.", joined));
    pick(session);
    over(session, "e9");
    expect(session.verdict).toBe("checking");
    expect(session.words).toBe("Through e9, checking");
    expect(runner.calls).toHaveLength(0);
    clock.tick();
    await settle();
    expect(runner.calls).toEqual([{ project: "p", surface: "perfboard", join: ["TactileButton A", "board D3"], through: "e9" }]);
    expect(session.verdict).toBe("ok");
    expect(session.words).toBe("Keep the join through pad e9.");
    expect(session.faint).toEqual([at("a12"), at("e9"), at("d10")]);
  });

  test("a drop on the pad the hover checked opens spark's preview and asks nothing again", async () => {
    const { session, runner, clock, shown } = setup(() => ok("words"));
    pick(session);
    over(session, "e9");
    clock.tick();
    await settle();
    session.up(...at("e9"));
    await settle();
    expect(runner.calls).toHaveLength(1);
    expect(shown).toHaveLength(1);
    expect(session.state).toBe("idle");
    expect(session.sprung).toBe(false);
  });

  test("P1577: a drop hands the preview the exact values of the call that made it, for Keep to resend", async () => {
    const { session, runner, valuesShown } = setup(() => ok("words"));
    pick(session);
    over(session, "e9");
    session.up(...at("e9"));
    await settle();
    expect(valuesShown).toEqual([runner.calls[0]]);
    expect(valuesShown[0].project).toBe("p");
  });

  test("a drop before the hover's run asked runs once and opens the preview", async () => {
    const { session, runner, shown } = setup(() => ok("words"));
    pick(session);
    over(session, "e9");
    session.up(...at("e9"));
    await settle();
    expect(runner.calls).toHaveLength(1);
    expect(shown).toHaveLength(1);
  });

  test("a refused pad shows spark's words, and a drop there springs back with them and opens nothing", async () => {
    const { session, clock, shown } = setup(() => refusedRun("No trail runs there."));
    pick(session);
    over(session, "a20");
    clock.tick();
    await settle();
    expect(session.verdict).toBe("refused");
    expect(session.words).toBe("No trail runs there. Pick another pad.");
    session.up(...at("a20"));
    await settle();
    expect(shown).toHaveLength(0);
    expect(session.state).toBe("idle");
    expect(session.sprung).toBe(true);
    expect(session.words).toBe("No trail runs there. Pick another pad.");
  });

  test("a run that could not run springs back with its finding, or the shell's words when it has none", async () => {
    const { session, shown } = setup(() => ({ ok: false, refused: true, finding: null }));
    pick(session);
    over(session, "e9");
    session.up(...at("e9"));
    await settle();
    expect(shown).toHaveLength(0);
    expect(session.sprung).toBe(true);
    expect(session.words).toBe(LABELS.failed);
    const again = setup(() => ({ ok: false, refused: false, finding: "The record is gone." }));
    pick(again.session);
    over(again.session, "e9");
    again.session.up(...at("e9"));
    await settle();
    expect(again.session.words).toBe("The record is gone.");
  });

  test("a drop on the trail's own pad, off the pads or outside the board makes no run and springs back", async () => {
    const { session, runner, shown } = setup(() => ok("words"));
    pick(session);
    session.up(...at("c11"));
    expect(session.sprung).toBe(true);
    pick(session);
    session.up(5000, 5000);
    expect(session.sprung).toBe(true);
    pick(session);
    session.up(...at("e9"), false);
    expect(session.sprung).toBe(true);
    await settle();
    expect(runner.calls).toHaveLength(0);
    expect(shown).toHaveLength(0);
  });

  test("moving over the trail's own pad, or off the pads, asks nothing", async () => {
    const { session, runner, clock } = setup(() => ok("words"));
    pick(session);
    over(session, "c11");
    expect(session.verdict).toBeNull();
    session.move(5000, 5000);
    clock.tick();
    await settle();
    expect(runner.calls).toHaveLength(0);
  });

  test("Escape in a drag makes no run, springs back, and an answer that arrives after it is dropped", async () => {
    const { session, runner, clock, shown } = setup(() => null);
    pick(session);
    over(session, "e9");
    clock.tick();
    expect(runner.held).toHaveLength(1);
    expect(session.key({ key: "Escape" })).toBe(true);
    runner.held[0].settle(ok("late"));
    await settle();
    expect(session.state).toBe("idle");
    expect(session.sprung).toBe(true);
    expect(session.verdict).toBeNull();
    expect(shown).toHaveLength(0);
  });

  test("a drop cancelled while its run is out opens nothing", async () => {
    const { session, runner, shown } = setup(() => null);
    pick(session);
    over(session, "e9");
    session.up(...at("e9"));
    expect(session.state).toBe("dropping");
    session.cancel();
    runner.held[0].settle(ok("late"));
    await settle();
    expect(shown).toHaveLength(0);
    expect(session.state).toBe("idle");
  });
});

describe("the snap's edge", () => {
  test("a point exactly half a pitch from a pad is on it", () => {
    const edge = new PlaceSnap([{ name: "a", at: [0, 0] }, { name: "b", at: [10, 0] }]);
    expect(edge.pitch).toBe(10);
    expect(edge.nearest(5, 0)).not.toBeNull();
    expect(edge.nearest(5.01, 0)?.name).toBe("b");
    expect(edge.nearest(2.5, 5.01)).toBeNull();
  });
});

describe("forget", () => {
  test("a refusal's words and red mark end when the step or the face changes (the view calls forget after cancel)", async () => {
    const { session } = setup(() => refusedRun("No trail runs there."));
    pick(session);
    over(session, "a20");
    session.up(...at("a20"));
    await settle();
    expect(session.words).not.toBe("");
    expect(session.sprung).toBe(true);
    session.cancel();
    session.forget();
    expect(session.words).toBe("");
    expect(session.sprung).toBe(false);
    expect(session.verdict).toBeNull();
  });
  test("it leaves a drag in the air alone", () => {
    const { session } = setup(() => null);
    pick(session);
    session.forget();
    expect(session.state).toBe("held");
  });
});

describe("the person's next action (P1746)", () => {
  test("a grab, a pick up and a forget each call `acted`, and a press on nothing and a drag's own moves do not", async () => {
    let acted = 0;
    const { session } = setup(() => refusedRun("No trail runs there."), () => acted++);
    expect(session.down(5000, 5000)).toBe(false);
    expect(acted).toBe(0);
    pick(session);
    expect(acted).toBe(1);
    over(session, "a20");
    session.up(...at("a20"));
    await settle();
    expect(acted).toBe(1); // the refused drop itself is no action: its words stand
    session.forget();
    expect(acted).toBe(2);
    session.forget(); // nothing to forget, and the strip may still hold an older refusal: called all the same
    expect(acted).toBe(3);
    session.pickUp(trail8);
    expect(acted).toBe(4);
  });

  test("a pick by the arrow keys and Enter on a picked item each call `acted` (the P1746 review: the perfboard's keys)", () => {
    let acted = 0;
    const { session } = setup(() => null, () => acted++);
    expect(session.key({ key: "ArrowRight", shiftKey: false })).toBe(true);
    expect(acted).toBe(1);
    expect(session.key({ key: "Enter", shiftKey: false })).toBe(true);
    expect([session.state, acted]).toEqual(["held", 2]);
  });
});

describe("the dry runs", () => {
  test("a fast sweep over four pads asks for the last one only, once", async () => {
    const { session, runner, clock } = setup(() => ok("words"));
    pick(session);
    for (const pad of ["e9", "e8", "e7", "e6"]) over(session, pad);
    clock.tick();
    await settle();
    expect(runner.calls.map((c) => c.through)).toEqual(["e6"]);
  });

  test("while one run is out, the waiting runs are one, the latest", async () => {
    const { session, runner, clock } = setup(() => null);
    pick(session);
    over(session, "e9");
    clock.tick(); // e9 is out
    over(session, "e8");
    clock.tick(); // e8 waits for the run
    over(session, "e7");
    clock.tick(); // e7 replaces e8
    expect(runner.held.map((h) => h.values.through)).toEqual(["e9"]);
    runner.held[0].settle(ok("words"));
    await settle();
    expect(runner.held.map((h) => h.values.through)).toEqual(["e9", "e7"]);
  });

  test("a cancel drops the waiting run too: when the run out settles, only it was ever asked", async () => {
    const { session, runner, clock } = setup(() => null);
    pick(session);
    over(session, "e9");
    clock.tick(); // e9 out
    over(session, "e8");
    clock.tick(); // e8 waits
    session.cancel();
    runner.held[0].settle(ok("words"));
    await settle();
    expect(runner.held.map((h) => h.values.through)).toEqual(["e9"]);
  });

  test("an answer that comes after a cancel is not told to the asker", async () => {
    const runner = new ScriptedRunner(() => null);
    const clock = new FakeClock();
    const runs = new DryRuns(runner, OPERATION, clock, 150);
    const told: RunResult[] = [];
    runs.ask("k", { through: "e9" }, (r) => told.push(r));
    clock.tick();
    runs.cancel();
    runner.held[0].settle(ok("late"));
    await settle();
    expect(told).toEqual([]);
    runs.ask("k2", { through: "e8" }, (r) => told.push(r));
    clock.tick();
    runner.held[1].settle(ok("now"));
    await settle();
    expect(told).toHaveLength(1);
  });

  test("an answer is kept: coming back to a pad asks nothing", async () => {
    const { session, runner, clock } = setup(() => ok("words"));
    pick(session);
    over(session, "e9");
    clock.tick();
    await settle();
    over(session, "e8");
    over(session, "e9");
    expect(session.verdict).toBe("ok");
    expect(runner.calls).toHaveLength(1);
  });
});

describe("a keyboard drag", () => {
  const key = (s: DragSession<typeof trail8>, k: string, shiftKey = false) => s.key({ key: k, shiftKey });

  test("the arrows pick the next or previous trail and read it with the shell's label and the picture's words", () => {
    const { session } = setup(() => null);
    expect(key(session, "ArrowDown")).toBe(true);
    expect(session.state).toBe("picked");
    expect(session.words).toBe("TactileButton B to board GND. Drag to lay this trail through another pad. Enter to move.");
    key(session, "ArrowRight");
    expect(session.words).toBe("LedRed5mm K to TactileButton B. Drag to lay this trail through another pad. Enter to move.");
    key(session, "ArrowLeft");
    key(session, "ArrowLeft");
    expect(session.words).toContain("R1 end 1 to board A5"); // round the end
  });

  test("Enter picks up at the middle pad, an arrow moves one pad, Shift five, and Enter drops and runs", async () => {
    const { session, runner, clock, shown } = setup(() => ok("words"));
    key(session, "ArrowDown");
    key(session, "ArrowDown");
    key(session, "ArrowDown"); // trail 8
    key(session, "Enter");
    expect(session.state).toBe("held");
    expect(session.pad?.name).toBe("c11");
    key(session, "ArrowRight"); // one pad right on the picture: columns run right to left on the back
    expect(session.pad!.name).toBe("c10");
    key(session, "ArrowRight", true); // five pads
    expect(session.pad!.name).toBe("c5");
    clock.tick();
    await settle();
    key(session, "Enter");
    await settle();
    expect(runner.calls).toHaveLength(1);
    expect(runner.calls[0].through).toBe("c5");
    expect(shown).toHaveLength(1);
    expect(session.state).toBe("idle");
  });

  test("Enter picks the trail up and the readout says the grab line, without \"Enter to move.\"; each arrow says the checking line of its pad", () => {
    const { session } = setup(() => null);
    key(session, "ArrowDown");
    key(session, "Enter");
    expect(session.words).toBe(thingLine("TactileButton B to board GND", LABELS.grab));
    key(session, "ArrowRight");
    key(session, "ArrowDown"); // off the trail's own pads
    key(session, "ArrowDown");
    expect(session.words).toBe(`Through ${session.pad!.name}, checking`);
    key(session, "ArrowUp");
    key(session, "ArrowUp");
    key(session, "ArrowLeft"); // back onto the trail's own pad: no check runs there, the grab line stays
    expect(mover.own(session.grab!)).toContain(session.pad!.name);
    expect(session.words).toBe(thingLine("TactileButton B to board GND", LABELS.grab));
  });

  test("the hover line of a trail is its words with a stop, then the grab label, with no key hint", () => {
    expect(thingLine("A to B", LABELS.grab)).toBe("A to B. Drag to lay this trail through another pad.");
  });

  test("Enter on the trail's own pad runs nothing", async () => {
    const { session, runner } = setup(() => ok("words"));
    key(session, "ArrowDown");
    key(session, "Enter");
    key(session, "Enter");
    await settle();
    expect(runner.calls).toHaveLength(0);
    expect(session.state).toBe("held");
  });

  test("Escape backs out one level: held, then picked, then none", () => {
    const { session } = setup(() => null);
    key(session, "ArrowDown");
    key(session, "Enter");
    expect(key(session, "Escape")).toBe(true);
    expect(session.state).toBe("picked");
    expect(session.words).toContain("TactileButton B to board GND");
    expect(key(session, "Escape")).toBe(true);
    expect(session.state).toBe("idle");
    expect(key(session, "Escape")).toBe(false);
  });

  test("a key the drag does not use is not taken", () => {
    const { session } = setup(() => null);
    expect(key(session, "Enter")).toBe(false);
    expect(key(session, "a")).toBe(false);
  });
});

describe("no dry run stays waiting (P1649)", () => {
  // A mouse drag is refused and dropped while its run is out, then a keyboard drag walks pads while the earlier answer arrives late, or never.
  for (const lateAt of [0, 1, 2, 3, 4, "never"]) {
    test(`every pad the keyboard reaches gets its answer, the earlier answer arriving: ${lateAt}`, async () => {
      const { session, runner, clock } = setup((pad) => (pad === "e9" ? null : ok(`Through ${pad}.`)));
      const key = (k: string) => session.key({ key: k });
      pick(session);
      over(session, "e9");
      clock.tick(); // the mouse's run is out
      session.up(...at("e9")); // dropped on the pad: the same run
      key("Escape"); // cancelled while out
      expect(session.state).toBe("idle");
      key("ArrowDown");
      key("Enter");
      const late = () => runner.held[0].settle(refusedRun("No trail runs there."));
      if (lateAt === 0) late();
      for (const [i, arrow] of ["ArrowRight", "ArrowDown", "ArrowDown", "ArrowDown"].entries()) {
        key(arrow);
        clock.tick();
        if (i + 1 === lateAt) late();
        await settle();
        const own = mover.own(session.grab!).includes(session.pad!.name);
        expect(session.verdict).toBe(own ? null : "ok"); // answered at once, whether the old run has settled or not
        expect(session.words).not.toContain("checking");
      }
    });
  }

  test("a run that never settles, then a cancel: the next pad is still heard and answered", async () => {
    const runner = new ScriptedRunner((pad) => (pad === "a" ? null : ok(`Through ${pad}.`)));
    const clock = new FakeClock();
    const runs = new DryRuns(runner, OPERATION, clock, 150);
    const heard: string[] = [];
    runs.ask("a", { through: "a" }, () => heard.push("a"));
    clock.tick(); // the run of "a" is out and never settles
    runs.cancel();
    runs.ask("b", { through: "b" }, () => heard.push("b"));
    clock.tick();
    await settle();
    expect(heard).toEqual(["b"]);
    runner.held[0].settle(ok("late")); // the old run, long after: it tells nobody and frees nothing
    await settle();
    expect(heard).toEqual(["b"]);
  });

  test("an old run that settles after a cancel frees nothing: the newer run out keeps its place", async () => {
    const runner = new ScriptedRunner(() => null);
    const clock = new FakeClock();
    const runs = new DryRuns(runner, OPERATION, clock, 150);
    runs.ask("a", { through: "a" }, () => {});
    clock.tick();
    runs.cancel();
    runs.ask("b", { through: "b" }, () => {});
    clock.tick(); // b is out
    runner.held[0].settle(ok("late")); // a, long after
    await settle();
    runs.ask("c", { through: "c" }, () => {});
    clock.tick();
    await settle();
    expect(runner.calls.map((v) => v.through)).toEqual(["a", "b"]); // c waits for b
    runner.held[1].settle(ok("b"));
    await settle();
    expect(runner.calls.map((v) => v.through)).toEqual(["a", "b", "c"]);
  });
});

describe("a run that throws leaves nothing waiting (P1649)", () => {
  // A guard only: both real runners are async, so a throw at once is not a shipped path.
  test("a runner that throws at once does not stop the next pad's run", async () => {
    const runner = new ScriptedRunner((pad) => ok(`Through ${pad}.`));
    const run = runner.run.bind(runner);
    let bad = true;
    runner.run = (op, values) => {
      if (bad) {
        bad = false;
        throw new Error("the chat is gone");
      }
      return run(op, values);
    };
    const clock = new FakeClock();
    const runs = new DryRuns(runner, OPERATION, clock, 150);
    const heard: string[] = [];
    runs.ask("a", { through: "a" }, () => heard.push("a"));
    clock.tick();
    await settle();
    runs.ask("b", { through: "b" }, () => heard.push("b"));
    clock.tick();
    await settle();
    expect(heard.at(-1)).toBe("b");
  });
});

describe("P1637: what Claude is told after a perfboard drop", () => {
  test("spark's tell after a drop that stands, a refusal's words after a refused one", async () => {
    const told: string[] = [];
    const answers: Record<string, RunResult> = {
      e9: { ok: true, text: "", structured: { op: "edit-layout", status: "ok", data: { tell: "Keep the join through pad e9.", preview: { words: "w", written: false, tag_size: 9, parts: [], joins: [] }, scene: { joins: [] } } } },
      a20: refusedRun("No trail runs there."),
    };
    for (const pad of ["e9", "a20"]) {
      const runner = new ScriptedRunner((p) => answers[p]);
      const session = new DragSession({ read: boardAnswer, mover, snap, runs: new DryRuns(runner, OPERATION, new FakeClock(), 150), base: () => ({}), labels: LABELS, radius: 12, preview: () => {}, told: (w) => told.push(w), render: () => {} });
      pick(session);
      session.up(...at(pad));
      await settle();
    }
    expect(told).toEqual(["Keep the join through pad e9.", "No trail runs there. Pick another pad."]);
  });
});

describe("the rest preview (P1706)", () => {
  const withWords = (words: string): RunResult => ok(words);
  test("the pointer rests REST_MS (250 ms) before a run is asked: the pause is the default and nothing runs before it", () => {
    const delays: number[] = [];
    const clock: Clock = { set: (fn, ms) => (delays.push(ms), fn, 0), clear: () => {} };
    new DryRuns(new ScriptedRunner(), OPERATION, clock).ask("k", {}, () => {});
    expect(REST_MS).toBe(250);
    expect(delays).toEqual([250]);
    const { session, runner } = setup(() => null);
    pick(session);
    over(session, "e9");
    expect(runner.calls).toHaveLength(0); // before the rest timer fires
  });
  test("started is called when the rest timer fires, never before it", () => {
    const clock = new FakeClock();
    const log: string[] = [];
    new DryRuns(new ScriptedRunner(() => null), OPERATION, clock, 250).ask("k", {}, () => {}, () => log.push("started"));
    expect(log).toEqual([]);
    clock.tick();
    expect(log).toEqual(["started"]);
  });
  test("the waiting dot: asking is true when the rest timer fires, false when the answer comes, and false again on leaving the hole", async () => {
    const { session, runner, clock } = setup(() => null);
    pick(session);
    over(session, "e9");
    expect(session.asking).toBe(false); // a mere hover
    clock.tick();
    expect(session.asking).toBe(true);
    runner.held[0].settle(withWords("e9 words"));
    await settle();
    expect(session.asking).toBe(false);
    over(session, "e8");
    clock.tick();
    expect(session.asking).toBe(true);
    over(session, "e7");
    expect(session.asking).toBe(false);
  });
  test("the answer's preview is the rest, and leaving the hole, a refusal or the end clears it", async () => {
    const { session, clock } = setup((pad) => (pad === "e6" ? refusedRun("No.") : ok(`words ${pad}`)));
    pick(session);
    over(session, "e9");
    clock.tick();
    await settle();
    expect(session.rest?.words).toBe("words e9");
    over(session, "e8");
    expect(session.rest).toBeNull(); // clearOver
    clock.tick();
    await settle();
    expect(session.rest?.words).toBe("words e8");
    over(session, "e6");
    clock.tick();
    await settle();
    expect([session.verdict, session.rest]).toEqual(["refused", null]);
    over(session, "e9");
    clock.tick();
    await settle();
    session.cancel();
    expect(session.rest).toBeNull();
  });
  test("two rests in a row: the answer of the first, arriving after the pointer moved on, shows nothing, and the second shows its own", async () => {
    const { session, runner, clock } = setup(() => null);
    pick(session);
    over(session, "e9");
    clock.tick(); // e9 out
    over(session, "e8");
    clock.tick(); // e8 waits
    runner.held[0].settle(withWords("e9 words"));
    await settle();
    expect([session.rest, session.words, session.asking]).toEqual([null, "Through e8, checking", true]);
    runner.held[1].settle(withWords("e8 words"));
    await settle();
    expect(session.rest?.words).toBe("e8 words");
  });
  test("the session's own guard: an answer told late for a hole the pointer left, or after a cancel, is dropped", () => {
    let told: ((r: RunResult) => void) | null = null;
    let began: (() => void) | null = null;
    const runs = { ask: (_k: string, _v: unknown, done: (r: RunResult) => void, started?: () => void) => ((told = done), (began = started ?? null)), supersede: () => {}, cancel: () => {}, cached: () => null } as unknown as DryRuns;
    const session = new DragSession({ read: boardAnswer, mover, snap, runs, base: () => ({}), labels: LABELS, radius: 12, preview: () => {}, render: () => {} });
    pick(session);
    over(session, "e9");
    const [oldTold, oldBegan] = [told!, began!];
    over(session, "e8");
    oldBegan();
    oldTold(withWords("stale"));
    expect([session.rest, session.asking, session.verdict]).toEqual([null, false, "checking"]);
    const [lateTold] = [told!];
    session.cancel();
    lateTold(withWords("after cancel"));
    expect(session.rest).toBeNull();
  });
});
