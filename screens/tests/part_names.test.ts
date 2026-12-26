import { expect, test } from "bun:test";
import { NAMES, NAMES_KEY, wireNames } from "../src/part_names";

type Attributes = Record<string, string>;
const element = (seed: Attributes = {}) => {
  const a: Attributes = seed;
  return { a, hidden: true, style: { pointerEvents: "" }, onclick: null as ((ev: never) => unknown) | null, setAttribute: (n: string, v: string) => void (a[n] = v), removeAttribute: (n: string) => void delete a[n] };
};
const picture = (count: number) => {
  const names = Array.from({ length: count }, () => element({ opacity: "0" })); // as the core draws them
  return { names, querySelectorAll: (selector: string) => (selector === NAMES ? names : []) };
};
const fake = (seed: Attributes = {}) => ({ seed, getItem: (k: string) => seed[k] ?? null, setItem: (k: string, v: string) => void (seed[k] = v) });
const press = (button: ReturnType<typeof element>) => (button.onclick as unknown as () => void)();

test("the names are hidden until the person asks, and a second press hides them again", () => {
  const button = element(), svg = picture(2), kept = fake();
  let told = 0;
  wireNames(button, svg, kept, () => void told++);
  expect([button.hidden, button.a["aria-pressed"], svg.names.map((n) => n.a.opacity)]).toEqual([false, "false", ["0", "0"]]);
  press(button);
  expect([button.a["aria-pressed"], svg.names.map((n) => n.a.opacity), kept.seed[NAMES_KEY], told]).toEqual(["true", [undefined, undefined], "on", 1]);
  press(button);
  expect([button.a["aria-pressed"], svg.names.map((n) => n.a.opacity), kept.seed[NAMES_KEY], told]).toEqual(["false", ["0", "0"], "off", 2]);
  expect(svg.names.map((n) => n.style.pointerEvents)).toEqual(["none", "none"]); // a press goes to what lies under a hidden name
});
test("a redraw or a reload keeps the choice", () => {
  const button = element(), svg = picture(1);
  wireNames(button, svg, fake({ [NAMES_KEY]: "on" }), () => {});
  expect([button.a["aria-pressed"], svg.names[0].a.opacity]).toEqual(["true", undefined]);
});
test("a picture with no names has no button", () => {
  const button = element();
  wireNames(button, picture(0), fake(), () => {});
  expect(button.hidden).toBe(true);
});
test("a storage that throws keeps the choice for the page's life", () => {
  const throwing = { getItem: (): string | null => { throw new Error("SecurityError"); }, setItem: (): void => { throw new Error("SecurityError"); } };
  const button = element();
  wireNames(button, picture(1), throwing, () => {});
  press(button);
  const again = element();
  wireNames(again, picture(1), throwing, () => {});
  expect(again.a["aria-pressed"]).toBe("true");
  press(again);
});
test("a full storage, which only refuses the write, keeps the choice for the page's life", () => {
  const full = { getItem: (): string | null => null, setItem: (): void => { throw new Error("QuotaExceededError"); } };
  const button = element(), again = element();
  wireNames(button, picture(1), full, () => {});
  press(button);
  wireNames(again, picture(1), full, () => {});
  expect(again.a["aria-pressed"]).toBe("true");
  press(again);
});
