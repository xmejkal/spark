// The browser's host (P1687): the server's `--web` serves the built page at `/` and its tools at /mcp, stateless and JSON. The bridge
// speaks MCP tools/call with one fetch per call (the answer is an event stream, a run's progress notes first), with the token of that start, which arrives in the address's fragment: kept in
// sessionStorage (a reload keeps it), and the fragment cleared. The page draws its screens from the server's own tool list (`listTools`).
// It tells Claude nothing, because there is no Claude in a browser. Only a page that is the whole app can ask one (`askClaude`) and say what "this" is (`tellClaude`).
import { ChangeLine, TOLD_META, type Heard } from "./changes";
import type { NoReply, Picture, ToolCall, ToolResult } from "./mcp_app_bridge";
import type { ListedTool } from "./tool_screen";

export const TOKEN_KEY = "spark-token";
// A refusal that the person can do something about: `says` is their sentence, and the message is for the console.
class ForPerson extends Error {
  constructor(message: string, readonly says = message) {
    super(message);
  }
}
// The page has no token, or one that the server no longer takes: the person gives the address again.
export class NoKey extends ForPerson {
  readonly why = "signed out";
}
// Online, behind sign-in: the server does not know this browser any more.
class SignedOut extends ForPerson {
  readonly why = "signed out";
}
// Nobody answered: the computer sleeps, the network is away, or the proxy in front finds no app behind it. `says` when the server had words for it.
class NoAnswer extends Error {
  readonly why = "no answer";
  constructor(message: string, readonly says?: string) {
    super(message);
  }
}
const PROXY_FINDS_NOBODY = [502, 503, 504];
// The token in what a person pasted: the whole address, or the token alone.
export const tokenIn = (pasted: string): string => (pasted.includes("#") ? pasted.slice(pasted.indexOf("#") + 1) : /[:/]/.test(pasted) ? "" : pasted).trim();
// Online, behind sign-in (`--online --page`), the page holds no token: its session cookie goes with each call, to this path.
export const SESSION_PATH = "/page/mcp";
// The Accept of the Streamable HTTP transport. No MCP-Protocol-Version header goes with it: the MCP Apps version (PROTOCOL) is no
// transport version, and the server answers it 400.
export const ACCEPT = "application/json, text/event-stream";

type Answer = { ok: boolean; status: number; json(): Promise<unknown>; headers?: { get(name: string): string | null }; body?: ReadableStream<Uint8Array> | null };
type Frame = { result?: unknown; error?: { message?: string }; id?: unknown; method?: string; params?: { message?: string; cursor?: string | null; truncated?: boolean } };
// What a post may want beside its answer: each message that comes before it, more headers, and an end from here.
type Extra = { note?: (frame: Frame) => void; headers?: Record<string, string>; stop?: AbortSignal; silentMs?: number };

// The stream of MCP Events that tells the page of a change, and the protocol that it needs (platform_base/server/mcp_events.py).
const EVENTS = "io.modelcontextprotocol/events", EVENTS_VERSION = "2026-07-28", EVENT = "notifications/events/", CHANGED = "app.changed";

// The frames of an event stream: each message goes to `note`, and the frame with the request's `id` ends it.
async function streamed(body: ReadableStream<Uint8Array>, id: number, note: (frame: Frame) => void, alive: () => void): Promise<Frame> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let held = "";
  for (;;) {
    const { done, value } = await reader.read().catch((e) => {
      throw new NoAnswer(e instanceof Error ? e.message : String(e)); // the connection broke on the way
    });
    alive();
    held += decoder.decode(value, { stream: !done });
    const events = held.split(/\r?\n\r?\n/);
    held = events.pop()!;
    for (const event of events) {
      const data = event.split(/\r?\n/).filter((line) => line.startsWith("data:")).map((line) => line.slice(5)).join("\n").trim();
      if (data === "") continue; // a ping
      const frame = JSON.parse(data) as Frame;
      if (frame.id === id) {
        void reader.cancel();
        return frame;
      }
      note(frame);
    }
    if (done) throw new NoAnswer("the stream ended with no answer");
  }
}

type Kept = { getItem(key: string): string | null; setItem(key: string, value: string): void };
// What the bridge needs of a window: tests pass a fake.
export interface WebWin {
  location: { hash: string; search: string; pathname: string };
  document?: { body?: { dataset?: Record<string, string | undefined> } | null };
  history: { replaceState(data: unknown, unused: string, url: string): void };
  askClaude?(words: string): Promise<boolean>; // a page that is the whole app asks the person's Claude itself (platform_base/in_page/boot.js)
  tellClaude?(text: string): void; // and lets it know what "this" is, as a chat does
  sessionStorage: Kept;
  localStorage?: Kept;
  navigator?: { serviceWorker?: { register(path: string): Promise<unknown> } };
  fetch(url: string, init: { method: string; headers: Record<string, string>; body?: string; signal?: AbortSignal }): Promise<Answer>;
}

export class WebBridge {
  private token: string | null = null;
  private session = false; // online: the server's session cookie stands in for the token
  private store: Kept;
  private nextId = 1;
  private told: ReadonlySet<string> = new Set(); // the tools whose every change the line tells
  readonly changes = new ChangeLine((cursor, heard, stop) => this.listen(cursor, heard, stop), (tool) => this.told.has(tool));
  silentMs = 120_000; // how long a call waits with no sign of life from the server. A long run is not cut: the server sends a ping each 15 seconds
  private handler: (result: ToolResult) => void = () => {};
  private inputHandler: (args: Record<string, unknown>) => void = () => {};
  onError: (error: Error) => void = () => {};
  onSignedOut: (says: string) => void = () => {};
  sendMessage?: (words: string) => Promise<boolean>; // only where a page can ask Claude

  // `win` is protected so that an app's own bridge, which extends this one, reads its address and its server through it.
  constructor(protected win: WebWin) {
    this.store = win.sessionStorage;
    if (win.askClaude) this.sendMessage = (words) => win.askClaude!(words);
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
    const tools = frame.result?.tools ?? [];
    this.told = new Set(tools.filter((tool) => tool._meta?.[TOLD_META]).map((tool) => tool.name));
    return tools;
  }

  // One GET of a path of the app's own server with the bearer, its JSON as the server says it: for what an app serves beside /mcp,
  // such as a run's state after a reload. No token, or an HTTP refusal, throws.
  async getJson(path: string): Promise<unknown> {
    if (this.token === null) throw new Error("not connected");
    const answer = await this.win.fetch(path, { method: "GET", headers: this.signed({}) });
    if (!answer.ok) throw new Error(path + ": HTTP " + answer.status);
    return answer.json();
  }

  // One stream of MCP Events, which tells that the app's data changed. It ends when it breaks, when the server ends it, or by `stop`.
  private listen(cursor: string | null, heard: Heard, stop: AbortSignal): Promise<unknown> {
    const _meta = { "io.modelcontextprotocol/protocolVersion": EVENTS_VERSION, "io.modelcontextprotocol/clientCapabilities": { extensions: { [EVENTS]: {} } } };
    return this.post("events/stream", { name: CHANGED, cursor, _meta }, CHANGED, {
      headers: { "MCP-Protocol-Version": EVENTS_VERSION, "Mcp-Method": "events/stream", "Mcp-Name": CHANGED },
      note: ({ method, params }) => method?.startsWith(EVENT) && heard(method.slice(EVENT.length), params?.cursor ?? null, params?.truncated === true),
      stop,
      silentMs: 45_000, // three beats of the server
    });
  }

  // One JSON-RPC POST to /mcp with the bearer; an HTTP refusal, a JSON-RPC error or no result throws, and so does a server that falls silent.
  private async post(method: string, params: Record<string, unknown>, label = method, extra: Extra = {}): Promise<Frame> {
    if (this.token === null) throw new Error("not connected");
    extra.stop?.throwIfAborted();
    const quiet = new AbortController();
    let timer: ReturnType<typeof setTimeout>;
    const alive = (): void => {
      clearTimeout(timer);
      timer = setTimeout(() => quiet.abort(new Error("no sign of life")), extra.silentMs ?? this.silentMs);
    };
    alive();
    extra.stop?.addEventListener("abort", () => quiet.abort(extra.stop!.reason));
    try {
      return await this.asked(method, params, label, extra, quiet.signal, alive);
    } finally {
      clearTimeout(timer!);
    }
  }

  private async asked(method: string, params: Record<string, unknown>, label: string, extra: Extra, signal: AbortSignal, alive: () => void): Promise<Frame> {
    const id = this.nextId++;
    const answer = await this.win.fetch(this.session ? SESSION_PATH : "/mcp", {
      method: "POST",
      headers: this.signed({ "Content-Type": "application/json", Accept: ACCEPT, ...extra.headers }),
      body: JSON.stringify({ jsonrpc: "2.0", id, method, params: extra.note && !params._meta ? { ...params, _meta: { progressToken: id } } : params }),
      signal,
    }).catch((e) => {
      throw new NoAnswer(e instanceof Error ? e.message : String(e));
    });
    if (this.session && answer.status === 401) {
      const out = new SignedOut("You are signed out: reload the page, or close the app and open it again, to sign in.");
      this.onSignedOut(out.says ?? out.message);
      throw out;
    }
    if (this.session && answer.status === 503) {
      const says = "The app cannot check your sign-in now: try again in a minute.";
      throw new NoAnswer(says, says);
    }
    if (answer.status === 401) {
      this.store.setItem(TOKEN_KEY, "");
      const says = "The app was started again and has a new address: open that one, such as by its new QR code.";
      throw new NoKey(label + ": HTTP 401. " + says, says);
    }
    if (PROXY_FINDS_NOBODY.includes(answer.status)) throw new NoAnswer(label + ": HTTP " + answer.status);
    if (!answer.ok) throw new Error(label + ": HTTP " + answer.status);
    const stream = answer.headers?.get("content-type")?.startsWith("text/event-stream") && answer.body;
    const frame = stream ? await streamed(stream, id, extra.note ?? (() => {}), alive) : ((await answer.json()) as Frame | null);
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
      const frame = await this.post("tools/call", { name, arguments: args }, "tools/call " + name, heard && { note: ({ method, params }) => method === "notifications/progress" && heard(params?.message ?? "") });
      return { answered: true, result: frame.result as ToolResult };
    } catch (e) {
      const error = e instanceof Error ? e : new Error(String(e));
      this.onError(error);
      const told = error instanceof ForPerson || error instanceof NoAnswer ? error : null;
      const why: NoReply | undefined = error instanceof NoKey || error instanceof SignedOut || error instanceof NoAnswer ? error.why : undefined;
      return { answered: false, refusal: error.message, ...(told?.says && { says: told.says }), ...(why && { why }) };
    }
  }

  updateContext(text: string, picture?: Picture): Promise<boolean> {
    if (picture || !this.win.tellClaude) return Promise.resolve(false); // as in a card whose host takes no picture: nothing is sent
    this.win.tellClaude(text);
    return Promise.resolve(true);
  }

  // A page in its own tab sizes itself.
  reportSize(): () => void { return () => {}; }
}
