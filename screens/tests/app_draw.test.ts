import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { AppDrawer, connectApp } from "../src/app_draw";

const fixture = (name: string): any => JSON.parse(readFileSync(join(import.meta.dir, "fixtures", `${name}.scene.json`), "utf8"));
const SHOW = fixture("button-light-xiao"); // a show-layout envelope with a fingerprint
const PREVIEW = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "edit-layout-preview.answer.json"), "utf8"));

// A drawer over fakes: `open` records its arguments and answers the step it is at, `refuse` its words, the revalidator what it was told.
function drawer() {
  const log: any[] = [];
  const told: string[] = [];
  const refusals: string[] = [];
  const walkedIn: boolean[] = [];
  let at = 4;
  const d = new AppDrawer({
    doc: {} as Document,
    host: {},
    revalidator: { track: (fp) => log.push(["track", fp]), untrack: () => log.push(["untrack"]) },
    open: ((scene: any, _doc: any, _host: any, preview: any, stay: number | null, _keep: boolean, walkedBefore?: boolean) => {
      log.push(["open", scene.steps.length, preview === null ? "no preview" : "preview", stay]);
      walkedIn.push(walkedBefore ?? false);
      return Object.assign(() => at, { walked: () => true }); // the person walked this one
    }) as any,
    refuse: ((_doc: any, words: string) => void refusals.push(words)) as any,
    tell: (text) => void told.push(text),
    afterDraw: () => void log.push(["after"]),
  });
  return { d, log, told, refusals, walkedIn, setStep: (n: number) => void (at = n) };
}

test("a show-layout scene is drawn and tracked with its fingerprint", () => {
  const { d, log } = drawer();
  d.draw({ structuredContent: SHOW });
  expect(log).toEqual([["untrack"], ["open", 9, "no preview", null], ["track", SHOW.data.fingerprint], ["after"]]);
});

test("an edit-layout answer, a move's preview, is drawn and never tracked", () => {
  const { d, log } = drawer();
  d.draw({ structuredContent: PREVIEW });
  expect(log.some((entry) => entry[0] === "open")).toBe(true);
  expect(log.some((entry) => entry[0] === "track")).toBe(false);
});

test("an error result is a refusal with the envelope's words and is not tracked", () => {
  const { d, log, refusals } = drawer();
  d.draw({ isError: true, structuredContent: { unchecked: [{ sentence: "nothing is built", fix: "build" }] } });
  expect([refusals, log.some((entry) => entry[0] === "track")]).toEqual([["nothing is built. Build."], false]);
});

test("a revalidated redraw stays on the step the person is at, and a first draw or a new result does not", () => {
  const { d, log, setStep } = drawer();
  d.draw({ structuredContent: SHOW });
  setStep(6);
  d.draw({ structuredContent: SHOW }, true);
  d.draw({ structuredContent: SHOW });
  const stays = log.filter((entry) => entry[0] === "open").map((entry) => entry[3]);
  expect(stays).toEqual([null, 6, null]);
});

test("a revalidated redraw keeps that the person walked the steps, and a new result does not (P1854)", () => {
  const { d, walkedIn } = drawer();
  d.draw({ structuredContent: SHOW });
  d.draw({ structuredContent: SHOW }, true);
  d.draw({ structuredContent: SHOW });
  expect(walkedIn).toEqual([false, true, false]);
});

test("Claude's pick is cleared by a new result and left alone by a revalidated redraw (P1578 tells Claude of a redraw)", () => {
  const { d, told } = drawer();
  d.draw({ structuredContent: SHOW }); // the first draw: no pick to clear
  d.draw({ structuredContent: SHOW }, true);
  expect(told).toEqual([]);
  d.draw({ structuredContent: SHOW });
  expect(told).toEqual([""]);
});

test("a refusal of a revalidation is shown as any refusal and does not untrack: the revalidator keeps asking", () => {
  const { d, log, refusals } = drawer();
  d.refusal("nothing is built");
  expect([refusals, log]).toEqual([["nothing is built"], []]);
});

test("connectApp hands the host's tool-input to the revalidator and its tool-result to the drawer", () => {
  const { d, log } = drawer();
  let result: any;
  let input: any;
  const bridge = { onToolResult: (h: any) => void (result = h), onToolInput: (h: any) => void (input = h) };
  const used: unknown[] = [];
  connectApp(bridge, d, { use: (args) => used.push(args) });
  input({ project: "/p" });
  result({ structuredContent: SHOW });
  expect(used).toEqual([{ project: "/p" }]);
  expect(log.some((entry) => entry[0] === "track")).toBe(true);
});

test("a refused move (an edit-layout answer that is not ok) shows the envelope's words and is not tracked", () => {
  const { d, log, refusals } = drawer();
  d.draw({ structuredContent: { op: "edit-layout", status: "problems", problems: [{ sentence: "the hole is taken", fix: "pick another" }] } });
  expect(refusals).toEqual(["the hole is taken. Pick another."]);
  expect(log.some((entry) => entry[0] === "open" || entry[0] === "track")).toBe(false);
  expect(log.at(-1)).toEqual(["after"]);
});

test("a scene that cannot be drawn (open throws) is shown as a refusal, is not tracked, and the frame is still sized", () => {
  const log: any[] = [];
  const refusals: string[] = [];
  const d = new AppDrawer({
    doc: {} as Document,
    host: {},
    revalidator: { track: () => log.push("track"), untrack: () => log.push("untrack") },
    open: (() => {
      throw new Error("The scene has no steps.");
    }) as any,
    refuse: ((_doc: any, words: string) => void refusals.push(words)) as any,
    tell: () => {},
    afterDraw: () => void log.push("after"),
  });
  d.draw({ structuredContent: SHOW });
  expect(refusals).toEqual(["The scene has no steps."]);
  expect(log).toEqual(["untrack", "after"]);
});

// P1761: a written edit, undo or redo is the board as it stands, so the view asks on with the answer's own fingerprint; a dry run is not
const written = (op: string, extra: object = {}) => ({ ...PREVIEW, op, data: { ...PREVIEW.data, fingerprint: "fp-written", written: true, preview: { words: "Undone.", written: true, parts: [], joins: [] }, ...extra } });

test("a written edit, undo and redo track the answer's fingerprint; a dry run and a refused one do not", () => {
  const tracked = (envelope: any) => {
    const { d, log } = drawer();
    d.draw({ structuredContent: envelope });
    return log.filter((entry) => entry[0] === "track").map((entry) => entry[1]);
  };
  expect(["edit-layout", "undo-layout-edit", "redo-layout-edit"].map((op) => tracked(written(op)))).toEqual([["fp-written"], ["fp-written"], ["fp-written"]]);
  expect(tracked(written("undo-layout-edit", { written: false, preview: { words: "Dry.", written: false, parts: [], joins: [] } }))).toEqual([]);
  expect(tracked({ ...written("edit-layout"), status: "problems", data: null })).toEqual([]);
});

// P1761 review: a write's fingerprint is the press plan's, so on the every-hole view it never matches and would redraw over the kept strip
test("a written edit on the every-hole view is not tracked", () => {
  const { d, log } = drawer();
  d.use({ project: "/p", holes: "all" });
  d.draw({ structuredContent: written("edit-layout") });
  expect(log.some((entry) => entry[0] === "track")).toBe(false);
});

test("a written undo leaves the strip kept when drawn", () => {
  const { d } = drawer();
  const strip = { dataset: { state: "kept" } as Record<string, string>, textContent: "Undone." };
  (d as any).d.doc = { getElementById: (id: string) => (id === "strip" ? strip : null) };
  d.draw({ structuredContent: written("undo-layout-edit") });
  expect(strip.dataset.state).toBe("kept");
});
