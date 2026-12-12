import { describe, expect, test } from "bun:test";
import { TAP_PX, wirePick3d, type Target3d } from "../src/pick_3d";

// A fake canvas and a fake picker: the part under a point is the test's own.
function setup(under: (x: number, y: number) => string | null = (x) => (x < 100 ? "LedRed5mm" : null)) {
  const target: Target3d = { onpointerdown: null, onpointerup: null, onpointercancel: null, onpointermove: null, onpointerleave: null, onclick: null };
  const calls: string[] = [];
  wirePick3d(target, under, {
    choose: (id) => void calls.push(`choose ${id}`),
    hover: (id, type) => void calls.push(`hover ${id} ${type}`),
  });
  const ev = (x: number, y: number, id = 1, buttons = 0, type = "mouse") => ({ pointerId: id, pointerType: type, buttons, clientX: x, clientY: y });
  return { target, calls, ev };
}

describe("a tap picks, a turn does not", () => {
  test("a press and a click on a part picks it", () => {
    const t = setup();
    t.target.onpointerdown!(t.ev(10, 10, 1, 1));
    t.target.onpointerup!(t.ev(10, 10));
    t.target.onclick!(t.ev(10, 10));
    expect(t.calls).toEqual(["choose LedRed5mm"]);
  });
  test("a click on no part gives choose(null), which the picker ignores", () => {
    const t = setup();
    t.target.onpointerdown!(t.ev(200, 10, 1, 1));
    t.target.onpointerup!(t.ev(200, 10));
    t.target.onclick!(t.ev(200, 10));
    expect(t.calls).toEqual(["choose null"]);
  });
  test(`a drag of 20 px (a turn) picks nothing; one under ${TAP_PX} px still picks`, () => {
    const t = setup();
    t.target.onpointerdown!(t.ev(10, 10, 1, 1));
    t.target.onpointerup!(t.ev(30, 10));
    t.target.onclick!(t.ev(30, 10));
    expect(t.calls).toEqual([]);
    t.target.onpointerdown!(t.ev(10, 10, 1, 1));
    t.target.onpointerup!(t.ev(12, 10));
    t.target.onclick!(t.ev(12, 10));
    expect(t.calls).toEqual(["choose LedRed5mm"]);
  });
  test("a pinch (two pointers) picks nothing, and the next tap picks again", () => {
    const t = setup();
    t.target.onpointerdown!(t.ev(10, 10, 1, 1, "touch"));
    t.target.onpointerdown!(t.ev(14, 10, 2, 1, "touch"));
    t.target.onpointerup!(t.ev(14, 10, 2, 0, "touch"));
    t.target.onpointerup!(t.ev(10, 10, 1, 0, "touch"));
    t.target.onclick!(t.ev(10, 10));
    expect(t.calls).toEqual([]);
    t.target.onpointerdown!(t.ev(10, 10, 1, 1, "touch"));
    t.target.onpointerup!(t.ev(10, 10, 1, 0, "touch"));
    t.target.onclick!(t.ev(10, 10));
    expect(t.calls).toEqual(["choose LedRed5mm"]);
  });
  test("a lost pointerup does not block the next tap", () => {
    const t = setup();
    t.target.onpointerdown!({ ...t.ev(10, 10, 7, 1, "touch"), isPrimary: true } as never); // its pointerup never comes
    t.target.onpointerdown!({ ...t.ev(50, 10, 1, 1, "touch"), isPrimary: true } as never);
    t.target.onpointerup!(t.ev(50, 10, 1, 0, "touch"));
    t.target.onclick!(t.ev(50, 10));
    expect(t.calls).toEqual(["choose LedRed5mm"]);
  });
  test("a cancelled pointer leaves no stale id: the next one-pointer tap picks", () => {
    const t = setup();
    t.target.onpointerdown!(t.ev(10, 10, 1, 1, "touch"));
    t.target.onpointercancel!(t.ev(10, 10, 1, 0, "touch"));
    t.target.onpointerdown!(t.ev(10, 10, 2, 1, "touch"));
    t.target.onpointerup!(t.ev(10, 10, 2, 0, "touch"));
    t.target.onclick!(t.ev(10, 10));
    expect(t.calls).toEqual(["choose LedRed5mm"]);
  });
});

describe("the hover", () => {
  test("two moves over the same part make one hover, with the pointer's type", () => {
    const t = setup();
    t.target.onpointermove!(t.ev(10, 10, 1, 0, "pen"));
    t.target.onpointermove!(t.ev(12, 10, 1, 0, "pen"));
    expect(t.calls).toEqual(["hover LedRed5mm pen"]);
    t.target.onpointermove!(t.ev(200, 10));
    expect(t.calls).toEqual(["hover LedRed5mm pen", "hover null mouse"]);
  });
  test("a move with a button held (a turn) makes no hover", () => {
    const t = setup();
    t.target.onpointermove!(t.ev(10, 10, 1, 1));
    expect(t.calls).toEqual([]);
  });
  test("a leave clears, and the same part hovers again after it", () => {
    const t = setup();
    t.target.onpointermove!(t.ev(10, 10));
    t.target.onpointerleave!(t.ev(10, 10));
    t.target.onpointermove!(t.ev(10, 10));
    expect(t.calls).toEqual(["hover LedRed5mm mouse", "hover null mouse", "hover LedRed5mm mouse"]);
  });
});
