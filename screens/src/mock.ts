import { shown } from "./player";
import { mount } from "./viewer";

const FIXTURE = "../tests/fixtures/button-light-xiao.svg";

async function main(): Promise<void> {
  const root = document.getElementById("sheet") as HTMLElement;
  const label = document.getElementById("step") as HTMLElement;
  const text = await (await fetch(FIXTURE)).text();
  const { steps } = mount(root, text);
  const numbers = [...steps.keys()].sort((a, b) => a - b);
  let at = numbers.length - 1;

  function render(): void {
    const n = numbers[at];
    const on = new Set(shown(numbers, n));
    for (const [k, groups] of steps) {
      for (const g of groups) g.style.display = on.has(k) ? "" : "none";
    }
    label.textContent = String(n);
  }
  const go = (d: number): void => {
    at = Math.min(numbers.length - 1, Math.max(0, at + d));
    render();
  };
  document.getElementById("back")?.addEventListener("click", () => go(-1));
  document.getElementById("next")?.addEventListener("click", () => go(1));
  document.addEventListener("keydown", (e) => {
    if (e.key === "ArrowLeft") go(-1);
    if (e.key === "ArrowRight") go(1);
  });
  render();
}

void main();
