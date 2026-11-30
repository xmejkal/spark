// The App shell: the host's tool-result carries the whole show-layout envelope as structuredContent. The App draws it
// with the one walk of screen.ts, or shows the envelope's finding when the call is an error. It calls no tool and sends
// nothing to Claude: Claude reads the text of the answer.
import { findingWords } from "./envelope";
import { McpAppBridge } from "./mcp_app_bridge";
import { sceneOf } from "./scene";
import { open, refuse } from "./screen";

// The envelope's findings, in its own order, are what an error shows. The two sentences below are fallbacks only, for a
// frame that would otherwise be blank: an error result with no finding in it, and a host that never connected.
const bridge = new McpAppBridge(window);
bridge.onError = (e) => console.warn("spark-viewer:", e.message);
let sized = false;
bridge.onToolResult((result) => {
  const envelope = result.structuredContent;
  try {
    if (result.isError) refuse(document, findingWords(envelope) ?? "The call failed and gave no finding.");
    else open(sceneOf(envelope), document);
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
