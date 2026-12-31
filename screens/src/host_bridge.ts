// The seam under the App (P1687): one HostBridge per host, the union of what the screens ask of a host (ToolBridge for the runner,
// AppBridge for what the host sends, ContextBridge for the context), with connect and reportSize. McpAppBridge is Claude Desktop's
// (postMessage), WebBridge a browser's (`--web`, fetch). A port to another host is one more bridge here.
import type { ContextBridge } from "./context_sink";
import { McpAppBridge, type AppBridge, type AppTool, type Picture, type SizedDocument, type Win } from "./mcp_app_bridge";
import type { ToolBridge } from "./operation_runner";
import type { ListedTool } from "./tool_screen";
import { isObj } from "./view_parts";
import { WebBridge, type WebWin } from "./web_bridge";

export interface HostBridge extends ToolBridge, AppBridge, ContextBridge {
  connect(): Promise<unknown>;
  reportSize(doc: SizedDocument, width: () => number): () => void; // gives a call that says the size at once, for a card that is out of sight
  // Tell Claude (ui/message): only a host with Claude has it (McpAppBridge); a page with none hides the button.
  sendMessage?(text: string): Promise<boolean>;
  // A link and a file through the host: only a card has them (McpAppBridge), as its frame blocks both; a browser's page opens them itself.
  openLink?(url: string): Promise<boolean>;
  downloadFile?(file: { name: string; type: string; base64: string }): Promise<boolean>;
  // What else only a card has (mcp_app_bridge.ts says each): a picture for the model, more room, the host's words on itself, the model's
  // typing, a stopped call, the end of the card, and tools of the card's own.
  updateContext(text: string, picture?: Picture): Promise<boolean>;
  requestDisplayMode?(mode: string): Promise<string | null>;
  hostCapabilities?: Record<string, unknown>;
  hostContext?: Record<string, unknown>;
  hostInfo?: Record<string, unknown>;
  displayModes?: readonly string[];
  onToolInputPartial?(handler: (args: Record<string, unknown>) => void): void;
  onToolCancelled?(handler: (reason: string) => void): void;
  onTeardown?(handler: () => void): void;
  onSignedOut?: (says: string) => void; // the person ended the session of this browser, or it ran out
  provideTools?(tools: readonly AppTool[]): void;
  // The chat's theme and styles: only a card has them.
  onHostContext?(handler: (context: unknown) => void): void;
  // The server's own tool list (P1688): only a browser's page has it (WebBridge); in Claude Desktop the host holds the list.
  listTools?(): Promise<ListedTool[]>;
  onError: (error: Error) => void;
}

// The one place that knows the hosts: a top-level window is a browser's page, and so is one that says it is, such as a page that is the whole app
// (`platform_base.in_page`) and stands in a frame. Any other frame is an MCP App's,
// also when another site puts the page of a server in one: its buttons do nothing there.
export function chooseBridge(win: Win & WebWin): HostBridge {
  return (win.parent as unknown) === win || win.document?.body?.dataset?.whole === "yes" ? new WebBridge(win) : new McpAppBridge(win);
}

// What the chat says of its looks, put on the page's root: `data-theme`, its style variables, and the safe area as `--safe-<side>`.
export function applyHostContext(root: { dataset: Record<string, string | undefined>; style: { setProperty(name: string, value: string): void } }, said: unknown): void {
  if (!isObj(said)) return;
  if (typeof said.displayMode === "string") root.dataset.displayMode = said.displayMode; // a style may use the room of `fullscreen`
  if (said.theme === "light" || said.theme === "dark") root.dataset.theme = said.theme;
  const variables = isObj(said.styles) && isObj(said.styles.variables) ? said.styles.variables : {};
  for (const [name, value] of Object.entries(variables)) if (name.startsWith("--") && typeof value === "string") root.style.setProperty(name, value);
  const insets = isObj(said.safeAreaInsets) ? said.safeAreaInsets : {};
  for (const [side, size] of Object.entries(insets)) if (typeof size === "number") root.style.setProperty("--safe-" + side, size + "px");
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
