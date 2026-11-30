// The page shell: reads a scene file named by ?scene=, draws it, and walks its steps from step 1. Every step's
// words are the scene's; the page writes none of its own.
import { firstStep, stepFrom, wordsAt } from "./player";
import { sceneOf } from "./scene";
import { mount, show, watch } from "./viewer";

const byId = (id: string): HTMLElement => document.getElementById(id) as HTMLElement;

async function main(): Promise<void> {
  const words = byId("words");
  const name = new URLSearchParams(location.search).get("scene");
  if (name === null) throw new Error("Name a scene file: ?scene=fixtures/<name>.scene.json");
  const url = new URL(name, new URL("../tests/", location.href));
  if (url.origin !== location.origin) throw new Error("The scene file must come from this server.");
  const answer = await fetch(url);
  if (!answer.ok) throw new Error(`${url.pathname}: ${answer.status} ${answer.statusText}`);
  const scene = sceneOf(await answer.json());
  const mounted = mount(byId("sheet"), scene);
  const first = firstStep(scene);
  if (first === null) throw new Error("The scene has no steps.");
  const last = scene.steps[scene.steps.length - 1].number;
  let n = first;
  watch(mounted, scene, (record) => {
    byId("name").textContent = record === null ? "" : JSON.stringify(record);
  });

  function render(): void {
    show(mounted, scene, n);
    words.textContent = wordsAt(scene, n);
    byId("step").textContent = `${n} / ${last}`;
    (byId("back") as HTMLButtonElement).disabled = n === first;
    (byId("next") as HTMLButtonElement).disabled = n === last;
    document.body.dataset.step = String(n);
  }
  const go = (d: number): void => {
    n = stepFrom(scene, n, d);
    render();
  };
  byId("back").addEventListener("click", () => go(-1));
  byId("next").addEventListener("click", () => go(1));
  document.addEventListener("keydown", (e) => {
    if (e.key === "ArrowLeft") go(-1);
    if (e.key === "ArrowRight") go(1);
  });
  render();
}

main().catch((e: unknown) => {
  const words = byId("words");
  words.textContent = e instanceof Error ? e.message : String(e);
  words.classList.add("refused");
});
