// spark's half beside the platform's web_bridge.ts (swap 58): the browser's host of `python -m spark_mcp --web --project P` (P1687).
// With a `surface` in the query, connect asks the journey to open show-layout on it, as the Home button does (P1980); with none it
// opens no board. `progress` is the build's stage rows (P1700), one GET of the server's /progress.
// story: story-whole-journey-in-the-browser
import type { HostBridge } from "./host_bridge";
import { McpAppBridge, type Win } from "./mcp_app_bridge";
import { WebBridge, type WebWin } from "./web_bridge";

export class SparkWebBridge extends WebBridge {
  async connect(): Promise<unknown> {
    await super.connect();
    const surface = new URLSearchParams(this.win.location.search).get("surface");
    if (!surface) return { board: false };
    return { board: false, open: { tool: "show-layout", values: { surface } } };
  }

  // The build's stage rows (P1700): `{state, stages}` as the server says it. A refusal throws.
  progress(): Promise<unknown> {
    return this.getJson("/progress");
  }
}

// The host of spark's page: a browser's page gets spark's own bridge, a card's frame the platform's McpAppBridge.
export type SparkHost = HostBridge & { progress?(): Promise<unknown> };
export function chooseSparkBridge(win: Win & WebWin): SparkHost {
  return (win.parent as unknown) === win ? new SparkWebBridge(win) : new McpAppBridge(win);
}
