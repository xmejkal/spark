// The browser's host (P1687): the server's `--web` serves the built page at `/` and its tools at /mcp, stateless and JSON. The bridge
// speaks MCP tools/call with one fetch per call (the answer is an event stream, a run's progress notes first), with the token of that start, which arrives in the address's fragment: kept in
// sessionStorage (a reload keeps it), and the fragment cleared. The page draws its screens from the server's own tool list (`listTools`).
// It tells Claude nothing: there is no Claude in a browser.
import type { ToolCall, ToolResult } from "./mcp_app_bridge";
import type { ListedTool } from "./tool_screen";

export const TOKEN_KEY = "spark-token";
// The Accept of the Streamable HTTP transport. No MCP-Protocol-Version header goes with it: the MCP Apps version (PROTOCOL) is no
// transport version, and the server answers it 400.
export const ACCEPT = "application/json, text/event-stream";

type Answer = { ok: boolean; status: number; json(): Promise<unknown>; headers?: { get(name: string): string | null }; body?: ReadableStream<Uint8Array> | null };
type Frame = { result?: unknown; error?: { message?: string }; id?: unknown; method?: string; params?: { message?: string } };

// The frames of an event stream: each progress note goes to `heard`, and the frame with the request's `id` ends it.
async function streamed(body: ReadableStream<Uint8Array>, id: number, heard: (said: string) => void): Promise<Frame> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let held = "";
  for (;;) {
    const { done, value } = await reader.read();
    held += decoder.decode(value, { stream: !done });
    const events = held.split(/\r?\n\r?\n/);
    held = events.pop()!;
    for (const event of events) {
      const data = event.split(/\r?\n/).filter((line) => line.startsWith("data:")).map((line) => line.slice(5)).join("\n").trim();
      if (data === "") continue; // a ping
      const frame = JSON.parse(data) as Frame;
      if (frame.method === "notifications/progress") heard(frame.params?.message ?? "");
      else if (frame.id === id) {
        void reader.cancel();
        return frame;
      }
    }
    if (done) throw new Error("the stream ended with no answer");
  }
}

// What the bridge needs of a window: tests pass a fake.
export interface WebWin {
  location: { hash: string; search: string; pathname: string };
  history: { replaceState(data: unknown, unused: string, url: string): void };
  sessionStorage: { getItem(key: string): string | null; setItem(key: string, value: string): void };
  fetch(url: string, init: { method: string; headers: Record<string, string>; body?: string }): Promise<Answer>;
}

export class WebBridge {
  private token: string | null = null;
  private nextId = 1;
  private handler: (result: ToolResult) => void = () => {};
  private inputHandler: (args: Record<string, unknown>) => void = () => {};
  onError: (error: Error) => void = () => {};

  // `win` is protected so that an app's own bridge, which extends this one, reads its address and its server through it.
  constructor(protected win: WebWin) {}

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
    if (!this.token) throw new Error("no token. Open the full address with its #token: the one a start in your own terminal prints, or the one in the file of --url-file");
    return {};
  }

  // The server's tools, as `tools/list` answers them: the one list the journey's screens are drawn from. A refusal throws.
  async listTools(): Promise<ListedTool[]> {
    const frame = (await this.post("tools/list", {})) as { result?: { tools?: ListedTool[] } };
    return frame.result?.tools ?? [];
  }

  // One GET of a path of the app's own server with the bearer, its JSON as the server says it: for what an app serves beside /mcp,
  // such as a run's state after a reload. No token, or an HTTP refusal, throws.
  async getJson(path: string): Promise<unknown> {
    if (this.token === null) throw new Error("not connected");
    const answer = await this.win.fetch(path, { method: "GET", headers: { Authorization: "Bearer " + this.token } });
    if (!answer.ok) throw new Error(path + ": HTTP " + answer.status);
    return answer.json();
  }

  // One JSON-RPC POST to /mcp with the bearer; an HTTP refusal, a JSON-RPC error or no result throws.
  private async post(method: string, params: Record<string, unknown>, label = method, heard?: (said: string) => void): Promise<Frame> {
    if (this.token === null) throw new Error("not connected");
    const id = this.nextId++;
    const answer = await this.win.fetch("/mcp", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: ACCEPT, Authorization: "Bearer " + this.token },
      body: JSON.stringify({ jsonrpc: "2.0", id, method, params: heard ? { ...params, _meta: { progressToken: id } } : params }),
    });
    if (!answer.ok) throw new Error(label + ": HTTP " + answer.status);
    const stream = answer.headers?.get("content-type")?.startsWith("text/event-stream") && answer.body;
    const frame = stream ? await streamed(stream, id, heard ?? (() => {})) : ((await answer.json()) as Frame | null);
    if (!frame || frame.error || !frame.result) throw new Error(label + ": " + (frame?.error?.message ?? "no result"));
    return frame;
  }

  hostCan(name: string): boolean {
    return name === "serverTools" && this.token !== null;
  }

  // One tool call: a refused request (no token, an HTTP error, a JSON-RPC error, no answer) is a refusal of this call alone; a tool's
  // own isError result is an answer, as McpAppBridge's.
  async callTool(name: string, args: Record<string, unknown>, heard?: (said: string) => void): Promise<ToolCall> {
    if (this.token === null) return { answered: false, refusal: "not connected" };
    try {
      const frame = await this.post("tools/call", { name, arguments: args }, "tools/call " + name, heard);
      return { answered: true, result: frame.result as ToolResult };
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
