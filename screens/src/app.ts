// The App shell: the host's tool-result carries the whole show-layout, edit-layout or edit-layout-preview envelope as structuredContent. The
// App draws it with the one walk of screen.ts (a move's preview, P1504, opens on the last step with its marks; an unkept one says Preview and keeps its strip on every step, P1594), or shows the envelope's finding when the call is an error. It calls no tool yet: it
// holds a runner (McpHostRunner, P1575) for the buttons of P1577, available only when the host announced serverTools. It tells
// Claude a pick of a part (ui/update-model-context, through a ContextSink), and nothing else unless the person presses
// Tell Claude; Claude reads the text of the answer.
import { HostContextSink } from "./context_sink";
import { findingWords, isRefusedMove, previewOf } from "./envelope";
import { McpAppBridge } from "./mcp_app_bridge";
import { McpHostRunner } from "./operation_runner";
import { sceneOf } from "./scene";
import { open, refuse } from "./screen";

// The envelope's findings, in its own order, are what an error shows. The two sentences below are fallbacks only, for a
// frame that would otherwise be blank: an error result with no finding in it, and a host that never connected.
const bridge = new McpAppBridge(window);
bridge.onError = (e) => console.warn("spark-viewer:", e.message);
let sized = false;
const sink = new HostContextSink(bridge);
const runner = new McpHostRunner(bridge, ["edit-layout-preview", "show-layout"]); // the reads only; // reads the bridge's capabilities when asked: false until connect has the host's answer
let drawn = false;
bridge.onToolResult((result) => {
  if (drawn) sink.tell(""); // a new picture has no pick: Claude keeps no pick of the old one
  drawn = true;
  const envelope = result.structuredContent;
  try {
    if (result.isError) refuse(document, findingWords(envelope) ?? "The call failed and gave no finding.");
    else if (isRefusedMove(envelope)) refuse(document, findingWords(envelope) ?? "The move was refused and gave no finding.");
    else open(sceneOf(envelope), document, { sink, send: (text) => bridge.sendMessage(text), runner }, previewOf(envelope));
  } catch (e) {
    refuse(document, e instanceof Error ? e.message : String(e));
  }
  // The frame's size: told once after the first render, and again whenever the content changes size.
  if (!sized) {
    sized = true;
    bridge.reportSize(document, () => window.innerWidth);
  }
});
bridge.connect().catch((e: Error) => {
  refuse(document, "Not connected: " + e.message);
  if (!sized) {
    sized = true;
    bridge.reportSize(document, () => window.innerWidth);
  }
});
