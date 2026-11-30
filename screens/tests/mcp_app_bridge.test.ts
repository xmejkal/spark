import { expect, test } from "bun:test";
import { McpAppBridge, PROTOCOL } from "../src/mcp_app_bridge";

// A fake host: the App's window.parent. Records what the App sends; `say` posts as the host.
function fake() {
  const sent: any[] = [];
  const listeners: Array<(e: any) => void> = [];
  const parent = { postMessage: (m: unknown) => void sent.push(m) };
  const win = { parent, addEventListener: (_t: "message", fn: (e: any) => void) => void listeners.push(fn) };
  const say = (data: unknown, source: unknown = parent) => listeners.forEach((fn) => fn({ data, source }));
  return { sent, win, say };
}

const GOLDEN = { content: [{ type: "text", text: "the envelope" }], structuredContent: { status: "ok" } };
const INIT = { protocolVersion: PROTOCOL, hostInfo: { name: "fake", version: "1" }, hostCapabilities: {}, hostContext: {} };

async function connected() {
  const f = fake();
  const bridge = new McpAppBridge(f.win, undefined, 50);
  const results: any[] = [];
  bridge.onToolResult((p) => results.push(p));
  const done = bridge.connect();
  f.say({ jsonrpc: "2.0", id: f.sent[0].id, result: INIT });
  await done;
  return { ...f, bridge, results };
}

test("the handshake, in order, then initialized", async () => {
  const f = fake();
  const bridge = new McpAppBridge(f.win, undefined, 50);
  const done = bridge.connect();
  expect(f.sent.length).toBe(1);
  expect(f.sent[0].method).toBe("ui/initialize");
  expect(f.sent[0].jsonrpc).toBe("2.0");
  expect(f.sent[0].params.protocolVersion).toBe("2026-01-26");
  expect(f.sent[0].params.appInfo.name).toBe("spark-viewer");
  expect(f.sent[0].params.appCapabilities).toEqual({});
  f.say({ jsonrpc: "2.0", id: f.sent[0].id, result: INIT });
  expect(((await done) as any).hostInfo.name).toBe("fake");
  expect(f.sent[1]).toEqual({ jsonrpc: "2.0", method: "ui/notifications/initialized" });
  expect(f.sent.length).toBe(2);
});

test("a tool-result reaches its handler, with the structured content", async () => {
  const c = await connected();
  c.say({ jsonrpc: "2.0", method: "ui/notifications/tool-result", params: GOLDEN });
  expect(c.results).toEqual([GOLDEN]);
});

test("noise is ignored: another source, no jsonrpc, host-context-changed, an unknown id", async () => {
  const c = await connected();
  const errors: Error[] = [];
  c.bridge.onError = (e) => errors.push(e);
  c.say({ jsonrpc: "2.0", method: "ui/notifications/tool-result", params: GOLDEN }, {});
  c.say({ method: "ui/notifications/tool-result", params: GOLDEN });
  c.say("text");
  c.say({ jsonrpc: "2.0", method: "ui/notifications/host-context-changed", params: { theme: "light" } });
  c.say({ jsonrpc: "2.0", id: 99, result: {} });
  expect(c.results).toEqual([]);
  expect(errors).toEqual([]);
});

test("a malformed jsonrpc message raises an error", async () => {
  const c = await connected();
  const errors: Error[] = [];
  c.bridge.onError = (e) => errors.push(e);
  c.say({ jsonrpc: "2.0" });
  c.say({ jsonrpc: "1.0", id: 1 });
  expect(errors.length).toBe(2);
});

test("resource-teardown is answered with {} and the same id; an unknown request gets an error", async () => {
  const c = await connected();
  c.say({ jsonrpc: "2.0", id: 7, method: "ui/resource-teardown", params: { reason: "x" } });
  expect(c.sent[2]).toEqual({ jsonrpc: "2.0", id: 7, result: {} });
  c.say({ jsonrpc: "2.0", id: 8, method: "nope" });
  expect(c.sent[3].error.code).toBe(-32601);
});

test("the handshake failing rejects connect", async () => {
  const f = fake();
  const bridge = new McpAppBridge(f.win, undefined, 50);
  const connect = bridge.connect().then(() => "ok", (e: Error) => e.message);
  f.say({ jsonrpc: "2.0", id: f.sent[0].id, error: { code: -1, message: "no" } });
  expect(await connect).toBe("no");
});

test("a host that never answers times out", async () => {
  const f = fake();
  const bridge = new McpAppBridge(f.win, undefined, 20);
  await expect(bridge.connect()).rejects.toThrow("no answer");
});

test("reportSize posts one size-changed with the body's size, then one more only when it changes", async () => {
  const { sent, bridge } = await connected();
  // the body's own height is short by its margins: the root element's is what is reported
  const body = { scrollWidth: 400, scrollHeight: 300.4 };
  const root = { scrollWidth: 400, scrollHeight: 332.4 };
  const doc = { body, documentElement: root };
  let fire = () => {};
  class FakeObserver {
    constructor(cb: () => void) {
      fire = cb;
    }
    observe() {}
  }
  const before = sent.length;
  bridge.reportSize(doc, FakeObserver);
  expect(sent.slice(before)).toEqual([
    { jsonrpc: "2.0", method: "ui/notifications/size-changed", params: { width: 400, height: 333 } },
  ]);
  fire(); // the same size: nothing
  expect(sent.length).toBe(before + 1);
  root.scrollHeight = 500;
  fire();
  expect(sent[sent.length - 1].params).toEqual({ width: 400, height: 500 });
});
