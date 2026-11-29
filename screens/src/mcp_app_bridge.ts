// The App side of MCP Apps (protocol 2026-01-26) by hand: JSON-RPC 2.0 over window.parent.postMessage.
// Spike P1302. Messages: ui/initialize, ui/notifications/initialized, tool-input, tool-result, tools/call,
// ui/update-model-context, ui/resource-teardown.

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
  resolve(value: any): void;
  reject(error: Error): void;
  timer: ReturnType<typeof setTimeout>;
}

type Handler = (params: any) => void;

export class McpAppBridge {
  private nextId = 1;
  private pending = new Map<number, Pending>();
  private handlers = new Map<string, Handler>();
  private ready: Promise<void>;
  private markReady!: () => void;
  private failReady!: (error: Error) => void;
  onError: (error: Error) => void = () => {};

  constructor(
    private win: Win,
    private appInfo = { name: "spark-screens", version: "0.1.0" },
    private timeoutMs = 30000,
  ) {
    this.ready = new Promise((resolve, reject) => {
      this.markReady = resolve;
      this.failReady = reject;
    });
    this.ready.catch(() => {});
    win.addEventListener("message", (event) => this.receive(event));
  }

  // Register before connect, or the first result can be lost.
  on(method: "tool-input" | "tool-result", handler: Handler): void {
    this.handlers.set("ui/notifications/" + method, handler);
  }

  async connect(): Promise<unknown> {
    try {
      const result = await this.request("ui/initialize", {
        appInfo: this.appInfo,
        appCapabilities: {},
        protocolVersion: PROTOCOL,
      });
      this.notify("ui/notifications/initialized");
      this.markReady();
      return result;
    } catch (error) {
      this.failReady(error as Error);
      throw error;
    }
  }

  // A tools/call; it waits for the handshake's end, and has its own timeout.
  async run(op: string, values: Record<string, unknown> = {}): Promise<ToolResult> {
    await this.ready;
    return this.request("tools/call", { name: op, arguments: values });
  }

  // The whole state each time: the host keeps only the last one.
  async context(text: string): Promise<void> {
    await this.ready;
    await this.request("ui/update-model-context", { content: [{ type: "text", text }] });
  }

  private request(method: string, params: unknown): Promise<any> {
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

  private notify(method: string): void {
    this.send({ jsonrpc: "2.0", method });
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
      else this.handlers.get(m.method)?.(m.params);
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

  // A request from the host: teardown gets {}, any other method is unknown.
  private answer(m: any): void {
    if (m.method === "ui/resource-teardown") this.send({ jsonrpc: "2.0", id: m.id, result: {} });
    else this.send({ jsonrpc: "2.0", id: m.id, error: { code: -32601, message: "method not found" } });
  }
}
