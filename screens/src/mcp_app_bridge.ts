// The App side of MCP Apps (protocol 2026-01-26) by hand: JSON-RPC 2.0 over window.parent.postMessage. It does what
// a screen needs and no more: ui/initialize, ui/notifications/initialized, the tool-result and the tool-input the host sends, the size
// of the document (ui/notifications/size-changed), the teardown and the host's ping. It tells Claude two things, each
// only when the person acts (P1483): the context, by ui/update-model-context, and "Tell Claude", by ui/message. A link and a file go
// through the host too (ui/open-link, ui/download-file), as the frame's sandbox blocks both. Claude reads the
// text of the tool's answer as before. It keeps the host's capabilities (hostCan) and makes one more call, tools/call
// (callTool, P1575), only when the host announced serverTools; the OperationRunner of operation_runner.ts is its one user.

export const PROTOCOL = "2026-01-26";

export interface ToolResult {
  content?: Array<{ type: string; text?: string }>;
  structuredContent?: Record<string, unknown>;
  isError?: boolean;
}

// What the bridge needs of a window: tests pass a fake.
export interface Win {
  parent: { postMessage(message: unknown, target: string): void };
  addEventListener(type: "message", fn: (event: { data: unknown; source: unknown }) => void): void;
}

interface Pending {
  resolve(value: unknown): void;
  reject(error: Error): void;
  timer: ReturnType<typeof setTimeout> | undefined; // none for a request that waits on the person
}

// What reportSize needs of the document (its root element holds the body's margins), and of a ResizeObserver: tests pass fakes.
export interface SizedDocument {
  documentElement: { style: { height: string }; getBoundingClientRect(): { height: number } };
  body: unknown;
}
type ObserverCtor = new (callback: () => void) => { observe(target: Element): void };

// The answer of one callTool: the tool's own result, or the host's refusal of this call (its words are for the log, never the person's).
export type ToolCall = { answered: true; result: ToolResult } | { answered: false; refusal: string };

// What an app takes from its host: the tool call that opened it, and its result.
export interface AppBridge {
  onToolResult(handler: (result: ToolResult) => void): void;
  onToolInput(handler: (args: Record<string, unknown>) => void): void;
}

type Handler = (params: ToolResult) => void;
type InputHandler = (args: Record<string, unknown>) => void;

const argumentsOf = (params: unknown): Record<string, unknown> => {
  const found = (params as { arguments?: unknown } | null)?.arguments;
  return typeof found === "object" && found !== null && !Array.isArray(found) ? (found as Record<string, unknown>) : {};
};

export class McpAppBridge {
  private nextId = 1;
  private connected = false;
  private hostCapabilities: Record<string, unknown> = {};
  private pending = new Map<number, Pending>();
  private handler: Handler = () => {};
  private inputHandler: InputHandler = () => {};
  private contextHandler: (context: unknown) => void = () => {};
  onError: (error: Error) => void = () => {};

  constructor(
    private win: Win,
    private appInfo = { name: "spark-viewer", version: "0.1.0" },
    private timeoutMs = 30000,
  ) {
    win.addEventListener("message", (event) => this.receive(event));
  }

  // Register before connect, or the first result can be lost.
  onToolResult(handler: Handler): void {
    this.handler = handler;
  }

  // The arguments of the tool call that opened this App (ui/notifications/tool-input, P1579): the host sends them after `initialized`,
  // so the App can ask the same Operation again. A message with no arguments gives {}.
  onToolInput(handler: InputHandler): void {
    this.inputHandler = handler;
  }

  // The host's theme, style variables and safe area (hostContext): once at connect, then each change.
  onHostContext(handler: (context: unknown) => void): void {
    this.contextHandler = handler;
  }

  async connect(): Promise<unknown> {
    const result = await this.request("ui/initialize", {
      appInfo: this.appInfo,
      appCapabilities: {},
      protocolVersion: PROTOCOL,
    });
    const announced = (result as { hostCapabilities?: unknown } | null)?.hostCapabilities;
    this.hostCapabilities = typeof announced === "object" && announced !== null && !Array.isArray(announced) ? (announced as Record<string, unknown>) : {};
    this.connected = true;
    this.contextHandler((result as { hostContext?: unknown } | null)?.hostContext);
    this.send({ jsonrpc: "2.0", method: "ui/notifications/initialized" });
    return result;
  }

  // Tell Claude: one message as the person's own (ui/message). True when the host took it; false before connect, and when the host
  // refuses or does not answer (the error goes to onError, nothing throws).
  sendMessage(text: string): Promise<boolean> {
    return this.ask("ui/message", { role: "user", content: [{ type: "text", text }] });
  }

  // The model's context (ui/update-model-context): each call replaces the last, and an empty text clears it.
  updateContext(text: string): Promise<boolean> {
    return this.ask("ui/update-model-context", { content: text === "" ? [] : [{ type: "text", text }] });
  }

  // Open a link in the person's browser (ui/open-link): a card's frame has no popups, so a plain link does nothing there. False when the
  // host announced no openLinks, or refused.
  openLink(url: string): Promise<boolean> {
    return this.hostCan("openLinks") ? this.ask("ui/open-link", { url }, null) : Promise.resolve(false); // the host may ask first: no limit
  }

  // Save a file (ui/download-file, the spec's draft after 2026-01-26): a card's frame has no downloads, so a link's download does
  // nothing there, and says nothing. False when the host announced no downloadFile, or refused.
  downloadFile(file: { name: string; type: string; base64: string }): Promise<boolean> {
    if (!this.hostCan("downloadFile") || typeof file.name !== "string") return Promise.resolve(false);
    const resource = { uri: "file:///" + encodeURIComponent(file.name), mimeType: file.type, blob: file.base64 }; // the name stays one path segment
    return this.ask("ui/download-file", { contents: [{ type: "resource", resource }] }, null); // the host asks the person first: no limit
  }

  // Whether the host announced a capability at ui/initialize (an object under its name). False before connect.
  hostCan(name: string): boolean {
    const found = this.hostCapabilities[name];
    return typeof found === "object" && found !== null;
  }

  // The App's one tool call (P1575): tools/call, only when the host announced serverTools. A host that refuses or does not answer
  // is a refusal of this call alone (the error goes to onError, nothing throws, and the next call asks again); a tool's own
  // isError result is an answer, handed back whole for the caller to tell from a refusal.
  async callTool(name: string, args: Record<string, unknown>): Promise<ToolCall> {
    if (!this.connected) return { answered: false, refusal: "not connected" };
    if (!this.hostCan("serverTools")) return { answered: false, refusal: "the host announced no serverTools" };
    const sent = await this.safe("tools/call", { name, arguments: args });
    return sent.ok ? { answered: true, result: (sent.result ?? {}) as ToolResult } : { answered: false, refusal: sent.error.message };
  }

  // A host that turns a message down may answer with isError and no error.
  // `timeoutMs` null: no limit, for a request that waits on the person's answer in a host dialog.
  private async ask(method: string, params: unknown, timeoutMs: number | null = this.timeoutMs): Promise<boolean> {
    if (!this.connected) return false;
    const sent = await this.safe(method, params, timeoutMs);
    return sent.ok && (sent.result as { isError?: unknown } | null)?.isError !== true;
  }

  // The one request that never throws: its error goes to onError and comes back as a value.
  private async safe(method: string, params: unknown, timeoutMs: number | null = this.timeoutMs): Promise<{ ok: true; result: unknown } | { ok: false; error: Error }> {
    try {
      return { ok: true, result: await this.request(method, params, timeoutMs) };
    } catch (e) {
      const error = e instanceof Error ? e : new Error(String(e));
      this.onError(error);
      return { ok: false, error };
    }
  }

  private request(method: string, params: unknown, timeoutMs: number | null = this.timeoutMs): Promise<unknown> {
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      const timer = timeoutMs === null ? undefined : setTimeout(() => {
        this.pending.delete(id);
        reject(new Error(method + ": no answer in " + timeoutMs + " ms"));
      }, timeoutMs);
      this.pending.set(id, { resolve, reject, timer });
      this.send({ jsonrpc: "2.0", id, method, params });
    });
  }

  private send(message: unknown): void {
    this.win.parent.postMessage(message, "*");
  }

  private receive(event: { data: unknown; source: unknown }): void {
    if (event.source !== this.win.parent) return;
    const m = event.data as any;
    if (!m || typeof m !== "object" || !("jsonrpc" in m)) return;
    if (m.jsonrpc !== "2.0") {
      this.onError(new Error("bad jsonrpc version"));
      return;
    }
    const hasId = typeof m.id === "number" || typeof m.id === "string";
    if (typeof m.method === "string") {
      if (hasId) this.answer(m);
      else if (m.method === "ui/notifications/tool-result") this.handler(m.params);
      else if (m.method === "ui/notifications/tool-input") this.inputHandler(argumentsOf(m.params));
      else if (m.method === "ui/notifications/host-context-changed") this.contextHandler(m.params);
    } else if (hasId && ("result" in m || "error" in m)) {
      const p = this.pending.get(m.id);
      if (!p) return; // an id we do not know
      this.pending.delete(m.id);
      clearTimeout(p.timer);
      if (m.error) p.reject(new Error(m.error.message ?? "error " + m.error.code));
      else p.resolve(m.result);
    } else {
      this.onError(new Error("malformed message"));
    }
  }

  // Tell the host the document's size, so it sizes the frame: once now, and again whenever the content's size changes.
  // The same size is never sent twice. As the ext-apps SDK does (setupSizeChangedNotifications): the root element is
  // set to max-content for the read, because its height is never less than the frame's own, and the frame could then
  // never shrink; the root element holds the body's margins, which the body's own height leaves out.
  reportSize(doc: SizedDocument, width: () => number, observe: ObserverCtor | undefined = globalThis.ResizeObserver): void {
    let last = "";
    const report = (): void => {
      const root = doc.documentElement;
      const before = root.style.height;
      root.style.height = "max-content";
      const height = Math.ceil(root.getBoundingClientRect().height);
      root.style.height = before;
      const size = { width: Math.ceil(width()), height };
      const key = size.width + "x" + size.height;
      if (key === last) return;
      last = key;
      this.send({ jsonrpc: "2.0", method: "ui/notifications/size-changed", params: size });
    };
    report();
    if (observe) {
      const watcher = new observe(report);
      watcher.observe(doc.documentElement as unknown as Element);
      watcher.observe(doc.body as unknown as Element);
    }
  }

  // A request from the host: teardown and ping get {}, any other method is unknown.
  private answer(m: any): void {
    if (m.method === "ui/resource-teardown" || m.method === "ping") this.send({ jsonrpc: "2.0", id: m.id, result: {} });
    else this.send({ jsonrpc: "2.0", id: m.id, error: { code: -32601, message: "method not found" } });
  }
}
