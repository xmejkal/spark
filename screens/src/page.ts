// The dev shell: reads a scene file named by ?scene= and hands it to the one walk of screen.ts.
import { previewOf } from "./envelope";
import { open, refuse } from "./screen";
import { sceneOf } from "./scene";

async function main(): Promise<void> {
  const name = new URLSearchParams(location.search).get("scene");
  if (name === null) throw new Error("Name a scene file: ?scene=fixtures/<name>.scene.json");
  const url = new URL(name, new URL("../tests/", location.href));
  if (url.origin !== location.origin) throw new Error("The scene file must come from this server.");
  const answer = await fetch(url);
  if (!answer.ok) throw new Error(`${url.pathname}: ${answer.status} ${answer.statusText}`);
  const found = await answer.json();
  open(sceneOf(found), document, {}, previewOf(found)); // an edit-layout answer with a preview opens on the finished board, marked
}

main().catch((e: unknown) => refuse(document, e instanceof Error ? e.message : String(e)));
