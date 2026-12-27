import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { FakeContextSink } from "../src/context_sink";
import { inRadiogroup, RING, type Ring, type RingState, svgRing, tellPick, wirePicker } from "../src/picker";
import { sceneOf } from "../src/scene";
import { movesWith, partsAt } from "../src/screen";

const scene = sceneOf(
  JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light-xiao.scene.json"), "utf8")),
);

// Plain objects stand in for the picture's groups, as walk.test.ts does: the picker reads their dataset, sets attributes and takes the focus.
class FakeEl {
  attrs: Record<string, string> = {};
  style = { display: "" };
  ringState: RingState = null;
  constructor(
    public dataset: { part?: string; pin?: string },
    private focused: { on: FakeEl | null },
    public hiddenFace = false,
  ) {}
  setAttribute(name: string, value: string): void {
    this.attrs[name] = value;
  }
  closest(selector: string): unknown {
    if (selector === '[aria-hidden="true"]') return this.hiddenFace ? {} : null;
    if (selector === "g[data-part]") return this;
    return null;
  }
  focus(): void {
    this.focused.on = this;
  }
}

function setup(parts = ["board", "TactileButton", "LedRed5mm", "R1"], hiddenFace: string[] = [], held: () => boolean = () => false) {
  const focused = { on: null as FakeEl | null };
  const els = new Map(parts.map((id) => [id, new FakeEl({ part: id }, focused, hiddenFace.includes(id))]));
  const pins = [new FakeEl({ part: "R1", pin: "1" }, focused)]; // a pin dot of the picture: never a radio
  const handlers: Record<string, (e: any) => void> = {};
  const svg = {
    attrs: {} as Record<string, string>,
    setAttribute(name: string, value: string) {
      this.attrs[name] = value;
    },
    addEventListener(type: string, fn: (e: any) => void) {
      handlers[type] = fn;
    },
    querySelectorAll: () => [...els.values(), ...pins],
  };
  let step = 9;
  const told: (string | null)[] = [];
  const hovers: (string | null)[] = [];
  const rings = new Map<FakeEl, Ring>();
  const picker = wirePicker(svg, () => partsAt(scene, step), { // as screen.ts wires it
    held,
    dots: (id) => movesWith(scene, id),
    changed: (words) => told.push(words),
    hovered: (words) => hovers.push(words),
    ring: (g) => {
      const ring = { set: (s: RingState) => void ((g as FakeEl).ringState = s) };
      rings.set(g as FakeEl, ring);
      return ring;
    },
  });
  const key = (target: FakeEl, k: string) => {
    const e = { target, key: k, prevented: false, preventDefault() { this.prevented = true; } };
    handlers.keydown(e);
    return e;
  };
  return {
    els, pins, svg, picker, told, hovers, focused, key, handlers,
    click: (target: FakeEl) => handlers.click({ target }),
    hover: (target: FakeEl | null, pointerType = "mouse") => handlers.pointerover({ target, pointerType }),
    at: (n: number) => {
      step = n;
      picker.refresh();
    },
  };
}
const words = (id: string) => scene.parts!.find((p) => p.id === id)!.words!;

describe("a drag that holds a part", () => {
  test("P1637: the arrows are the drag's while it holds a part, and the pick stays", () => {
    let held = false;
    const t = setup(undefined, [], () => held);
    t.click(t.els.get("R1")!);
    held = true;
    const e = t.key(t.els.get("R1")!, "ArrowLeft");
    expect(e.prevented).toBe(false);
    expect(t.told.at(-1)).toBe(words("R1"));
    held = false;
    expect(t.key(t.els.get("R1")!, "ArrowLeft").prevented).toBe(true);
  });
});

describe("a pin dot of a part that only moves with another (P1646)", () => {
  test("a mouse over R1's pin dot shows R1's words, which say why it has no grab; over another part's pin dot it shows none", () => {
    const t = setup();
    t.hover(t.pins[0]);
    expect(t.hovers).toEqual([words("R1")]);
    const other = new FakeEl({ part: "LedRed5mm", pin: "A" }, t.focused);
    t.hover(other);
    expect(t.hovers).toEqual([words("R1"), null]);
  });
});

describe("the parts become one radiogroup", () => {
  test("the picture is a radiogroup named Pick a part, and each part body a radio with its words as its name", () => {
    const t = setup();
    expect(t.svg.attrs).toEqual({ role: "radiogroup", "aria-label": "Pick a part" });
    for (const [id, el] of t.els) expect([el.attrs.role, el.attrs["aria-label"], el.attrs["aria-checked"]]).toEqual(["radio", words(id), "false"]);
  });
  test("a picture with no part to pick is no radiogroup", () => {
    expect(setup([]).svg.attrs).toEqual({});
  });
  test("a pin dot is no radio", () => {
    expect(setup().pins[0].attrs.role).toBeUndefined();
  });
  test("one tab stop: the first part before any pick, then the picked one", () => {
    const t = setup();
    expect([...t.els.values()].map((e) => e.attrs.tabindex)).toEqual(["0", "-1", "-1", "-1"]);
    t.click(t.els.get("LedRed5mm")!);
    expect([...t.els.values()].map((e) => e.attrs.tabindex)).toEqual(["-1", "-1", "0", "-1"]);
  });
  test("a part the step does not show takes no tab stop: step 1 shows only the board", () => {
    const t = setup();
    t.at(1);
    expect([...t.els.values()].map((e) => e.attrs.tabindex)).toEqual(["0", "-1", "-1", "-1"]);
  });
  test("a part in a face hidden from a screen reader takes no focus and is skipped by the arrows", () => {
    const t = setup(undefined, ["board"]);
    expect([...t.els.values()].map((e) => e.attrs.tabindex)).toEqual(["-1", "0", "-1", "-1"]);
    t.key(t.els.get("R1")!, "ArrowRight");
    expect(t.picker.pick.picked).toBe("TactileButton");
  });
});

describe("picking", () => {
  test("a click picks the part: it is checked, ringed, focused and told once", () => {
    const t = setup();
    t.click(t.els.get("LedRed5mm")!);
    expect(t.picker.pick.picked).toBe("LedRed5mm");
    expect(t.els.get("LedRed5mm")!.attrs["aria-checked"]).toBe("true");
    expect(t.els.get("LedRed5mm")!.ringState).toBe("picked");
    expect(t.els.get("board")!.ringState).toBeNull();
    expect(t.focused.on).toBe(t.els.get("LedRed5mm"));
    expect(t.told).toEqual([words("LedRed5mm")]);
  });
  test("a second click on the picked part keeps it picked and tells nothing more", () => {
    const t = setup();
    t.click(t.els.get("LedRed5mm")!);
    t.click(t.els.get("LedRed5mm")!);
    expect(t.picker.pick.picked).toBe("LedRed5mm");
    expect(t.told).toHaveLength(1);
  });
  test("a click on something that is no part picks nothing", () => {
    const t = setup();
    t.click(t.pins[0]);
    t.handlers.click({ target: { closest: () => null } });
    expect(t.picker.pick.picked).toBeNull();
    expect(t.told).toEqual([]);
  });
  test("Space and Enter pick the focused part, and the keys are not left to the page", () => {
    for (const k of [" ", "Enter"]) {
      const t = setup();
      const e = t.key(t.els.get("R1")!, k);
      expect([t.picker.pick.picked, e.prevented, t.told]).toEqual(["R1", true, [words("R1")]]);
    }
  });
  test("a part that step n does not show cannot be picked", () => {
    const t = setup();
    t.at(2);
    t.click(t.els.get("R1")!);
    expect(t.picker.pick.picked).toBeNull();
  });
});

describe("the arrows", () => {
  test("Right and Down move to the next part and pick it, Left and Up to the previous, round the ends", () => {
    const t = setup();
    t.click(t.els.get("board")!);
    const walk = ["ArrowRight", "ArrowDown", "ArrowLeft", "ArrowUp", "ArrowUp"].map((k) => {
      const from = t.focused.on!;
      const e = t.key(from, k);
      return [t.picker.pick.picked, e.prevented];
    });
    expect(walk).toEqual([["TactileButton", true], ["LedRed5mm", true], ["TactileButton", true], ["board", true], ["R1", true]]);
    expect(t.focused.on).toBe(t.els.get("R1"));
  });
  test("each arrow tells once; an arrow that lands on the same part tells nothing", () => {
    const t = setup(["board"]);
    t.click(t.els.get("board")!);
    t.key(t.els.get("board")!, "ArrowRight");
    expect(t.told).toEqual([words("board")]);
  });
  test("with no pick, the first arrow goes on from the focused part, the first one", () => {
    const t = setup();
    t.key(t.els.get("board")!, "ArrowRight");
    expect(t.picker.pick.picked).toBe("TactileButton");
  });
  test("a key that is none of these is left alone", () => {
    const t = setup();
    expect(t.key(t.els.get("board")!, "a").prevented).toBe(false);
    expect(t.picker.pick.picked).toBeNull();
  });
  test("a key from inside the radiogroup is known by its target, so Back and Next leave it alone", () => {
    const inside = { closest: (s: string) => (s === '[role="radiogroup"]' ? {} : null) };
    const outside = { closest: () => null };
    expect([inRadiogroup(inside), inRadiogroup(outside), inRadiogroup(null), inRadiogroup({})]).toEqual([true, false, false, false]);
  });
});

describe("the ring and the pointer", () => {
  test("the pointer rings the part under it thinly, and takes the ring off at once when it leaves", () => {
    const t = setup();
    t.hover(t.els.get("R1")!);
    expect(t.els.get("R1")!.ringState).toBe("hover");
    t.hover(t.els.get("board")!);
    expect([t.els.get("R1")!.ringState, t.els.get("board")!.ringState]).toEqual([null, "hover"]);
    t.handlers.pointerleave({});
    expect(t.els.get("board")!.ringState).toBeNull();
  });
  test("the pointer's ring never replaces the pick's", () => {
    const t = setup();
    t.click(t.els.get("R1")!);
    t.hover(t.els.get("R1")!);
    t.hover(t.els.get("board")!);
    t.handlers.pointerleave({});
    expect(t.els.get("R1")!.ringState).toBe("picked");
  });
  test("the ring is a 3 px #0F766E stroke on a wider white casing, and the pointer's is 1.5 px", () => {
    expect([RING.colour, RING.picked, RING.hover, RING.casing]).toEqual(["#0F766E", 3, 1.5, "#FFFFFF"]);
    expect(RING.casingWidth).toBe(RING.picked + 2 * 3); // 3 px of white on each side of the ring
  });
});

describe("the words under the pointer (P1460)", () => {
  test("a mouse over a part gives its words, off a part gives null, and leaving gives null; no pick is made", () => {
    const t = setup();
    t.hover(t.els.get("R1")!);
    t.hover(t.els.get("board")!);
    t.hover(null);
    t.hover(t.els.get("R1")!);
    t.handlers.pointerleave({});
    expect(t.hovers).toEqual([words("R1"), words("board"), null, words("R1"), null]);
    expect(t.told).toEqual([]);
    expect(t.picker.pick.picked).toBeNull();
  });
  test("a pen counts as a pointer, a touch does not", () => {
    const t = setup();
    t.hover(t.els.get("R1")!, "pen");
    t.hover(t.els.get("board")!, "touch");
    expect(t.hovers).toEqual([words("R1")]);
  });
  test("the picked part gives null, so no old line stays when the pointer moves onto it", () => {
    const t = setup();
    t.click(t.els.get("R1")!);
    t.hover(t.els.get("board")!);
    t.hover(t.els.get("R1")!);
    expect(t.hovers).toEqual([words("board"), null]);
  });
  test("a part the step refuses gives null", () => {
    const t = setup();
    t.at(1); // step 1 shows only the board
    t.hover(t.els.get("board")!);
    t.hover(t.els.get("R1")!);
    expect(t.hovers).toEqual([words("board"), null]);
  });
  test("a hover never calls the sink or changes the pick", () => {
    const t = setup();
    t.hover(t.els.get("R1")!);
    expect(t.told).toEqual([]);
  });
});

describe("a step that hides the pick", () => {
  test("Back clears the pick, the ring and the check, and tells that nothing is picked", () => {
    const t = setup();
    t.click(t.els.get("R1")!);
    t.at(3);
    expect(t.picker.pick.picked).toBeNull();
    expect(t.els.get("R1")!.ringState).toBeNull();
    expect(t.els.get("R1")!.attrs["aria-checked"]).toBe("false");
    expect(t.told).toEqual([words("R1"), null]);
  });
  test("a step that still shows the pick keeps it and tells nothing", () => {
    const t = setup();
    t.click(t.els.get("board")!);
    t.at(5);
    expect(t.picker.pick.picked).toBe("board");
    expect(t.told).toHaveLength(1);
  });
});

describe("what Claude is told (P1483)", () => {
  test("a pick calls the sink once with its line, a hover or a second click does not, and Back that clears it sends an empty one", () => {
    const t = setup();
    // the same glue as screen.ts: the picker's changed() goes to tellPick
    const sink = new FakeContextSink();
    const forward = () => t.told.splice(0).forEach((w) => tellPick(sink, "Picked", w));
    t.click(t.els.get("LedRed5mm")!);
    t.click(t.els.get("LedRed5mm")!);
    t.hover(t.els.get("R1")!);
    forward();
    expect(sink.told).toEqual(["Picked: " + words("LedRed5mm")]);
    t.at(2);
    forward();
    expect(sink.told).toEqual(["Picked: " + words("LedRed5mm"), ""]);
  });
});

// P1665: a part's label stands outside its group (text.label, rect.label with data-part), so it stays upright; a click on it picks the part (a label takes no focus, so no key reaches it).
describe("a part's label (P1665)", () => {
  const label = (id: string, focused: { on: FakeEl | null }) => {
    const el = new FakeEl({ part: id }, focused);
    el.closest = (selector: string) => (selector === ".label[data-part]" ? el : null);
    return el;
  };
  test("a click on a label picks its part, as a click on the part does", () => {
    const t = setup();
    t.click(label("LedRed5mm", t.focused));
    expect(t.picker.pick.picked).toBe("LedRed5mm");
    expect(t.els.get("LedRed5mm")!.ringState).toBe("picked");
    expect(t.focused.on).toBe(t.els.get("LedRed5mm"));
    expect(t.told).toEqual([words("LedRed5mm")]);
  });
  test("a label is no radio and no tab stop: the part's body is the one", () => {
    const t = setup();
    expect(label("R1", t.focused).attrs.role).toBeUndefined();
    expect(t.els.get("R1")!.attrs.role).toBe("radio");
  });
  test("the pointer over a label rings its part thinly", () => {
    const t = setup();
    t.hover(label("R1", t.focused));
    expect(t.els.get("R1")!.ringState).toBe("hover");
  });
});

describe("the pick and the hover by id (the 3D view's, P1953)", () => {
  test("choose picks as a click does, and a part the step hides changes nothing", () => {
    const t = setup();
    t.picker.choose("LedRed5mm");
    expect(t.picker.pick.picked).toBe("LedRed5mm");
    expect(t.told).toEqual([words("LedRed5mm")]);
    t.at(1); // the step that hides the LED clears the pick
    t.picker.choose("LedRed5mm");
    expect(t.picker.pick.picked).toBeNull();
    expect(t.told.at(-1)).toBeNull();
    const before = t.told.length;
    t.picker.choose(null);
    expect(t.told.length).toBe(before);
  });
  test("hover gives a mouse or a pen the words, a touch none, and null clears", () => {
    const t = setup();
    t.picker.hover("R1", "mouse");
    t.picker.hover("R1", "touch");
    t.picker.hover("LedRed5mm", "pen");
    t.picker.hover(null, "mouse");
    expect(t.hovers).toEqual([words("R1"), words("LedRed5mm"), null]);
    expect(t.els.get("R1")!.ringState).toBeNull();
  });
});

describe("the real ring on a group that is not drawn", () => {
  test("an empty box, or none, makes no ring and no throw; the next set looks again", () => {
    let looks = 0;
    const empty = { getBBox: () => (looks++, { x: 0, y: 0, width: 0, height: 0 }) };
    const none = { getBBox: () => { throw new Error("no box"); } };
    for (const g of [empty, none]) {
      const ring = svgRing(g as any);
      ring.set("picked");
      ring.set("hover");
    }
    expect(looks).toBe(2);
  });
});

test("screen.ts gives the picker the pin dots that say why they do not move (P1646)", () => {
  // The hooks above repeat the page's own wiring, so this reads the page's: without it, a dot with no grab would have no hover.
  const source = readFileSync(join(import.meta.dir, "..", "src", "screen.ts"), "utf8");
  expect(source).toMatch(/wirePicker\(mounted\.svg,[^]*?\n {4}dots: \(id\) => movesWith\(scene, id\),[^]*?\n {2}\}\);/);
});
