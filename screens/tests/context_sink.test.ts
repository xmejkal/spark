import { expect, test } from "bun:test";
import { FakeContextSink, HostContextSink } from "../src/context_sink";
import { pickLine, readoutLine, tellPick, writeReadout } from "../src/pick_line";

test("the host sink sends each text to the bridge's updateContext, in order", () => {
  const told: string[] = [];
  const sink = new HostContextSink({ updateContext: async (text: string) => (told.push(text), true) });
  sink.tell("Picked R1");
  sink.tell("");
  expect(told).toEqual(["Picked R1", ""]);
});

test("a bridge that refuses does not make the sink throw", async () => {
  const sink = new HostContextSink({ updateContext: () => Promise.reject(new Error("no")) });
  expect(() => sink.tell("x")).not.toThrow();
  await Promise.resolve();
});

test("the fake sink keeps what it was told, for a test", () => {
  const sink = new FakeContextSink();
  sink.tell("a");
  expect(sink.told).toEqual(["a"]);
});

test("the pick's line is the shell's label then Python's words, and empty when nothing is picked", () => {
  expect(pickLine("Picked", "LedRed5mm · A in 18b.f")).toBe("Picked: LedRed5mm · A in 18b.f");
  expect(pickLine("Picked", null)).toBe("");
});

test("tellPick tells the sink the line once, an empty one for a cleared pick", () => {
  const sink = new FakeContextSink();
  tellPick(sink, "Picked", "R1 · 1 in a1");
  tellPick(sink, "Picked", null);
  expect(sink.told).toEqual(["Picked: R1 · 1 in a1", ""]);
});

test("the readout shows the pointer's words over the pick's, the pick's line otherwise, and nothing when both are empty", () => {
  expect(readoutLine("Picked R1 · 1 in a1", "Under the pointer", "LedRed5mm · A in 18b.f")).toBe("Under the pointer: LedRed5mm · A in 18b.f");
  expect(readoutLine("Picked R1 · 1 in a1", "Under the pointer", null)).toBe("Picked R1 · 1 in a1");
  expect(readoutLine("", "Under the pointer", null)).toBe("");
});

function fakeReadout() {
  const log: string[] = [];
  return {
    log,
    textContent: "" as string | null,
    dataset: { hoverLabel: "Under the pointer" },
    setAttribute(name: string, value: string) {
      log.push(`${name}=${value}`);
    },
  };
}

test("a hover turns the live region off, then writes; leaving writes the pick's line, then turns it polite again", () => {
  const el = fakeReadout();
  const text = () => el.textContent;
  writeReadout(el, "Picked R1", "LedRed5mm · A in 18b.f");
  expect([text(), el.log]).toEqual(["Under the pointer: LedRed5mm · A in 18b.f", ["aria-live=off"]]);
  el.log.length = 0;
  Object.defineProperty(el, "textContent", { set: (v) => el.log.push("text=" + v), get: () => "" });
  writeReadout(el, "Picked R1", null);
  expect(el.log).toEqual(["text=Picked R1", "aria-live=polite"]); // the text first, so it is read once
});

test("a new pick right after a hover turns the live region polite before its line, so a screen reader reads it", () => {
  const el = fakeReadout();
  writeReadout(el, "", "R1 · 1 in a1");
  el.log.length = 0;
  Object.defineProperty(el, "textContent", { set: (v) => el.log.push("text=" + v), get: () => "" });
  writeReadout(el, "Picked: R1 · 1 in a1", null, true);
  expect(el.log).toEqual(["aria-live=polite", "text=Picked: R1 · 1 in a1"]);
});
