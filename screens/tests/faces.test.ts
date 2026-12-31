// story: story-solder-on-a-perfboard
import { describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { collectFaces, type FaceGroup, type FaceView, showFace, wireFaces } from "../src/faces";
import { sceneOf } from "../src/scene";

type Fake = FaceGroup & { attributes: Record<string, string> };

const fake = (face?: string, box?: string): Fake => {
  const attributes: Record<string, string> = {};
  return {
    dataset: { face, box },
    attributes,
    setAttribute: (name, value) => void (attributes[name] = value),
    removeAttribute: (name) => void delete attributes[name],
  };
};

const fixture = (name: string) =>
  sceneOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", name + ".scene.json"), "utf8")));

// The fixture's own face groups, read from its svg text as plain objects.
const groupsOf = (svg: string): Fake[] =>
  [...svg.matchAll(/<g data-face="([^"]*)"([^>]*)>/g)].map((m) => fake(m[1], m[2].match(/data-box="([^"]*)"/)?.[1]));

describe("collectFaces", () => {
  test("keeps a group of a name and a box of four finite numbers, by name, in order", () => {
    const faces = collectFaces([fake("front", "-14 -24 405.953 321.465"), fake("back", "391.953 -24 405.953 321.465")]);
    expect([...faces.keys()]).toEqual(["front", "back"]);
    expect(faces.get("back")!.box).toBe("391.953 -24 405.953 321.465");
  });
  test("leaves out a group with no box, a bad box or no name, and never gives it a box", () => {
    const bad = [fake("front"), fake("back", "1 2 3"), fake("left", "1 2 x 4"), fake("right", "1 2 3 Infinity"), fake(undefined, "1 2 3 4")];
    expect(collectFaces(bad).size).toBe(0);
    for (const g of bad) expect(g.attributes).toEqual({});
  });
  test("a name that stands twice keeps its first group", () => {
    const first = fake("front", "0 0 1 1");
    expect(collectFaces([first, fake("front", "5 5 5 5")]).get("front")!.el).toBe(first);
  });
});

describe("the faces of the perfboard fixture", () => {
  const scene = fixture("button-light.perfboard");
  const faces = collectFaces(groupsOf(scene.svg ?? ""));
  test("the names are front and back, in the svg's order", () => {
    expect([...faces.keys()]).toEqual(["front", "back"]);
  });
  test("the two boxes side by side are the scene's view_box", () => {
    const [front, back] = [...faces.values()].map((f) => f.box.split(" ").map(Number));
    const whole = scene.view_box!;
    expect(back[0]).toBeCloseTo(front[0] + front[2], 3);
    expect(front[0]).toBe(whole[0]);
    expect(front[1]).toBe(whole[1]);
    expect(front[2] + back[2]).toBeCloseTo(whole[2], 3);
    expect(back[1]).toBe(front[1]);
    expect(back[3]).toBe(front[3]);
    expect(front[3]).toBe(whole[3]);
  });
  test("the breadboard fixtures have no face", () => {
    for (const name of ["button-light", "button-light-xiao"]) expect(collectFaces(groupsOf(fixture(name).svg ?? "")).size).toBe(0);
  });
});

describe("showFace over plain objects", () => {
  const view = () => {
    const attributes: Record<string, string> = { viewBox: "-14 -24 811.906 321.465" };
    const svg = { attributes, setAttribute: (n: string, v: string) => void (attributes[n] = v) };
    const faces = collectFaces([fake("front", "-14 -24 405.953 321.465"), fake("back", "391.953 -24 405.953 321.465")]);
    const [front, back] = [...faces.values()].map((f) => f.el as Fake);
    const view: FaceView = { svg, faces, whole: "-14 -24 811.906 321.465" };
    return { view, attributes, front, back };
  };
  test("a name sets the viewBox to that face's box and nothing else", () => {
    const { view: v, attributes, front, back } = view();
    showFace(v, "back");
    expect(attributes).toEqual({ viewBox: "391.953 -24 405.953 321.465" });
    showFace(v, "front");
    expect(attributes.viewBox).toBe("-14 -24 405.953 321.465");
    expect(front.attributes.style).toBeUndefined();
    expect(back.attributes.style).toBeUndefined();
  });
  test("the face not chosen is aria-hidden, and neither is for both faces", () => {
    const { view: v, front, back } = view();
    showFace(v, "back");
    expect([front.attributes["aria-hidden"], back.attributes["aria-hidden"]]).toEqual(["true", undefined]);
    showFace(v, "front");
    expect([front.attributes["aria-hidden"], back.attributes["aria-hidden"]]).toEqual([undefined, "true"]);
    showFace(v, "");
    expect([front.attributes["aria-hidden"], back.attributes["aria-hidden"]]).toEqual([undefined, undefined]);
  });
  test("an empty name, or a name with no face, puts back the whole viewBox and hides nothing", () => {
    for (const name of ["", "top"]) {
      const { view: v, attributes, front, back } = view();
      showFace(v, "back");
      showFace(v, name);
      expect(attributes.viewBox).toBe("-14 -24 811.906 321.465");
      expect([front.attributes["aria-hidden"], back.attributes["aria-hidden"]]).toEqual([undefined, undefined]);
    }
  });
});

describe("wireFaces over plain objects", () => {
  const button = (face: string, pressed: string) => {
    const attributes: Record<string, string> = { "aria-pressed": pressed };
    return {
      dataset: { face },
      attributes,
      onclick: null as (() => void) | null,
      setAttribute: (n: string, v: string) => void (attributes[n] = v),
    };
  };
  const faced = () => {
    const attributes: Record<string, string> = { viewBox: "0 0 2 1" };
    const faces = collectFaces([fake("front", "0 0 1 1"), fake("back", "1 0 1 1")]);
    return { attributes, view: { svg: { setAttribute: (n: string, v: string) => void (attributes[n] = v) }, faces, whole: "0 0 2 1" } };
  };
  const pressed = (buttons: ReturnType<typeof button>[]) => buttons.map((b) => b.attributes["aria-pressed"]);
  test("two faces show the control on both faces, and a press shows that face and presses that button alone", () => {
    const control = { hidden: true };
    const buttons = [button("", "false"), button("front", "true"), button("back", "true")];
    const { attributes, view } = faced();
    wireFaces(control, buttons, view);
    expect(control.hidden).toBe(false);
    expect(pressed(buttons)).toEqual(["true", "false", "false"]);
    buttons[2].onclick!();
    expect(attributes.viewBox).toBe("1 0 1 1");
    expect(pressed(buttons)).toEqual(["false", "false", "true"]);
    buttons[0].onclick!();
    expect(attributes.viewBox).toBe("0 0 2 1");
    expect(pressed(buttons)).toEqual(["true", "false", "false"]);
  });
  test("a new result opens on both faces again: the viewBox and the pressed button are reset, and the old picture is left alone", () => {
    const control = { hidden: true };
    const buttons = [button("", "false"), button("front", "false"), button("back", "false")];
    const first = faced();
    wireFaces(control, buttons, first.view);
    buttons[1].onclick!();
    const second = faced();
    wireFaces(control, buttons, second.view);
    expect(second.attributes.viewBox).toBe("0 0 2 1");
    expect(pressed(buttons)).toEqual(["true", "false", "false"]);
    buttons[2].onclick!();
    expect(second.attributes.viewBox).toBe("1 0 1 1");
    expect(first.attributes.viewBox).toBe("0 0 1 1");
  });
  test("a redraw opens on the face it is given when the new picture has it, else on both, and tells each face shown", () => {
    const control = { hidden: true };
    const buttons = [button("", "false"), button("front", "false"), button("back", "false")];
    const first = faced();
    const told: string[] = [];
    wireFaces(control, buttons, first.view, "back", (name) => told.push(name));
    expect(first.attributes.viewBox).toBe("1 0 1 1");
    expect(pressed(buttons)).toEqual(["false", "false", "true"]);
    expect(told).toEqual(["back"]);
    buttons[0].onclick!();
    expect(told).toEqual(["back", ""]);
    const second = faced();
    wireFaces(control, buttons, second.view, "nope");
    expect(second.attributes.viewBox).toBe("0 0 2 1");
    expect(pressed(buttons)).toEqual(["true", "false", "false"]);
    const one = { attributes: { viewBox: "0 0 1 1" } as Record<string, string>, faces: collectFaces([fake("front", "0 0 1 1")]), whole: "0 0 1 1" };
    wireFaces(control, buttons, { ...one, svg: { setAttribute: (n: string, v: string) => void (one.attributes[n] = v) } }, "back");
    expect(one.attributes.viewBox).toBe("0 0 1 1");
  });
  test("fewer than two faces hide the control, also after a picture that had two", () => {
    const control = { hidden: true };
    const buttons = [button("", "true"), button("front", "false"), button("back", "false")];
    wireFaces(control, buttons, faced().view);
    expect(control.hidden).toBe(false);
    const none = { svg: { setAttribute() {} }, faces: new Map(), whole: "0 0 2 1" };
    wireFaces(control, buttons, none);
    expect(control.hidden).toBe(true);
    wireFaces(control, buttons, { ...none, faces: collectFaces([fake("front", "0 0 1 1")]) });
    expect(control.hidden).toBe(true);
  });
});
