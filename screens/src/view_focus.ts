// The step's view (P1949): "This step" dims the rest of the picture (the veil, step_veil.ts), "Whole board" shows it at full strength. The choice is the
// viewer's own state, like the 2D / 3D switch: kept in the tab's sessionStorage, so a reload keeps it, and in a variable when the storage throws (the App's
// frame can refuse it). No DOM is needed: each part is anything with the few fields used here, and the storage is a dependency.
interface Button {
  onclick: ((ev: never) => unknown) | null; // `never`, so a real HTMLButtonElement fits and a plain object does too (switch_3d.ts)
  setAttribute(name: string, value: string): void;
}
export interface FocusParts {
  control: { hidden: boolean | string; dataset: { noVeil?: string } };
  step: Button; // "This step"
  whole: Button; // "Whole board"
  reason: { hidden: boolean | string; textContent: string | null };
}
export const VIEW_KEY = "spark-step-view";
let remembered = false; // the choice when the storage throws; lasts for the page's life

export function wireFocus(parts: FocusParts, storage: Pick<Storage, "getItem" | "setItem">, changed: () => void): { focused(): boolean; paint(veiled: boolean): void } {
  let veiled = true;
  const focused = (): boolean => {
    try {
      return storage.getItem(VIEW_KEY) === "whole";
    } catch {
      return remembered;
    }
  };
  const paint = (isVeiled: boolean): void => {
    veiled = isVeiled;
    const whole = focused();
    parts.control.hidden = false;
    parts.step.setAttribute("aria-pressed", String(!whole));
    parts.whole.setAttribute("aria-pressed", String(whole));
    for (const button of [parts.step, parts.whole]) button.setAttribute("aria-disabled", String(!veiled)); // aria-disabled only: the buttons stay in the tab order and say why they are off
    parts.reason.hidden = veiled;
    parts.reason.textContent = veiled ? "" : parts.control.dataset.noVeil ?? "";
  };
  const choose = (whole: boolean): void => {
    if (!veiled) return;
    try {
      storage.setItem(VIEW_KEY, whole ? "whole" : "step");
    } catch {
      remembered = whole; // the page's variable holds it
    }
    paint(veiled);
    changed();
  };
  parts.step.onclick = () => choose(false);
  parts.whole.onclick = () => choose(true);
  return { focused, paint };
}
