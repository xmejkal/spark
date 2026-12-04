// The App shell: the host's tool-result carries the whole show-layout, edit-layout or edit-layout-preview envelope as structuredContent. The
// App draws it with the one walk of screen.ts (a move's preview, P1504, opens on the last step with its marks; an unkept one says Preview and keeps its strip on every step, P1594), or shows the envelope's finding when the call is an error. It calls no tool but show-layout, to ask
// whether a scene it drew is still current (SceneRevalidator, P1579, with `seen`, while the view shows). Its runner (McpHostRunner, P1575) is
// also for the kept-board toggle (P1592) and the buttons of P1577, available only when the host announced serverTools. It tells
// Claude a pick of a part (ui/update-model-context, through a ContextSink), and nothing else unless the person presses
// Tell Claude; Claude reads the text of the answer.
import { HostContextSink } from "./context_sink";
import { AppDrawer, connectApp } from "./app_draw";
import { McpAppBridge } from "./mcp_app_bridge";
import { McpHostRunner } from "./operation_runner";
import { SceneRevalidator } from "./revalidator";
import { open, refuse } from "./screen";

// The envelope's findings, in its own order, are what an error shows (AppDrawer, app_draw.ts). The sentences there and below are fallbacks
// only, for a frame that would otherwise be blank: an error result with no finding in it, and a host that never connected.
const bridge = new McpAppBridge(window);
bridge.onError = (e) => console.warn("spark-viewer:", e.message);
let sized = false;
const sink = new HostContextSink(bridge);
const runner = new McpHostRunner(bridge, ["edit-layout-preview", "show-layout"]); // the reads only; reads the bridge's capabilities when asked: false until connect has the host's answer
// A show-layout App asks again whether its layout is current (P1579): focus, visible and every 30 s. A new scene is drawn on the step the person is at.
const revalidator = new SceneRevalidator(runner, (envelope) => drawer.draw({ structuredContent: envelope }, true), (words) => drawer.refusal(words));
const drawer = new AppDrawer({
  doc: document,
  host: { sink, send: (text) => bridge.sendMessage(text), runner },
  revalidator,
  open,
  refuse,
  kept: document.getElementById("kept"),
  tell: (text) => sink.tell(text),
  afterDraw: () => {
    // The frame's size: told once after the first render, and again whenever the content changes size.
    if (!sized) {
      sized = true;
      bridge.reportSize(document, () => window.innerWidth);
    }
  },
});
connectApp(bridge, drawer, revalidator);
document.getElementById("kept")?.addEventListener("click", () => void drawer.switchBoard());
revalidator.watch(window, (fn, ms) => void setInterval(fn, ms), document);
bridge.connect().catch((e: Error) => {
  refuse(document, "Not connected: " + e.message);
  if (!sized) {
    sized = true;
    bridge.reportSize(document, () => window.innerWidth);
  }
});
