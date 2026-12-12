// The seam under the App (P1687): one HostBridge per host, the union of what the screens ask of a host (ToolBridge for the runner,
// AppBridge for the drawer, ContextBridge for the pick's context), with connect and reportSize. McpAppBridge is Claude Desktop's
// (postMessage), WebBridge a browser's (`python -m spark_mcp --web`, fetch). A port to another host is one more bridge here.
import type { AppBridge } from "./app_draw";
import type { ContextBridge } from "./context_sink";
import { McpAppBridge, type SizedDocument, type Win } from "./mcp_app_bridge";
import type { ToolBridge } from "./operation_runner";
import type { ListedTool } from "./tool_screen";
import { WebBridge, type WebWin } from "./web_bridge";

export interface HostBridge extends ToolBridge, AppBridge, ContextBridge {
  connect(): Promise<unknown>;
  reportSize(doc: SizedDocument, width: () => number): void;
  // Tell Claude (ui/message): only a host with Claude has it (McpAppBridge); a page with none hides the button.
  sendMessage?(text: string): Promise<boolean>;
  // The server's own tool list (P1688): only a browser's page has it (WebBridge); in Claude Desktop the host holds the list.
  listTools?(): Promise<ListedTool[]>;
  // The build's stage rows (P1700): only a browser's page has them (WebBridge, `GET /progress`).
  progress?(): Promise<unknown>;
  onError: (error: Error) => void;
}

// The one place that knows the hosts: a top-level window is a browser's page, a frame is an MCP App's.
export function chooseBridge(win: Win & WebWin): HostBridge {
  return (win.parent as unknown) === win ? new WebBridge(win) : new McpAppBridge(win);
}

// P1730: Python marks the body of the `--web` page (`data-host="page"`); there each `data-on-page` sentence replaces the element's text. P1791: and each
// `data-<key>-on-page` replaces `data-<key>` (the one rule: a key that ends in OnPage sets its stem; a bare `onPage` sets the text).
export function applyPageWords(doc: Pick<Document, "body" | "querySelectorAll">): void {
  if (doc.body.dataset.host !== "page") return;
  // P1967: a style rule for the page keys on this class, so the App's bytes never name the marker.
  doc.body.classList.add("web-page");
  doc.querySelectorAll<HTMLElement>("*").forEach((el) => {
    for (const [key, value] of Object.entries(el.dataset)) {
      if (key === "onPage") el.textContent = value ?? "";
      else if (key.endsWith("OnPage")) el.dataset[key.slice(0, -"OnPage".length)] = value ?? "";
    }
  });
}
