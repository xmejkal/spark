import { expect, test } from "bun:test";
import { VIEW_KEY, wireFocus } from "../src/view_focus";

type B = { a: Record<string, string>; onclick: (() => unknown) | null; setAttribute(n: string, v: string): void; getAttribute(n: string): string | null };
const btn = (): B => {
  const made: B = { a: {}, onclick: null, setAttribute: (n, v) => void (made.a[n] = v), getAttribute: (n) => made.a[n] ?? null };
  return made;
};
const parts = () => ({
  control: { hidden: true as boolean | string, dataset: { noVeil: "Nothing to see yet." } },
  step: btn(), whole: btn(), reason: { hidden: true as boolean | string, textContent: "" as string | null },
});
const fake = (seed: Record<string, string> = {}) => ({ seed, getItem: (k: string) => seed[k] ?? null, setItem: (k: string, v: string) => void (seed[k] = v) });
const throwing = { getItem: (): string | null => { throw new Error("SecurityError"); }, setItem: (): void => { throw new Error("SecurityError"); } };

test("it opens on This step, with Whole board unpressed", () => {
  const p = parts();
  const f = wireFocus(p, fake(), () => {});
  f.paint(true);
  expect([f.focused(), p.step.a["aria-pressed"], p.whole.a["aria-pressed"], p.control.hidden]).toEqual([false, "true", "false", false]);
});
test("a press of Whole board is kept in the storage, tells changed once and paints the buttons", () => {
  const p = parts(), s = fake();
  let told = 0;
  const f = wireFocus(p, s, () => void told++);
  f.paint(true);
  p.whole.onclick!();
  expect([f.focused(), told, s.seed[VIEW_KEY], p.whole.a["aria-pressed"], p.step.a["aria-pressed"]]).toEqual([true, 1, "whole", "true", "false"]);
  p.step.onclick!();
  expect([f.focused(), s.seed[VIEW_KEY]]).toEqual([false, "step"]);
});
test("a new wiring reads the kept choice (a reload, a redraw)", () => {
  expect(wireFocus(parts(), fake({ [VIEW_KEY]: "whole" }), () => {}).focused()).toBe(true);
});
test("a step with no veil greys both buttons with the shell's reason, and a press does nothing", () => {
  const p = parts();
  let told = 0;
  const f = wireFocus(p, fake(), () => void told++);
  f.paint(false);
  expect([p.step.a["aria-disabled"], p.whole.a["aria-disabled"], p.reason.hidden, p.reason.textContent]).toEqual(["true", "true", false, "Nothing to see yet."]);
  p.whole.onclick!();
  expect([f.focused(), told]).toEqual([false, 0]);
  f.paint(true);
  expect([p.whole.a["aria-disabled"], p.reason.hidden]).toEqual(["false", true]);
});
test("a storage that throws leaves the choice for the page's life and breaks nothing", () => {
  const p = parts();
  const f = wireFocus(p, throwing, () => {});
  expect(f.focused()).toBe(false);
  f.paint(true);
  p.whole.onclick!();
  expect(f.focused()).toBe(true);
  expect(wireFocus(p, throwing, () => {}).focused()).toBe(true); // the page's own variable, as the redraw wires again
});
