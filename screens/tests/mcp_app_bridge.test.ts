import { expect, test } from "bun:test";
import { McpAppBridge, PROTOCOL } from "../src/mcp_app_bridge";

// A fake host: the App's window.parent. Records what the App sends; `say` posts as the host.
function fake() {
  const sent: any[] = [];
  const listeners: Array<(e: any) => void> = [];
  const parent = { postMessage: (m: unknown) => void sent.push(m) };
  const win = { parent, addEventListener: (_t: "message", fn: (e: any) => void) => void listeners.push(fn) };
  const say = (data: unknown, source: unknown = parent) => listeners.forEach((fn) => fn({ data, source }));
  const tick = () => new Promise((r) => setTimeout(r, 0));
  return { sent, win, say, tick };
}

const GOLDEN = { content: [{ type: "text", text: "a mock" }], structuredContent: { svg: "<svg/>" } };
const INIT = {
  protocolVersion: PROTOCOL,
  hostInfo: { name: "fake", version: "1" },
  hostCapabilities: { serverTools: {}, updateModelContext: {} },
  hostContext: { theme: "dark" },
};

async function connected(timeoutMs = 50) {
  const f = fake();
  const bridge = new McpAppBridge(f.win, undefined, timeoutMs);
  const inputs: any[] = [];
  const results: any[] = [];
  bridge.on("tool-input", (p) => inputs.push(p));
  bridge.on("tool-result", (p) => results.push(p));
  const done = bridge.connect();
  f.say({ jsonrpc: "2.0", id: f.sent[0].id, result: INIT });
  await done;
  return { ...f, bridge, inputs, results };
}

test("the handshake, in order, and nothing else before initialized", async () => {
  const f = fake();
  const bridge = new McpAppBridge(f.win, undefined, 50);
  const done = bridge.connect();
  expect(f.sent.length).toBe(1);
  expect(f.sent[0].method).toBe("ui/initialize");
  expect(f.sent[0].jsonrpc).toBe("2.0");
  expect(f.sent[0].params.protocolVersion).toBe("2026-01-26");
  expect(f.sent[0].params.appInfo.name).toBe("spark-screens");
  expect(f.sent[0].params.appCapabilities).toEqual({});
  let ran = false;
  const call = bridge.run("show-breadboard-mock").then((r) => ((ran = true), r));
  await f.tick();
  expect(f.sent.length).toBe(1); // the call waits
  f.say({ jsonrpc: "2.0", id: f.sent[0].id, result: INIT });
  expect(((await done) as any).hostInfo.name).toBe("fake");
  expect(f.sent[1]).toEqual({ jsonrpc: "2.0", method: "ui/notifications/initialized" });
  await f.tick();
  expect(f.sent[2].method).toBe("tools/call");
  expect(f.sent[2].params).toEqual({ name: "show-breadboard-mock", arguments: {} });
  expect(ran).toBe(false);
  f.say({ jsonrpc: "2.0", id: f.sent[2].id, result: GOLDEN });
  expect(await call).toEqual(GOLDEN);
});

test("tool-input then tool-result reach their handlers", async () => {
  const c = await connected();
  c.say({ jsonrpc: "2.0", method: "ui/notifications/tool-input", params: { arguments: {} } });
  c.say({ jsonrpc: "2.0", method: "ui/notifications/tool-result", params: GOLDEN });
  expect(c.inputs).toEqual([{ arguments: {} }]);
  expect(c.results).toEqual([GOLDEN]);
});

test("a tools/call error answer rejects", async () => {
  const c = await connected();
  const call = c.bridge.run("x");
  await c.tick();
  c.say({ jsonrpc: "2.0", id: c.sent[2].id, error: { code: -32000, message: "denied" } });
  await expect(call).rejects.toThrow("denied");
});

test("a tools/call that nobody answers times out", async () => {
  const c = await connected(20);
  await expect(c.bridge.run("x")).rejects.toThrow("no answer");
});

test("context sends the whole text each time", async () => {
  const c = await connected();
  const one = c.bridge.context("The person looks at step 1 of the breadboard sheet.");
  await c.tick();
  expect(c.sent[2].method).toBe("ui/update-model-context");
  expect(c.sent[2].params.content).toEqual([{ type: "text", text: "The person looks at step 1 of the breadboard sheet." }]);
  c.say({ jsonrpc: "2.0", id: c.sent[2].id, result: {} });
  await one;
  const two = c.bridge.context("The person looks at step 2 of the breadboard sheet.");
  await c.tick();
  c.say({ jsonrpc: "2.0", id: c.sent[3].id, error: { code: -32000, message: "Context update denied" } });
  await expect(two).rejects.toThrow("denied");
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

test("the handshake failing rejects connect and run", async () => {
  const f = fake();
  const bridge = new McpAppBridge(f.win, undefined, 50);
  const done = bridge.connect();
  const call = bridge.run("x").then(() => "ok", (e: Error) => e.message);
  const connect = done.then(() => "ok", (e: Error) => e.message);
  f.say({ jsonrpc: "2.0", id: f.sent[0].id, error: { code: -1, message: "no" } });
  expect(await connect).toBe("no");
  expect(await call).toBe("no");
});
