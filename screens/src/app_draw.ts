// What the App does with each answer, apart from the host and the page (P1579 review): `AppDrawer.draw` shows a tool-result or a revalidated
// scene, and says to the revalidator what is on screen. Only a show-layout scene is tracked, never a move's preview or a written edit; a
// revalidated redraw stays on the step the person is at and does not clear Claude's pick (telling Claude of a redraw is P1578's); `connectApp`
// hands the host's tool-result to `draw` and the call's arguments to the revalidator. The seams (open, refuse) are injected for a test.
import { findingWords, isRefusedMove, previewOf } from "./envelope";
import type { ToolResult } from "./mcp_app_bridge";
import type { Tracker } from "./revalidator";
import { sceneOf } from "./scene";
import type { Host, open as openScene, refuse as refuseScene } from "./screen";

const isObject = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null;

export interface AppDrawerDeps {
  doc: Document;
  host: Host;
  revalidator: Tracker;
  open: typeof openScene;
  refuse: typeof refuseScene;
  tell: (text: string) => void; // the pick of the old picture is gone: Claude's context keeps none
  afterDraw: () => void; // the frame's size
}

export class AppDrawer {
  private drawn = false;
  private stepNow: () => number = () => 1; // the step the open walk is at

  constructor(private d: AppDrawerDeps) {}

  draw(result: ToolResult, revalidated = false): void {
    if (this.drawn && !revalidated) this.d.tell("");
    this.drawn = true;
    const envelope = result.structuredContent;
    this.d.revalidator.untrack(); // a preview, a written edit or a refusal is asked for nothing
    try {
      if (result.isError) this.d.refuse(this.d.doc, findingWords(envelope) ?? "The call failed and gave no finding.");
      else if (isRefusedMove(envelope)) this.d.refuse(this.d.doc, findingWords(envelope) ?? "The move was refused and gave no finding.");
      else {
        const scene = sceneOf(envelope);
        this.stepNow = this.d.open(scene, this.d.doc, this.d.host, previewOf(envelope), revalidated ? this.stepNow() : null);
        if (isObject(envelope) && envelope.op === "show-layout") this.d.revalidator.track(scene.fingerprint);
      }
    } catch (e) {
      this.d.refuse(this.d.doc, e instanceof Error ? e.message : String(e));
    }
    this.d.afterDraw();
  }

  // The words of a revalidation that could not run: shown as any refusal is. The revalidator keeps asking (it dropped the fingerprint itself).
  refusal(words: string): void {
    this.d.refuse(this.d.doc, words);
  }
}

// What connectApp needs of the bridge and of the revalidator: tests pass fakes.
export interface AppBridge {
  onToolResult(handler: (result: ToolResult) => void): void;
  onToolInput(handler: (args: Record<string, unknown>) => void): void;
}

export function connectApp(bridge: AppBridge, drawer: AppDrawer, revalidator: { use(args: Record<string, unknown>): void }): void {
  bridge.onToolInput((args) => revalidator.use(args));
  bridge.onToolResult((result) => drawer.draw(result, false));
}
