// The browser's host (P1687): `python -m spark_mcp --web --project P` serves this bundle at `/` and the App's tools at /mcp, stateless
// and JSON. The bridge speaks MCP tools/call with one fetch per call, with the token of that start, which arrives in the address's
// fragment: kept in sessionStorage (a reload keeps it), and the fragment cleared. It sends `project: ""`, and the server fills in its
// one project, so the page holds no path. At connect it does what a host does in Claude Desktop: it hands the arguments of show-layout
// (the query's `surface`) and its result to the same two handlers. It tells Claude nothing: there is no Claude in a browser.
import type { ToolCall, ToolResult } from "./mcp_app_bridge";

export const TOKEN_KEY = "spark-token";
// The Accept of the Streamable HTTP transport. No MCP-Protocol-Version header goes with it: the MCP Apps version (PROTOCOL) is no
// transport version, and the server answers it 400.
export const ACCEPT = "application/json, text/event-stream";

type Answer = { ok: boolean; status: number; json(): Promise<unknown> };

// What the bridge needs of a window: tests pass a fake.
export interface WebWin {
  location: { hash: string; search: string; pathname: string };
  history: { replaceState(data: unknown, unused: string, url: string): void };
  sessionStorage: { getItem(key: string): string | null; setItem(key: string, value: string): void };
  fetch(url: string, init: { method: string; headers: Record<string, string>; body: string }): Promise<Answer>;
}

export class WebBridge {
  private token: string | null = null;
  private nextId = 1;
  private handler: (result: ToolResult) => void = () => {};
  private inputHandler: (args: Record<string, unknown>) => void = () => {};
  onError: (error: Error) => void = () => {};

  constructor(private win: WebWin) {}

  onToolResult(handler: (result: ToolResult) => void): void {
    this.handler = handler;
  }

  onToolInput(handler: (args: Record<string, unknown>) => void): void {
    this.inputHandler = handler;
  }

  async connect(): Promise<unknown> {
    const fromAddress = this.win.location.hash.replace(/^#/, "");
    if (fromAddress !== "") {
      this.win.sessionStorage.setItem(TOKEN_KEY, fromAddress);
      this.win.history.replaceState(null, "", this.win.location.pathname + this.win.location.search);
    }
    this.token = this.win.sessionStorage.getItem(TOKEN_KEY);
    if (!this.token) throw new Error("no token: open the address that python -m spark_mcp --web printed");
    const surface = new URLSearchParams(this.win.location.search).get("surface");
    const args: Record<string, unknown> = surface ? { project: "", surface } : { project: "" };
    this.inputHandler(args);
    const call = await this.callTool("show-layout", args);
    if (!call.answered) throw new Error(call.refusal);
    this.handler(call.result);
    return {};
  }

  hostCan(name: string): boolean {
    return name === "serverTools" && this.token !== null;
  }

  // One tool call: a refused request (no token, an HTTP error, a JSON-RPC error, no answer) is a refusal of this call alone; a tool's
  // own isError result is an answer, as McpAppBridge's.
  async callTool(name: string, args: Record<string, unknown>): Promise<ToolCall> {
    if (this.token === null) return { answered: false, refusal: "not connected" };
    try {
      const answer = await this.win.fetch("/mcp", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: ACCEPT, Authorization: "Bearer " + this.token },
        body: JSON.stringify({ jsonrpc: "2.0", id: this.nextId++, method: "tools/call", params: { name, arguments: args } }),
      });
      if (!answer.ok) throw new Error("tools/call " + name + ": HTTP " + answer.status);
      const frame = (await answer.json()) as { result?: ToolResult; error?: { message?: string } } | null;
      if (!frame || frame.error || !frame.result) throw new Error("tools/call " + name + ": " + (frame?.error?.message ?? "no result"));
      return { answered: true, result: frame.result };
    } catch (e) {
      const error = e instanceof Error ? e : new Error(String(e));
      this.onError(error);
      return { answered: false, refusal: error.message };
    }
  }

  updateContext(_text: string): Promise<boolean> {
    return Promise.resolve(false);
  }

  // A page in its own tab sizes itself.
  reportSize(): void {}
}
