// The dev shell: reads a scene file named by ?scene= and hands it to the one walk of screen.ts.
// ?answers=e9=fixtures/a.json,*=fixtures/b.json (P1636) gives the page a runner for the drag, for the Chrome check only: a dry run through a
// pad (or, on a breadboard, to a hole or a jumper's first hole) answers with that file, else the `*` file (spark's own answers, written by
// tests/test_screens_contract.py), and a drop opens the answer. ?holes=fixtures/c.scene.json (P1637) is the breadboard's every hole, as show-layout's holes "all".
import { previewOf } from "./move_envelope";
import type { OperationRunner, RunResult } from "./operation_runner";
import { open, refuse } from "./screen";
import type { Host } from "./screen";
import { sceneOf } from "./scene";

const sameOrigin = (name: string): URL => {
  const url = new URL(name, new URL("../tests/", location.href));
  if (url.origin !== location.origin) throw new Error("The file must come from this server.");
  return url;
};

async function load(name: string): Promise<Record<string, unknown>> {
  const url = sameOrigin(name);
  const answer = await fetch(url);
  if (!answer.ok) throw new Error(`${url.pathname}: ${answer.status} ${answer.statusText}`);
  return answer.json();
}

// The runner of the dev page: answers `edit-layout-preview` from the files ?answers= names, by the call's through pad.
function pageRunner(list: string): OperationRunner {
  const files = new Map(list.split(",").map((pair) => pair.split("=", 2) as [string, string]));
  return {
    available: () => true,
    onChanged: () => {},
    async run(op: string, values: Record<string, unknown>): Promise<RunResult> {
      const where = values.through ?? values.hole ?? (values.holes as string[] | undefined)?.[0];
      const file = files.get(String(where)) ?? files.get("*");
      if (op !== "edit-layout-preview" || file === undefined) return { ok: false, refused: true, finding: null };
      return { ok: true, structured: await load(file), text: "" };
    },
  };
}

async function main(): Promise<void> {
  const params = new URLSearchParams(location.search);
  const name = params.get("scene");
  if (name === null) throw new Error("Name a scene file: ?scene=fixtures/<name>.scene.json");
  const found = await load(name);
  const answers = params.get("answers");
  const host: Host = {};
  if (answers) {
    host.runner = pageRunner(answers);
    const every = params.get("holes");
    host.drag = {
      project: () => "dev",
      settings: () => ({}),
      preview: (envelope) => open(sceneOf(envelope), document, host, previewOf(envelope)),
      holes: every ? async () => (sceneOf(await load(every)).holes ?? []) : undefined,
      told: (words) => void (document.body.dataset.told = words), // the dev page has no Claude: the line a host would get is shown to the check
    };
  }
  open(sceneOf(found), document, host, previewOf(found)); // an edit-layout answer with a preview opens on the finished board, marked
}

main().catch((e: unknown) => refuse(document, e instanceof Error ? e.message : String(e)));
