// The App shell: the host's tool-result carries the whole show-layout, edit-layout or edit-layout-preview envelope as structuredContent. The
// App draws it with the one walk of screen.ts (a move's preview, P1504, opens on the last step with its marks; an unkept one says Preview and keeps its strip on every step, P1594), or shows the envelope's finding when the call is an error. It calls no tool but show-layout, to ask
// whether a scene it drew is still current (SceneRevalidator, P1579, with `seen`, while the view shows). Its runner (McpHostRunner, P1575) is
// also for the buttons of P1577, available only when the host announced serverTools. It tells
// Claude a pick of a part (ui/update-model-context, through a ContextSink), and nothing else unless the person presses
// Tell Claude; Claude reads the text of the answer.
import { HostContextSink } from "./context_sink";
import { findingWords, isRefusedMove, previewOf } from "./envelope";
import { McpAppBridge, type ToolResult } from "./mcp_app_bridge";
import { McpHostRunner } from "./operation_runner";
import { SceneRevalidator } from "./revalidator";
import { sceneOf } from "./scene";
import { open, refuse } from "./screen";

// The envelope's findings, in its own order, are what an error shows. The two sentences below are fallbacks only, for a
// frame that would otherwise be blank: an error result with no finding in it, and a host that never connected.
const isObject = (v: unknown): v is Record<string, unknown> => typeof v === "object" && v !== null;
const bridge = new McpAppBridge(window);
bridge.onError = (e) => console.warn("spark-viewer:", e.message);
let sized = false;
const sink = new HostContextSink(bridge);
const runner = new McpHostRunner(bridge, ["edit-layout-preview", "show-layout"]); // the reads only; // reads the bridge's capabilities when asked: false until connect has the host's answer
let drawn = false;
let stepNow: () => number = () => 1; // the step the open walk is at
// A show-layout App asks again whether its layout is current (P1579): focus, visible and every 30 s. A new scene is drawn on the step the person is at.
const revalidator = new SceneRevalidator(runner, (envelope) => draw({ structuredContent: envelope }, true));
bridge.onToolInput((args) => revalidator.use(args));
revalidator.watch(window, (fn, ms) => void setInterval(fn, ms), document);

function draw(result: ToolResult, revalidated: boolean): void {
  if (drawn) sink.tell(""); // a new picture has no pick: Claude keeps no pick of the old one
  drawn = true;
  const envelope = result.structuredContent;
  revalidator.hold(null); // only a drawn show-layout scene is revalidated: a preview or a written edit holds no fingerprint
  try {
    if (result.isError) refuse(document, findingWords(envelope) ?? "The call failed and gave no finding.");
    else if (isRefusedMove(envelope)) refuse(document, findingWords(envelope) ?? "The move was refused and gave no finding.");
    else {
      const scene = sceneOf(envelope);
      stepNow = open(scene, document, { sink, send: (text) => bridge.sendMessage(text), runner }, previewOf(envelope), revalidated ? stepNow() : null);
      revalidator.hold(isObject(envelope) && envelope.op === "show-layout" ? scene.fingerprint : null);
    }
  } catch (e) {
    refuse(document, e instanceof Error ? e.message : String(e));
  }
  // The frame's size: told once after the first render, and again whenever the content changes size.
  if (!sized) {
    sized = true;
    bridge.reportSize(document, () => window.innerWidth);
  }
}
bridge.onToolResult((result) => draw(result, false));
bridge.connect().catch((e: Error) => {
  refuse(document, "Not connected: " + e.message);
  if (!sized) {
    sized = true;
    bridge.reportSize(document, () => window.innerWidth);
  }
});
