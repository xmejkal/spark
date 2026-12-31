import { describe, expect, test } from "bun:test";
import { PlaceSnap } from "../src/drag";
import { TrailMover } from "../src/trail_mover";
import { pads, scene, subjects } from "./perfboard_fixture";

const snap = new PlaceSnap(pads);
const mover = new TrailMover(scene.joins ?? [], snap, subjects);
const at = (name: string) => snap.get(name)!.at;

describe("PlaceSnap", () => {
  test("reads the pitch from the pads", () => {
    expect(snap.pitch).toBeCloseTo(9.6, 1);
  });
  test("snaps within half a pitch and misses beyond it", () => {
    const [x, y] = at("e9");
    expect(snap.nearest(x + 4.5, y)?.name).toBe("e9");
    expect(snap.nearest(x + 4.9, y + 4.9)).toBeNull();
  });
  test("steps one pad or five along the picture's x, which the back face mirrors", () => {
    const e9 = snap.get("e9")!;
    expect(snap.step(e9, 1, 0, 1).name).toBe("e8"); // columns run right to left on the back
    expect(snap.step(e9, 1, 0, 5).name).toBe("e4");
    expect(snap.step(e9, 0, 1, 1).name).toBe("f9");
  });
  test("stays where it is when no pad lies there", () => {
    const a1 = snap.get("a1")!;
    expect(snap.step(a1, 0, -1, 1)).toBe(a1);
  });
});

describe("TrailMover", () => {
  test("the trails are the picture's g.trail groups, one for each trail join", () => {
    expect(mover.all().map((t) => t.step)).toEqual([6, 7, 8, 9, 10]);
    expect(mover.label(mover.all()[2])).toBe("TactileButton A to board D3");
  });
  test("a join with no g.trail (a jumper) is never grabbed", () => {
    const jumper = { kind: "jumper", holes: ["a12", "a11"], ends: ["X", "Y"], step: 99 };
    const withJumper = new TrailMover([...(scene.joins ?? []), jumper], snap, subjects);
    expect(withJumper.all().map((t) => t.step)).not.toContain(99);
    const [x, y] = at("a11");
    expect(withJumper.grabAt(x, y - 0.1, 3)?.step).not.toBe(99);
  });
  test("grabs the trail whose segment is within r, and nothing farther", () => {
    const [x, y] = at("b11"); // on trail 8 (a12 a11 b11 c11 d11 d10)
    expect(mover.grabAt(x + 5, y, 6)?.step).toBe(8);
    expect(mover.grabAt(x, y + 200, 24)).toBeNull();
  });
  test("a trail the step has not drawn yet is not there to grab or to walk to", () => {
    const early = new TrailMover(scene.joins ?? [], snap, subjects, (step) => step <= 7);
    expect(early.all().map((t) => t.step)).toEqual([6, 7]);
    const [x, y] = at("b11"); // trail 8's
    expect(early.grabAt(x, y, 6)).toBeNull();
  });
  test("an end pad grabs the trail", () => {
    const [x, y] = at("a12");
    expect(mover.grabAt(x, y, 6)?.step).toBe(8);
  });
  test("the call's values are the trail's ends and the through pad", () => {
    const t = mover.all()[2];
    expect(mover.values(t, "e9")).toEqual({ join: ["TactileButton A", "board D3"], through: "e9" });
  });
  test("it owns its holes, starts on the middle one and anchors at its two ends", () => {
    const t = mover.all()[2];
    expect(mover.own(t)).toEqual(["a12", "a11", "b11", "c11", "d11", "d10"]);
    expect(mover.start(t)).toBe("c11");
    expect(mover.anchors(t)).toEqual([at("a12"), at("d10")]);
  });
  test("an arrow key goes a pitch on the even grid, never to the nearest pad that way", () => {
    const snap = new PlaceSnap(pads), mover = new TrailMover(scene.joins!, snap, subjects), [trail] = mover.all();
    for (const pad of snap.places) for (const [dx, dy] of [[1, 0], [0, 1], [-1, 0], [0, -1]]) expect(mover.step?.(trail, pad, dx, dy, 1)).toBe(snap.step(pad, dx, dy, 1));
  });
  test("the faint path is the answer's own trail, by its ends", () => {
    const t = mover.all()[2];
    const envelope = { data: { scene: { joins: [{ kind: "bare-wire", ends: t.ends, holes: ["a12", "a11", "e9"], step: 8 }] } } };
    expect(mover.after(t, envelope)).toEqual([at("a12"), at("a11"), at("e9")]);
    expect(mover.after(t, { data: { scene: { joins: [] } } })).toBeNull();
  });
});
