import { McpAppBridge } from "./mcp_app_bridge";
import { shown } from "./player";
import { mount } from "./viewer";

// The App shell: the viewer mock's SVG from the tool-result, Back and Next, and one context text per step.
async function main(): Promise<void> {
  const root = document.getElementById("sheet") as HTMLElement;
  const label = document.getElementById("step") as HTMLElement;
  const bridge = new McpAppBridge(window);
  bridge.onError = (e) => console.warn("spark-screens:", e.message);
  let steps = new Map<number, SVGGElement[]>();
  let numbers: number[] = [];
  let at = 0;

  function render(): void {
    const n = numbers[at];
    const on = new Set(shown(numbers, n));
    for (const [k, groups] of steps) for (const g of groups) g.style.display = on.has(k) ? "" : "none";
    label.textContent = "Step " + n;
    // The whole state, one plain text, the same slot each time.
    bridge.context("The person looks at step " + n + " of the breadboard sheet.").catch((e) => console.warn(e.message));
  }
  const go = (d: number): void => {
    if (!numbers.length) return;
    at = Math.min(numbers.length - 1, Math.max(0, at + d));
    render();
  };

  bridge.on("tool-result", (result) => {
    const svg = result?.structuredContent?.svg;
    if (typeof svg !== "string") return;
    steps = mount(root, svg).steps;
    numbers = [...steps.keys()].sort((a, b) => a - b);
    at = numbers.length - 1;
    if (numbers.length) render();
  });
  document.getElementById("back")?.addEventListener("click", () => go(-1));
  document.getElementById("next")?.addEventListener("click", () => go(1));
  document.addEventListener("keydown", (e) => {
    if (e.key === "ArrowLeft") go(-1);
    if (e.key === "ArrowRight") go(1);
  });
  await bridge.connect();
}

main().catch((e) => {
  (document.getElementById("step") as HTMLElement).textContent = "Not connected: " + e.message;
});
