import { expect, test } from "bun:test";
import { FakeContextSink, HostContextSink, pickLine, tellPick } from "../src/context_sink";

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
  expect(pickLine("Picked", "LedRed5mm · A in 18b.f")).toBe("Picked LedRed5mm · A in 18b.f");
  expect(pickLine("Picked", null)).toBe("");
});

test("tellPick tells the sink the line once, an empty one for a cleared pick", () => {
  const sink = new FakeContextSink();
  tellPick(sink, "Picked", "R1 · 1 in a1");
  tellPick(sink, "Picked", null);
  expect(sink.told).toEqual(["Picked R1 · 1 in a1", ""]);
});
