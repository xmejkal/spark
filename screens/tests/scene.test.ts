import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { readScene, sceneOf, SceneError } from "../src/scene";

const schema = JSON.parse(readFileSync(join(import.meta.dir, "..", "schema", "scene-1.json"), "utf8"));

const answer = (name: string): any =>
  JSON.parse(readFileSync(join(import.meta.dir, "fixtures", `${name}.scene.json`), "utf8"));

describe("the scene of button-light-xiao", () => {
  const scene = sceneOf(answer("button-light-xiao"));
  test("schema 1 on a breadboard", () => {
    expect(scene.schema).toBe(1);
    // P1892: the half board stands for pololu-4000 (was record null, thickness_mm null)
    const { relief, ...surface } = scene.surface; // P2037 PR 7a-2: the relief has its own test below
    expect(relief).not.toBeNull();
    expect(surface).toEqual({ id: "breadboard", kind: "breadboard", record: "pololu-4000", thickness_mm: 8.3, title: "Breadboard", outline: [10.05, 3.643, 310.299, 200.315] });
  });
  test("a scene with no title reads as null, and a title that is not a string is refused", () => {
    const d = answer("button-light-xiao").data;
    const { title, ...bare } = d.surface;
    expect(title).toBe("Breadboard");
    expect(readScene({ ...d, surface: bare }).surface.title).toBeNull();
    expect(() => readScene({ ...d, surface: { ...bare, title: 3 } })).toThrow("surface");
  });
  test("each part with its step, the board first", () => {
    expect(scene.parts?.map((p) => [p.id, p.step])).toEqual([
      ["board", 1], ["TactileButton", 2], ["LedRed5mm", 3], ["R1", 4],
    ]);
  });
  test("each pin with the step that puts it in: R1's two legs go in together, at 4", () => {
    const r1 = scene.parts?.find((p) => p.id === "R1");
    expect(r1?.pins.map((q) => [q.pin, q.step])).toEqual([["1", 4], ["2", 4]]);
  });
  test("P1549: a step's spotlight is read as it is, step 1 has none, and a malformed one is refused", () => {
    expect(scene.steps[0].spotlight).toBeUndefined();
    expect(scene.steps[4].spotlight?.holes.length).toBe(2);
    for (const bad of [{ holes: "a", parts: [] }, { holes: [], parts: [1] }, { holes: [] }, null, []]) {
      const mal = answer("button-light-xiao");
      mal.data.steps[2].spotlight = bad;
      expect(() => sceneOf(mal)).toThrow(SceneError);
    }
  });
  test("P1267: a step's holes are read as they are (the words end with them), null is allowed, and a number is refused", () => {
    expect(scene.steps[0].holes).toBe("b3 to b9, f3 to f9");
    expect(scene.steps[0].words.endsWith(` Holes: ${scene.steps[0].holes}.`)).toBe(true);
    const none = answer("button-light-xiao");
    none.data.steps[1].holes = null;
    expect(sceneOf(none).steps[1].holes).toBeNull();
    const bad = answer("button-light-xiao");
    bad.data.steps[1].holes = 7;
    expect(() => sceneOf(bad)).toThrow(SceneError);
  });
  test("a pin step that is text is refused", () => {
    const bad = answer("button-light-xiao");
    bad.data.parts[3].pins[0].step = "4";
    expect(() => sceneOf(bad)).toThrow(SceneError);
  });
  test("every step from 1 with spark's words", () => {
    expect(scene.steps.map((s) => s.number)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9]);
    expect(scene.steps[0].words).toBe("Put the board in the breadboard, each pin in its own row. Holes: b3 to b9, f3 to f9.");
  });
  test("each join with its step", () => {
    expect(scene.joins?.map((j) => j.step)).toEqual([5, 6, 7, 8, 9]);
  });
  test("the picture and its view box", () => {
    expect(scene.view_box).toEqual([-9.15, -15.557, 348.699, 267.515]); // P2039: was 324.867 high, with pill 7 below the board. P2029: was [-17.2, -15.557, 356.75, 257.915] (P1892; [-17.2, -26.1, 360, 280] before the record's body), before the wires went inside the body
    expect(scene.svg?.startsWith("<svg ")).toBe(true);
  });
});

describe("the scene of button-light", () => {
  const scene = sceneOf(answer("button-light"));
  test("its own view box and steps", () => {
    expect(scene.view_box).toEqual([-12.4, -31.6, 672, 274.6]);
    expect(scene.steps.length).toBe(9);
    expect(scene.parts?.length).toBe(4);
  });
});

describe("the SVG's keys match the scene", () => {
  for (const name of ["button-light-xiao", "button-light"]) {
    test(name, () => {
      const scene = sceneOf(answer(name));
      const svg = scene.svg as string;
      const parts = [...svg.matchAll(/<g [^>]*class="part"[^>]*data-part="([^"]+)"/g)].map((m) => m[1]);
      const joins = [...svg.matchAll(/<g [^>]*data-step="(\d+)"/g)].map((m) => Number(m[1]));
      expect(parts).toEqual(scene.parts!.map((p) => p.id));
      expect(joins).toEqual(scene.joins!.map((j) => j.step));
    });
  }
});

describe("the board's thickness (P1891)", () => {
  const data = (): any => answer("button-light-xiao").data;
  const withThickness = (t: unknown) => readScene({ ...data(), surface: { ...data().surface, thickness_mm: t } });
  test("the fixture says 8.3, and a copy that says null reads as null", () => {
    // P1892: the fixture said null until the half board stood for its record
    expect(readScene(data()).surface.thickness_mm).toBe(8.3);
    expect(withThickness(null).surface.thickness_mm).toBeNull();
  });
  test("a scene with no key reads as null", () => {
    const { thickness_mm, ...surface } = data().surface;
    expect(readScene({ ...data(), surface }).surface.thickness_mm).toBeNull();
  });
  test("a number above 0 is read", () => {
    expect(withThickness(2.5).surface.thickness_mm).toBe(2.5);
  });
  test("0, a negative and a text are refused", () => {
    for (const t of [0, -1, "8"]) expect(() => withThickness(t)).toThrow(SceneError);
  });
});

describe("the board's relief (P2037 PR 7a-2)", () => {
  const data = (): any => answer("button-light-xiao").data;
  const withRelief = (relief: unknown) => readScene({ ...data(), surface: { ...data().surface, relief } }).surface.relief;
  test("the fixture's holds the record's sizes and all 400 holes, and a scene with no key reads as null", () => {
    const { holes: { at, ...holes }, channel, corner_radius_mm } = readScene(data()).surface.relief!;
    expect([at.length, holes, channel, corner_radius_mm]).toEqual([400, { mouth_mm: 2.1, inside_mm: 0.93, funnel_mm: 0.96, depth_mm: 3 }, { y: 103.8, width_mm: 2.2, mouth_mm: 3.2, depth_mm: 3 }, 0]);
    expect(withRelief(undefined)).toBeNull();
    expect(withRelief(null)).toBeNull();
  });
  test("a size that is missing, 0, negative or a text, a hole of one number and words that are no text are refused; a corner, a funnel of 0 and no words are read", () => {
    const { relief } = data().surface;
    const hole = (holes: object) => ({ ...relief, holes: { ...relief.holes, ...holes } });
    const channel = (values: object) => ({ ...relief, channel: { ...relief.channel, ...values } });
    for (const wrong of ["x", {}, { ...relief, channel: null }, { ...relief, holes: null }, channel({ y: null }), channel({ width_mm: 0 }), channel({ depth_mm: -1 }), channel({ mouth_mm: "3" }), hole({ mouth_mm: 0 }), hole({ inside_mm: null }),
      hole({ depth_mm: 0 }), hole({ funnel_mm: -1 }), hole({ at: null }), hole({ at: [[1]] }), hole({ at: [["1", 2]] }), { ...relief, table: null }, { ...relief, table: [0, 0, 0, 1] }, { ...relief, corner_radius_mm: -1 }, { ...relief, words: 3 }]) expect(() => withRelief(wrong)).toThrow(SceneError);
    expect(withRelief({ ...hole({ funnel_mm: 0 }), corner_radius_mm: 2, words: null })).toMatchObject({ corner_radius_mm: 2, words: null });
  });
});

describe("the board's outline (P1892)", () => {
  const data = (): any => answer("button-light-xiao").data;
  const withOutline = (o: unknown) => readScene({ ...data(), surface: { ...data().surface, outline: o } });
  test("the fixture's is the body in px, and a scene with no key reads as null", () => {
    expect(readScene(data()).surface.outline).toEqual([10.05, 3.643, 310.299, 200.315]);
    const { outline, ...surface } = data().surface;
    expect(readScene({ ...data(), surface }).surface.outline).toBeNull();
    expect(withOutline(null).surface.outline).toBeNull();
  });
  test("no width, three numbers and a text are refused", () => {
    for (const o of [[0, 0, 0, 10], [0, 0, 10, 0], [1, 2, 3], "x"]) expect(() => withOutline(o)).toThrow(SceneError);
  });
});

describe("a family's sizes and conventions (P1893)", () => {
  const data = (): any => answer("button-light-xiao").data;
  const led = (scene: any) => scene.parts.find((part: any) => part.id === "LedRed5mm");
  const withSizes = (sizes: unknown) =>
    readScene({ ...data(), parts: data().parts.map((part: any) => (part.id === "LedRed5mm" ? { ...part, family: { ...part.family, sizes } } : part)) });
  test("the fixture's LED reads its height, 8.6, and its flat's place, 2.5", () => {
    const scene = readScene(data());
    expect(led(scene).family.sizes.height_mm).toBe(8.6);
    expect(led(scene).family.conventions.flat_from_center_mm).toBe(2.5);
  });
  test("a size of null and a list of numbers read; a family with no sizes reads as before", () => {
    expect(led(withSizes({ height_mm: null })).family.sizes.height_mm).toBeNull();
    expect(led(withSizes({ x_mm: [1, 2] })).family.sizes.x_mm).toEqual([1, 2]);
    expect(led(withSizes(undefined)).family.sizes).toBeUndefined();
  });
  test("a size in words, a list with a word and sizes that are no object are refused", () => {
    for (const sizes of [{ height_mm: "8.6" }, { x_mm: [1, "2"] }, [8.6], 8.6]) expect(() => withSizes(sizes)).toThrow(SceneError);
  });
  test("a convention of null is refused", () => {
    const parts = data().parts.map((part: any) => (part.id === "LedRed5mm" ? { ...part, family: { ...part.family, conventions: { x_mm: null } } } : part));
    expect(() => readScene({ ...data(), parts })).toThrow(SceneError);
  });
});

describe("each part's body, a resistor's bands and the flat notes (P2037)", () => {
  const data = (): any => answer("button-light-xiao").data;
  const part = (scene: any, id: string) => scene.parts.find((one: any) => one.id === id);
  const withPart = (id: string, change: Record<string, unknown>) =>
    readScene({ ...data(), parts: data().parts.map((one: any) => (one.id === id ? { ...one, ...change } : one)) });
  test("the fixture's parts carry the core's body, and the resistor its band names", () => {
    const scene = readScene(data());
    expect(part(scene, "LedRed5mm").body).toEqual({ made_by: "family", declines: [] });
    expect(part(scene, "board").body).toEqual({ made_by: null, declines: [{ maker: "family", reason: "the part names no family", missing: [] }] });
    expect(part(scene, "R1").family.bands).toEqual(["orange", "orange", "brown", "gold"]);
    expect(scene.body_notes).toEqual([]);
  });
  test("a scene with no notes key reads null, and a part with no body has none", () => {
    const { body_notes, ...bare } = data();
    expect(readScene(bare).body_notes).toBeNull();
    expect(part(withPart("board", { body: undefined }), "board").body).toBeUndefined();
  });
  test("a made_by that is neither text nor null, and declines that do not fit, are refused", () => {
    for (const body of [{ made_by: 1, declines: [] }, { declines: [] }, { made_by: null }, { made_by: null, declines: [{ maker: "family", reason: "x" }] }]) {
      expect(() => withPart("board", { body })).toThrow(SceneError);
    }
  });
  test("the flat note reads as the core's words, null with no key", () => {
    expect(readScene(data()).flat_note).toBe("Flat on this screen, as its model is not shown: {parts}.");
    const { flat_note, ...bare } = data();
    expect(readScene(bare).flat_note).toBeNull();
  });
  test("band names that are not text are refused", () => {
    const family = { ...part(readScene(data()), "R1").family, bands: ["orange", 1] };
    expect(() => withPart("R1", { family })).toThrow(SceneError);
  });
  test("notes that are not a list of words and parts are refused", () => {
    for (const body_notes of ["Flat", [{ words: "Flat: {parts}." }], [{ words: 1, parts: [] }], [{ words: "x", parts: [1] }]]) {
      expect(() => readScene({ ...data(), body_notes })).toThrow(SceneError);
    }
  });
});

describe("what the reader refuses", () => {
  const data = (): any => answer("button-light-xiao").data;
  test("an unknown schema, with its number", () => {
    expect(() => readScene({ ...data(), schema: 2 })).toThrow(SceneError);
    expect(() => readScene({ ...data(), schema: 2 })).toThrow("schema 2");
  });
  test("a scene with no schema", () => {
    const { schema, ...rest } = data();
    expect(() => readScene(rest)).toThrow("schema undefined");
  });
  test("not an object", () => {
    expect(() => readScene("<svg/>")).toThrow(SceneError);
    expect(() => readScene(null)).toThrow(SceneError);
  });
  test("steps that are not a list", () => {
    expect(() => readScene({ ...data(), steps: null })).toThrow("steps");
  });
  test("a part with no id", () => {
    const d = data();
    d.parts[0] = { ...d.parts[0], id: 7 };
    expect(() => readScene(d)).toThrow("parts");
  });
  test("an answer of another operation", () => {
    expect(() => sceneOf({ ...answer("button-light-xiao"), op: "show-flow" })).toThrow("show-flow");
  });
});

describe("what the reader keeps", () => {
  test("a stopped plan's nulls stay null", () => {
    const d = answer("button-light-xiao").data;
    const scene = readScene({ ...d, holes: null, parts: null, joins: null, view_box: null, svg: null });
    expect(scene.parts).toBeNull();
    expect(scene.joins).toBeNull();
    expect(scene.svg).toBeNull();
  });
  test("a part with no step keeps null", () => {
    const d = answer("button-light-xiao").data;
    d.parts[3] = { ...d.parts[3], step: null };
    expect(readScene(d).parts![3].step).toBeNull();
  });
});

describe("a part's words (P1483)", () => {
  test("every part of each fixture holds the words Python wrote, and they start with the part's id", () => {
    for (const name of ["button-light-xiao", "button-light", "button-light.perfboard"]) {
      for (const part of sceneOf(answer(name)).parts!) expect(part.words?.startsWith(part.id)).toBe(true);
    }
  });
  test("the LED's words are the id, the record's name and each pin in its hole", () => {
    const led = sceneOf(answer("button-light-xiao")).parts!.find((p) => p.id === "LedRed5mm")!;
    expect(led.words).toMatch(/^LedRed5mm \u00b7 Kingbright L-7113ID 5 mm red LED \u00b7 A in \S+, K in \S+$/);
  });
  test("a part with no words key is read, and has no words (it is not pickable)", () => {
    const d = answer("button-light-xiao").data;
    delete d.parts[3].words;
    expect(readScene(d).parts![3].words).toBeUndefined();
  });
  test("words that are not text are refused", () => {
    const d = answer("button-light-xiao").data;
    d.parts[3] = { ...d.parts[3], words: 7 };
    expect(() => readScene(d)).toThrow("parts");
    d.parts[3] = { ...d.parts[3], words: null };
    expect(() => readScene(d)).toThrow("parts");
  });
});

describe("schema 1, as Python writes it to schema/scene-1.json", () => {
  for (const name of ["button-light-xiao", "button-light", "button-light.perfboard"]) {
    test(`the keys readScene returns for ${name} are the schema's properties`, () => {
      expect(Object.keys(sceneOf(answer(name))).sort()).toEqual(Object.keys(schema.properties).sort());
    });
    test(`the fixture ${name} has every required key`, () => {
      for (const key of schema.required) expect(Object.keys(answer(name).data)).toContain(key);
    });
  }
});

describe("the fingerprint and the history (P1579)", () => {
  test("a show-layout fixture carries both, read as Python wrote them", () => {
    const d = answer("button-light-xiao").data;
    const scene = readScene(d);
    expect(scene.fingerprint).toMatch(/^[0-9a-f]{64}$/);
    expect(scene.fingerprint).toBe(d.fingerprint);
    expect(scene.history).toEqual({ last: null, redo_last: null, undo: 0, redo: 0 });
  });
  test("a scene with neither (an edit-layout preview's) reads them as null", () => {
    const { fingerprint, history, ...d } = answer("button-light-xiao").data;
    const scene = readScene(d);
    expect([scene.fingerprint, scene.history]).toEqual([null, null]);
  });
  test("a fingerprint that is not text, or a history that does not fit, is refused", () => {
    const d = answer("button-light-xiao").data;
    expect(() => readScene({ ...d, fingerprint: 7 })).toThrow("fingerprint");
    expect(() => readScene({ ...d, history: { last: null, undo: "0", redo: 0 } })).toThrow("history");
    expect(() => readScene({ ...d, history: { last: 3, undo: 0, redo: 0 } })).toThrow("history");
    expect(() => readScene({ ...d, history: { last: null, undo: 0, redo: 0 } })).toThrow("history"); // P1629: Python always sends redo_last
  });
});

describe("what to check before power (P888)", () => {
  test("a show-layout fixture carries it, read as Python wrote it, and a scene without it reads null", () => {
    const d = answer("button-light-xiao").data;
    const scene = readScene(d);
    expect(scene.before_power?.items.length).toBeGreaterThan(0);
    expect(scene.before_power).toEqual(d.before_power);
    const { before_power, ...without } = d;
    expect(readScene(without).before_power).toBeNull();
  });
  test("a before_power with no items list is refused", () => {
    const d = answer("button-light-xiao").data;
    expect(() => readScene({ ...d, before_power: { records: [] } })).toThrow("before_power");
  });
});

describe("the edits and the record", () => {
  test("a layout's edits are read", () => {
    const d = answer("button-light-xiao").data;
    const edit = { part: "R1", pin: "1", hole: "g27", turn: 0, kept: true };
    expect(readScene({ ...d, edits: [edit] }).edits).toEqual([edit]);
  });
  test("both fixtures carry no edit", () => {
    expect(sceneOf(answer("button-light")).edits).toEqual([]);
  });
  test("a layout's join edits are read, with the ends, the holes and kept", () => {
    const d = answer("button-light-xiao").data;
    const held = { ends: ["board D3", "TactileButton A"], holes: ["20b.j", "32t.c"], kept: true };
    const refused = { ends: ["board GND"], holes: ["9b.j", "bn.7"], kept: false };
    expect(readScene({ ...d, join_edits: [held, refused, { ...held, kept: null }] }).join_edits).toEqual([held, refused, { ...held, kept: null }]);
  });
  test("the fixtures carry no join edit", () => {
    for (const name of ["button-light-xiao", "button-light", "button-light.perfboard"]) expect(sceneOf(answer(name)).join_edits).toEqual([]);
  });
  test("join edits that are not a list, or hold a hole that is not text", () => {
    const d = answer("button-light-xiao").data;
    expect(() => readScene({ ...d, join_edits: null })).toThrow("join_edits");
    expect(() => readScene({ ...d, join_edits: [{ ends: ["a"], holes: [3], kept: true }] })).toThrow("join_edits");
    expect(() => readScene({ ...d, join_edits: [{ ends: [], holes: [], kept: true }] })).toThrow("join_edits");
    expect(() => readScene({ ...d, join_edits: [{ ends: ["a", "b", "c"], holes: [], kept: true }] })).toThrow("join_edits");
  });
  test("edits that are not a list", () => {
    expect(() => readScene({ ...answer("button-light-xiao").data, edits: null })).toThrow("edits");
  });
  test("a record is text or null", () => {
    const d = answer("button-light-xiao").data;
    expect(readScene({ ...d, surface: { ...d.surface, record: "board.json" } }).surface.record).toBe("board.json");
    expect(() => readScene({ ...d, surface: { ...d.surface, record: 3 } })).toThrow("surface");
  });
  test("a hole's place is two numbers", () => {
    const d = answer("button-light-xiao").data;
    d.holes[0] = { ...d.holes[0], at: ["1", "2"] };
    expect(() => readScene(d)).toThrow("holes");
  });
});

describe("the scene of edit-layout-preview's answer (P1575)", () => {
  const preview = (): any =>
    JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "edit-layout-preview.answer.json"), "utf8"));
  test("the scene is the answer's data.scene, read by the same walk as show-layout's", () => {
    const answer = preview();
    const scene = sceneOf(answer);
    expect(scene.svg?.startsWith("<svg ")).toBe(true);
    expect(scene).toEqual(readScene(answer.data.scene));
    expect(scene.parts?.map((p) => p.id)).toEqual(["board", "TactileButton", "LedRed5mm", "R1"]);
  });
  test("an edit-layout answer with no scene is refused in words, not drawn blank", () => {
    const answer = preview();
    delete answer.data.scene;
    expect(() => sceneOf(answer)).toThrow(SceneError);
    expect(() => sceneOf({ ...preview(), data: null })).toThrow(SceneError);
  });
  test("an answer of any other operation is still refused", () => {
    expect(() => sceneOf({ ...preview(), op: "add-surface" })).toThrow("not show-layout");
  });
});

describe("the line for the jumpers not drawn (P1717)", () => {
  test("a show-layout fixture with every jumper drawn carries null, a sentence is read as it is, and a scene without the key reads null", () => {
    const d = answer("button-light-xiao").data;
    expect(d.undrawn).toBeNull();
    expect(readScene(d).undrawn).toBeNull();
    expect(readScene({ ...d, undrawn: "Step 8 still gives its two holes, so wire it from the steps." }).undrawn).toBe("Step 8 still gives its two holes, so wire it from the steps.");
    const { undrawn, ...without } = d;
    expect(readScene(without).undrawn).toBeNull();
  });
  test("an undrawn that is not text is refused", () => {
    expect(() => readScene({ ...answer("button-light-xiao").data, undrawn: 8 })).toThrow("undrawn");
  });
});

describe("what a finished board says (P1854)", () => {
  test("a scene with the sentence gives it back, one without the key reads null, and one that is not text is refused", () => {
    const d = answer("button-light-xiao").data;
    expect(readScene({ ...d, finished_words: "The board is complete: 9 steps." }).finished_words).toBe("The board is complete: 9 steps.");
    const { finished_words, ...without } = d;
    expect(readScene(without).finished_words).toBeNull();
    expect(() => readScene({ ...d, finished_words: 9 })).toThrow("finished_words");
  });
});
