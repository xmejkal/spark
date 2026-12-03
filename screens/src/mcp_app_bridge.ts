// The App side of MCP Apps (protocol 2026-01-26) by hand: JSON-RPC 2.0 over window.parent.postMessage. It does what
// the viewer needs and no more: ui/initialize, ui/notifications/initialized, the tool-result the host sends, the size
// of the document (ui/notifications/size-changed) and the teardown. The App calls no tool. It tells Claude two things, each
// only when the person acts (P1483): the pick, by ui/update-model-context, and "Tell Claude", by ui/message. Claude reads the
// text of the tool's answer as before.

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
  timer: ReturnType<typeof setTimeout>;
}

// What reportSize needs of the document (its root element holds the body's margins), and of a ResizeObserver: tests pass fakes.
export interface SizedDocument {
  documentElement: { style: { height: string }; getBoundingClientRect(): { height: number } };
  body: unknown;
}
type ObserverCtor = new (callback: () => void) => { observe(target: Element): void };

type Handler = (params: ToolResult) => void;

export class McpAppBridge {
  private nextId = 1;
  private connected = false;
  private pending = new Map<number, Pending>();
  private handler: Handler = () => {};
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

  async connect(): Promise<unknown> {
    const result = await this.request("ui/initialize", {
      appInfo: this.appInfo,
      appCapabilities: {},
      protocolVersion: PROTOCOL,
    });
    this.connected = true;
    this.send({ jsonrpc: "2.0", method: "ui/notifications/initialized" });
    return result;
  }

  // Tell Claude: one message as the person's own (ui/message). True when the host took it; false before connect, and when the host
  // refuses or does not answer (the error goes to onError, nothing throws).
  sendMessage(text: string): Promise<boolean> {
    return this.ask("ui/message", { role: "user", content: [{ type: "text", text }] });
  }

  // The pick, as the model's context (ui/update-model-context): each call replaces the last, and an empty text clears it.
  updateContext(text: string): Promise<boolean> {
    return this.ask("ui/update-model-context", { content: text === "" ? [] : [{ type: "text", text }] });
  }

  private async ask(method: string, params: unknown): Promise<boolean> {
    if (!this.connected) return false;
    try {
      await this.request(method, params);
      return true;
    } catch (e) {
      this.onError(e instanceof Error ? e : new Error(String(e)));
      return false;
    }
  }

  private request(method: string, params: unknown): Promise<unknown> {
    const id = this.nextId++;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        this.pending.delete(id);
        reject(new Error(method + ": no answer in " + this.timeoutMs + " ms"));
      }, this.timeoutMs);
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

  // A request from the host: teardown gets {}, any other method is unknown.
  private answer(m: any): void {
    if (m.method === "ui/resource-teardown") this.send({ jsonrpc: "2.0", id: m.id, result: {} });
    else this.send({ jsonrpc: "2.0", id: m.id, error: { code: -32601, message: "method not found" } });
  }
}
