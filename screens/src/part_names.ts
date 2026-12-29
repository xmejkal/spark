// The parts' names on the picture (the PO, 2026-12-26): the core draws them hidden, and the "Part names" button shows them. The choice is the viewer's own
// state, kept like the step view's (view_focus.ts). The `opacity` attribute hides them, so the 3D view's plate,
// a copy of the picture, follows; `display` is the steps' (viewer.ts) and no word of the picture's vocabulary. A hidden name takes no press.
interface Named {
  style: { pointerEvents: string };
  setAttribute(name: string, value: string): void;
  removeAttribute(name: string): void;
}
interface Button {
  setAttribute(name: string, value: string): void;
  hidden: boolean | string;
  onclick: ((ev: never) => unknown) | null; // `never`, so a real HTMLButtonElement fits and a plain object does too (switch_3d.ts)
}
export const NAMES = ".caption, .label, .leader"; // a breadboard's captions; a perfboard's label pills and the lines to their parts
export const NAMES_KEY = "spark-part-names";
let remembered = false; // the choice when the storage takes or gives none; lasts for the page's life

export function wireNames(button: Button, svg: { querySelectorAll(selector: string): Iterable<Named> }, storage: Pick<Storage, "getItem" | "setItem">, changed: () => void): void {
  const names = [...svg.querySelectorAll(NAMES)];
  let on = remembered;
  try {
    const kept = storage.getItem(NAMES_KEY);
    if (kept !== null) on = kept === "on";
  } catch {
    // the page's variable holds it
  }
  const paint = (): void => {
    button.setAttribute("aria-pressed", String(on));
    for (const name of names) {
      if (on) name.removeAttribute("opacity");
      else name.setAttribute("opacity", "0");
      name.style.pointerEvents = on ? "" : "none";
    }
  };
  button.hidden = names.length === 0;
  button.onclick = () => {
    on = remembered = !on;
    try {
      storage.setItem(NAMES_KEY, on ? "on" : "off");
    } catch {
      // the page's variable holds it
    }
    paint();
    changed();
  };
  paint();
}
