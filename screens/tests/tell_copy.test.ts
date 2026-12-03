import { describe, expect, test } from "bun:test";
import { type Button, wireTellCopy } from "../src/tell_copy";

function setup(opts: { line?: string; send?: (t: string) => Promise<boolean>; write?: (t: string) => Promise<void>; noSend?: boolean } = {}) {
  const line = { now: opts.line ?? "Picked LedRed5mm · A in 18b.f" };
  const sent: string[] = [];
  const written: string[] = [];
  const selected: number[] = [];
  const bar = { hidden: true };
  const tell: Button = { hidden: false, dataset: { failed: "Not sent, use Copy" }, onclick: null };
  const copy: Button = { hidden: false, dataset: {}, onclick: null };
  const told = { textContent: "" as string | null };
  const changed = wireTellCopy(bar, tell, copy, told, {
    line: () => line.now,
    send: opts.noSend ? undefined : (opts.send ?? (async (t) => (sent.push(t), true))),
    write: opts.write ?? (async (t) => void written.push(t)),
    select: () => void selected.push(1),
  });
  return { line, sent, written, selected, bar, tell, copy, told, changed };
}

describe("the bar shows while a part is picked", () => {
  test("it is shown with a pick and hidden without one", () => {
    const t = setup();
    t.changed();
    expect(t.bar.hidden).toBe(false);
    t.line.now = "";
    t.changed();
    expect(t.bar.hidden).toBe(true);
  });
  test("a new pick clears a failure's words", () => {
    const t = setup();
    t.told.textContent = "Not sent, use Copy";
    t.changed();
    expect(t.told.textContent).toBe("");
  });
});

describe("a new picture", () => {
  test("wiring hides a bar and clears the words left over from the old picture, before any pick", () => {
    const old = { hidden: false };
    const told = { textContent: "Not sent, use Copy" as string | null };
    const button = (): Button => ({ hidden: false, dataset: {}, onclick: null });
    wireTellCopy(old, button(), button(), told, { line: () => "", write: async () => {}, select: () => {} });
    expect([old.hidden, told.textContent]).toEqual([true, ""]);
  });
});

describe("Tell Claude", () => {
  test("it sends the pick's line as a message", async () => {
    const t = setup();
    await t.tell.onclick!();
    expect(t.sent).toEqual(["Picked LedRed5mm · A in 18b.f"]);
    expect(t.told.textContent).toBe("");
  });
  test("a host that does not take it says so in the shell's words, and Copy is the way", async () => {
    const t = setup({ send: async () => false });
    await t.tell.onclick!();
    expect(t.told.textContent).toBe("Not sent, use Copy");
  });
  test("it sends nothing when nothing is picked", async () => {
    const t = setup({ line: "" });
    await t.tell.onclick!();
    expect(t.sent).toEqual([]);
  });
  test("a page with no host has no Tell Claude button", () => {
    expect(setup({ noSend: true }).tell.hidden).toBe(true);
    expect(setup().tell.hidden).toBe(false);
  });
});

describe("Copy", () => {
  test("it writes the pick's line to the clipboard", async () => {
    const t = setup();
    await t.copy.onclick!();
    expect(t.written).toEqual(["Picked LedRed5mm · A in 18b.f"]);
    expect(t.selected).toEqual([]);
  });
  test("a clipboard the frame may not write falls back to selecting the text, and does not throw", async () => {
    const t = setup({ write: () => Promise.reject(new Error("NotAllowedError")) });
    await t.copy.onclick!();
    expect(t.selected).toEqual([1]);
  });
  test("it writes nothing when nothing is picked", async () => {
    const t = setup({ line: "" });
    await t.copy.onclick!();
    expect(t.written).toEqual([]);
  });
});
