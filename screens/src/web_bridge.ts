// The browser's host (P1687): the server's `--web` serves the built page at `/` and its tools at /mcp, stateless and JSON. The bridge
// speaks MCP tools/call with one fetch per call (the answer is an event stream, a run's progress notes first), with the token of that start, which arrives in the address's fragment: kept in
// sessionStorage (a reload keeps it), and the fragment cleared. The page draws its screens from the server's own tool list (`listTools`).
// It tells Claude nothing: there is no Claude in a browser.
import type { ToolCall, ToolResult } from "./mcp_app_bridge";
import type { ListedTool } from "./tool_screen";

export const TOKEN_KEY = "spark-token";
// The page has no token, or one that the server no longer takes: the person gives the address again.
export class NoKey extends Error {}
// The token in what a person pasted: the whole address, or the token alone.
export const tokenIn = (pasted: string): string => (pasted.includes("#") ? pasted.slice(pasted.indexOf("#") + 1) : /[:/]/.test(pasted) ? "" : pasted).trim();
// Online, behind sign-in (`--online --page`), the page holds no token: its session cookie goes with each call, to this path.
export const SESSION_PATH = "/page/mcp";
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

type Kept = { getItem(key: string): string | null; setItem(key: string, value: string): void };
// What the bridge needs of a window: tests pass a fake.
export interface WebWin {
  location: { hash: string; search: string; pathname: string };
  document?: { body?: { dataset?: Record<string, string | undefined> } | null };
  history: { replaceState(data: unknown, unused: string, url: string): void };
  sessionStorage: Kept;
  localStorage?: Kept;
  navigator?: { serviceWorker?: { register(path: string): Promise<unknown> } };
  fetch(url: string, init: { method: string; headers: Record<string, string>; body?: string }): Promise<Answer>;
}

export class WebBridge {
  private token: string | null = null;
  private session = false; // online: the server's session cookie stands in for the token
  private store: Kept;
  private nextId = 1;
  private handler: (result: ToolResult) => void = () => {};
  private inputHandler: (args: Record<string, unknown>) => void = () => {};
  onError: (error: Error) => void = () => {};

  // `win` is protected so that an app's own bridge, which extends this one, reads its address and its server through it.
  constructor(protected win: WebWin) {
    this.store = win.sessionStorage;
  }

  onToolResult(handler: (result: ToolResult) => void): void {
    this.handler = handler;
  }

  onToolInput(handler: (args: Record<string, unknown>) => void): void {
    this.inputHandler = handler;
  }

  async connect(): Promise<unknown> {
    if (this.win.document?.body?.dataset?.session === "cookie") {
      this.session = true;
      this.token = "";
      return {};
    }
    const kept = this.win.document?.body?.dataset?.kept !== undefined; // the server keeps its token over restarts, so the page does too
    if (kept) {
      this.store = this.win.localStorage!;
      this.win.navigator?.serviceWorker?.register("/sw.js").catch((e) => this.onError(e as Error)); // it says "not running" when no server answers
    }
    const fromAddress = this.win.location.hash.replace(/^#/, "");
    if (fromAddress !== "") {
      this.store.setItem(TOKEN_KEY, fromAddress);
      this.win.history.replaceState(null, "", this.win.location.pathname + this.win.location.search);
    }
    this.token = this.store.getItem(TOKEN_KEY);
    if (!this.token) throw new NoKey("no token. Open the full address with its #token: the one a start in your own terminal prints, or the one in the file of --url-file");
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
    const answer = await this.win.fetch(path, { method: "GET", headers: this.signed({}) });
    if (!answer.ok) throw new Error(path + ": HTTP " + answer.status);
    return answer.json();
  }

  // One JSON-RPC POST to /mcp with the bearer; an HTTP refusal, a JSON-RPC error or no result throws.
  private async post(method: string, params: Record<string, unknown>, label = method, heard?: (said: string) => void): Promise<Frame> {
    if (this.token === null) throw new Error("not connected");
    const id = this.nextId++;
    const answer = await this.win.fetch(this.session ? SESSION_PATH : "/mcp", {
      method: "POST",
      headers: this.signed({ "Content-Type": "application/json", Accept: ACCEPT }),
      body: JSON.stringify({ jsonrpc: "2.0", id, method, params: heard ? { ...params, _meta: { progressToken: id } } : params }),
    });
    if (this.session && answer.status === 401) throw new Error("you are signed out: reload the page, or close the app and open it again, to sign in");
    if (this.session && answer.status === 503) throw new Error("the app cannot check your sign-in now: try again in a minute");
    if (answer.status === 401) {
      this.store.setItem(TOKEN_KEY, "");
      throw new NoKey(label + ": HTTP 401. The app has a new address: open it again");
    }
    if (!answer.ok) throw new Error(label + ": HTTP " + answer.status);
    const stream = answer.headers?.get("content-type")?.startsWith("text/event-stream") && answer.body;
    const frame = stream ? await streamed(stream, id, heard ?? (() => {})) : ((await answer.json()) as Frame | null);
    if (!frame || frame.error || !frame.result) throw new Error(label + ": " + (frame?.error?.message ?? "no result"));
    return frame;
  }

  // The headers of one call: the bearer, or none online, where the browser sends the session cookie itself.
  private signed(headers: Record<string, string>): Record<string, string> {
    return this.session ? headers : { ...headers, Authorization: "Bearer " + this.token };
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
