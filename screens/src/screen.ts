// The one walk of both shells (the dev page and the MCP App): draw the scene, then Back, Next and the arrow keys from
// step 1. Every step's words are the scene's; a shell writes none of its own. A shell holds the ids sheet, words, step,
// name, back and next.
import { firstStep, lastStep, stepFrom, stepLine, wordsAt } from "./player";
import type { Scene } from "./scene";
import { mount, show, watch } from "./viewer";

const byId = (doc: Document, id: string): HTMLElement => doc.getElementById(id) as HTMLElement;

// Draw `scene` in the shell and open on its first step. Throws a SceneError when the scene cannot be drawn.
export function open(scene: Scene, doc: Document): void {
  const words = byId(doc, "words");
  const mounted = mount(byId(doc, "sheet"), scene);
  const first = firstStep(scene);
  if (first === null) throw new Error("The scene has no steps.");
  const last = lastStep(scene) ?? first;
  let n = first;
  words.classList.remove("refused");
  watch(mounted, scene, (record) => {
    byId(doc, "name").textContent = record === null ? "" : JSON.stringify(record);
  });

  function render(): void {
    show(mounted, scene, n);
    words.textContent = wordsAt(scene, n);
    byId(doc, "step").textContent = stepLine(n, last);
    (byId(doc, "back") as HTMLButtonElement).disabled = n === first;
    (byId(doc, "next") as HTMLButtonElement).disabled = n === last;
    doc.body.dataset.step = String(n);
  }
  const go = (d: number): void => {
    n = stepFrom(scene, n, d);
    render();
  };
  byId(doc, "back").onclick = () => go(-1);
  byId(doc, "next").onclick = () => go(1);
  doc.onkeydown = (e) => {
    if (e.key === "ArrowLeft") go(-1);
    if (e.key === "ArrowRight") go(1);
  };
  render();
}

// Put a refusal's words where the step's words go, never a blank frame.
export function refuse(doc: Document, text: string): void {
  const words = byId(doc, "words");
  words.textContent = text;
  words.classList.add("refused");
}
