import { expect, test } from "bun:test";
import { HeldCall } from "../src/held_call";
import type { EnvelopeView } from "../src/envelope_view";
import type { ScreenState } from "../src/tool_screen";

const WORDS = { refused: "Not passed on.", checkStopped: "Stopped." };
const state = (over: Partial<ScreenState> = {}): ScreenState => ({ tool: { name: "t" }, press: "yes", fields: [], stage: "form", answer: null, refusal: null, card: null, outcome: null, ...over });
const view = (status = "ok"): EnvelopeView => ({ op: "t", status, findings: null, notes: [], truncated: null, data: [], steps: [] });

test("a call that ended while another tool showed is drawn on the way back", () => {
  const held = new HeldCall();
  held.began();
  expect(held.shown(state(), WORDS, "checkStopped").busy).toBe(true); // out, though the screen is a fresh form
  const answer = view();
  held.ended(answer, null, null);
  const shown = held.shown(state(), WORDS, "checkStopped");
  expect([shown.busy, shown.back, shown.answer]).toEqual([false, true, answer]);
});

test("a new began drops the landed answer", () => {
  const held = new HeldCall();
  held.ended(view(), null, null);
  held.began();
  held.ended(null, "no", "write_running");
  const shown = held.shown(state(), WORDS, "checkStopped");
  expect([shown.answer, shown.refusal, shown.code]).toEqual([null, "no", "write_running"]);
  held.began();
  expect(held.landed).toBeNull();
});

test("a refusal equal to the shell's generic one after the working state is the stopped word, and not before", () => {
  const held = new HeldCall();
  expect(held.shown(state({ stage: "answer", refusal: WORDS.refused }), WORDS, "checkStopped").refusal).toBe("Not passed on.");
  held.shown(state({ stage: "busy" }), WORDS, "checkStopped");
  expect(held.shown(state({ stage: "answer", refusal: WORDS.refused }), WORDS, "checkStopped").refusal).toBe("Stopped.");
  held.shown(state({ stage: "busy" }), WORDS, "checkStopped");
  expect(held.shown(state({ stage: "answer", refusal: WORDS.refused }), { refused: WORDS.refused }, "checkStopped").refusal).toBe("Not passed on."); // no word, no change
  held.shown(state({ stage: "busy" }), WORDS, "checkStopped");
  expect(held.shown(state({ stage: "answer", refusal: "Python's own" }), WORDS, "checkStopped").refusal).toBe("Python's own");
});

test("focusOnce moves the focus and the view once for each answer", () => {
  const held = new HeldCall();
  const calls: string[] = [];
  const target = { focus: () => calls.push("focus"), scrollIntoView: () => calls.push("scroll") };
  const first = view();
  held.focusOnce(target, null);
  held.focusOnce(target, first);
  held.focusOnce(target, first);
  expect(calls).toEqual(["focus", "scroll"]);
  held.focusOnce(target, view());
  expect(calls.length).toBe(4);
});

test("two views each keep their own running call and answer", () => {
  const check = new HeldCall();
  const image = new HeldCall();
  check.began();
  image.began();
  const done = view();
  check.ended(done, null, null);
  expect([check.running, image.running]).toEqual([false, true]);
  expect(check.shown(state(), WORDS, "x").answer).toBe(done);
  expect(image.shown(state(), WORDS, "x").busy).toBe(true);
  image.ended(null, "late", null);
  expect(check.shown(state(), WORDS, "x").answer).toBe(done);
  expect(image.shown(state(), WORDS, "x").refusal).toBe("late");
});

test("P1828: a yes card that a press opened is no come-back, and its Cancel is", () => {
  const held = new HeldCall();
  held.began();
  held.ended(view(), null, null);
  expect(held.shown(state({ stage: "yes", go: true }), WORDS, "x", true).back).toBe(false);
  expect(held.shown(state({ stage: "yes" }), WORDS, "x", true).back).toBe(true);
  expect(held.shown(state({ stage: "form", go: true }), WORDS, "x", true).back).toBe(true);
});

test("P1852: the yes card asks only with no call out and no come-back", () => {
  const held = new HeldCall();
  held.began();
  expect(held.shown(state({ stage: "yes", go: true }), WORDS, "x", true).asking).toBe(false);
  held.ended(view(), null, null);
  expect(held.shown(state({ stage: "yes", go: true }), WORDS, "x", true).asking).toBe(true);
  expect(held.shown(state({ stage: "yes" }), WORDS, "x", true).asking).toBe(false); // a come-back
});
