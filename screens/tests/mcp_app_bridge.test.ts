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

test("a tool-input reaches its handler with the call's arguments, and one with no arguments gives an empty object (P1579)", async () => {
  const c = await connected();
  const inputs: any[] = [];
  c.bridge.onToolInput((args) => inputs.push(args));
  c.say({ jsonrpc: "2.0", method: "ui/notifications/tool-input", params: { arguments: { project: "/p", holes: "all" } } });
  c.say({ jsonrpc: "2.0", method: "ui/notifications/tool-input", params: {} });
  c.say({ jsonrpc: "2.0", method: "ui/notifications/tool-input", params: { arguments: { project: "/p" } } }, {});
  expect(inputs).toEqual([{ project: "/p", holes: "all" }, {}]);
  expect(c.results).toEqual([]);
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

test("reportSize reports the content's height, not the frame's, and a smaller content sends a smaller height", async () => {
  const { sent, bridge } = await connected();
  // a root element as Chrome lays it out: its height is never less than the frame's (1113), unless max-content is set
  const frame = 1113;
  let content = 332.4;
  const style = { height: "" };
  const root = {
    style,
    getBoundingClientRect: () => ({ height: style.height === "max-content" ? content : Math.max(frame, content) }),
  };
  const doc = { body: {}, documentElement: root };
  let fire = () => {};
  const watched: unknown[] = [];
  class FakeObserver {
    constructor(cb: () => void) {
      fire = cb;
    }
    observe(t: unknown) {
      watched.push(t);
    }
  }
  const before = sent.length;
  bridge.reportSize(doc, () => 400.2, FakeObserver);
  expect(sent.slice(before)).toEqual([
    { jsonrpc: "2.0", method: "ui/notifications/size-changed", params: { width: 401, height: 333 } },
  ]);
  expect(style.height).toBe(""); // restored
  expect(watched).toEqual([root, doc.body]);
  fire(); // the same size: nothing
  expect(sent.length).toBe(before + 1);
  content = 120;
  fire();
  expect(sent[sent.length - 1].params).toEqual({ width: 401, height: 120 });
});

// P1483: the App's two messages to the host, ui/message (Tell Claude) and ui/update-model-context (the pick).
test("sendMessage asks the host for a user message with the text, and is true when the host answers", async () => {
  const c = await connected();
  const sent = c.bridge.sendMessage("Picked LedRed5mm");
  expect(c.sent[2]).toEqual({
    jsonrpc: "2.0", id: c.sent[2].id, method: "ui/message",
    params: { role: "user", content: [{ type: "text", text: "Picked LedRed5mm" }] },
  });
  c.say({ jsonrpc: "2.0", id: c.sent[2].id, result: {} });
  expect(await sent).toBe(true);
});

test("updateContext asks the host to update the model's context with the text, and an empty text clears it", async () => {
  const c = await connected();
  const sent = c.bridge.updateContext("Picked LedRed5mm");
  expect(c.sent[2]).toEqual({
    jsonrpc: "2.0", id: c.sent[2].id, method: "ui/update-model-context",
    params: { content: [{ type: "text", text: "Picked LedRed5mm" }] },
  });
  c.say({ jsonrpc: "2.0", id: c.sent[2].id, result: {} });
  expect(await sent).toBe(true);
  void c.bridge.updateContext("");
  expect(c.sent[3].params).toEqual({ content: [] });
});

test("neither message goes out before connect has the host's answer", async () => {
  const f = fake();
  const bridge = new McpAppBridge(f.win, undefined, 50);
  expect(await bridge.sendMessage("x")).toBe(false);
  expect(await bridge.updateContext("x")).toBe(false);
  expect(f.sent).toEqual([]);
});

test("a host that refuses a message gives false and an error to onError, and never throws", async () => {
  const c = await connected();
  const errors: Error[] = [];
  c.bridge.onError = (e) => errors.push(e);
  const sent = c.bridge.sendMessage("x");
  c.say({ jsonrpc: "2.0", id: c.sent[2].id, error: { code: -32601, message: "method not found" } });
  expect(await sent).toBe(false);
  const told = c.bridge.updateContext("x");
  c.say({ jsonrpc: "2.0", id: c.sent[3].id, error: { code: -32000, message: "no" } });
  expect(await told).toBe(false);
  expect(errors.map((e) => e.message)).toEqual(["method not found", "no"]);
});

test("a host that never answers a message times out to false, and never throws", async () => {
  const c = await connected();
  c.bridge.onError = () => {};
  expect(await c.bridge.sendMessage("x")).toBe(false);
});

// P1575: what the host can do (its capabilities at ui/initialize), the ping, and the App's one call, tools/call.
async function connectedWith(hostCapabilities: unknown) {
  const f = fake();
  const bridge = new McpAppBridge(f.win, undefined, 50);
  const done = bridge.connect();
  f.say({ jsonrpc: "2.0", id: f.sent[0].id, result: { ...INIT, hostCapabilities } });
  await done;
  return { ...f, bridge };
}

test("hostCan is true only for a capability the host announced as an object", async () => {
  expect((await connectedWith({})).bridge.hostCan("serverTools")).toBe(false);
  expect((await connectedWith({ serverTools: {} })).bridge.hostCan("serverTools")).toBe(true);
  expect((await connectedWith({ serverTools: { listChanged: true } })).bridge.hostCan("serverTools")).toBe(true);
  expect((await connectedWith({ serverTools: true })).bridge.hostCan("serverTools")).toBe(false);
  expect((await connectedWith({ serverTools: null })).bridge.hostCan("serverTools")).toBe(false);
  expect((await connectedWith(undefined)).bridge.hostCan("serverTools")).toBe(false);
  expect((await connectedWith("serverTools")).bridge.hostCan("serverTools")).toBe(false);
  expect((await connectedWith({ openLinks: {} })).bridge.hostCan("serverTools")).toBe(false);
});

test("hostCan is false before connect", () => {
  expect(new McpAppBridge(fake().win).hostCan("serverTools")).toBe(false);
});

test("a ping from the host is answered with {} and the same id, and an unknown request is still an error", async () => {
  const c = await connected();
  c.say({ jsonrpc: "2.0", id: "p1", method: "ping" });
  expect(c.sent[2]).toEqual({ jsonrpc: "2.0", id: "p1", result: {} });
  c.say({ jsonrpc: "2.0", id: 9, method: "nope" });
  expect(c.sent[3].error.code).toBe(-32601);
});

test("a host with no serverTools still takes Tell Claude's message and the pick: the fallback of a button needs no server tool", async () => {
  const c = await connectedWith({});
  void c.bridge.sendMessage("Picked R1");
  expect(c.sent[2].method).toBe("ui/message");
  void c.bridge.updateContext("Picked R1");
  expect(c.sent[3].method).toBe("ui/update-model-context");
});

test("callTool asks the host for tools/call with the name and the arguments, and returns the tool's result", async () => {
  const c = await connectedWith({ serverTools: {} });
  const called = c.bridge.callTool("edit-layout-preview", { project: "/p", part: "R1" });
  expect(c.sent[2]).toEqual({
    jsonrpc: "2.0", id: c.sent[2].id, method: "tools/call",
    params: { name: "edit-layout-preview", arguments: { project: "/p", part: "R1" } },
  });
  c.say({ jsonrpc: "2.0", id: c.sent[2].id, result: GOLDEN });
  expect(await called).toEqual({ answered: true, result: GOLDEN });
});

test("a tool's own error is an answer, not a refusal: its isError result comes back whole", async () => {
  const c = await connectedWith({ serverTools: {} });
  const called = c.bridge.callTool("x", {});
  const bad = { isError: true, content: [], structuredContent: { problems: [{ sentence: "no" }] } };
  c.say({ jsonrpc: "2.0", id: c.sent[2].id, result: bad });
  expect(await called).toEqual({ answered: true, result: bad });
});

test("no tools/call goes out before connect, or when the host announced no serverTools", async () => {
  const f = fake();
  const early = new McpAppBridge(f.win, undefined, 50);
  expect((await early.callTool("x", {})).answered).toBe(false);
  expect(f.sent).toEqual([]);
  const c = await connectedWith({});
  const refused = await c.bridge.callTool("x", {});
  expect(refused.answered).toBe(false);
  expect(c.sent.length).toBe(2); // ui/initialize and initialized only
});

test("a host that refuses tools/call, or never answers, is a refusal for that call, reported to onError and never thrown", async () => {
  const c = await connectedWith({ serverTools: {} });
  const errors: Error[] = [];
  c.bridge.onError = (e) => errors.push(e);
  const first = c.bridge.callTool("x", {});
  c.say({ jsonrpc: "2.0", id: c.sent[2].id, error: { code: -32601, message: "method not found" } });
  expect(await first).toEqual({ answered: false, refusal: "method not found" });
  expect((await c.bridge.callTool("x", {})).answered).toBe(false); // times out
  expect(errors.length).toBe(2);
  expect(c.bridge.hostCan("serverTools")).toBe(true); // a refusal counts for that call only
  void c.bridge.callTool("x", {});
  expect(c.sent[c.sent.length - 1].method).toBe("tools/call"); // the next call is asked again
});
