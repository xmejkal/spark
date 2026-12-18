import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { McpAppBridge, PROTOCOL } from "../src/mcp_app_bridge";
import { McpHostRunner, type ToolBridge } from "../src/operation_runner";
import { sceneOf } from "../src/scene";

const preview = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "edit-layout-preview.answer.json"), "utf8"));

const runnerOf = (bridge: ToolBridge) => new McpHostRunner(bridge, ["edit-layout-preview", "show-layout", "x"]);

test("through the real bridge and a fake host: the preview's answer comes back and the viewer's walk draws it", async () => {
  const sent: any[] = [];
  const listeners: Array<(e: any) => void> = [];
  const parent = { postMessage: (m: unknown) => void sent.push(m) };
  const say = (data: unknown) => listeners.forEach((fn) => fn({ data, source: parent }));
  const bridge = new McpAppBridge({ parent, addEventListener: (_t, fn) => void listeners.push(fn) }, undefined, 50);
  const done = bridge.connect();
  say({ jsonrpc: "2.0", id: sent[0].id, result: { protocolVersion: PROTOCOL, hostCapabilities: { serverTools: {} } } });
  await done;
  const runner = runnerOf(bridge);
  expect(runner.available()).toBe(true);
  const run = runner.run("edit-layout-preview", { project: "/p", part: "LedRed5mm", pin: "A", hole: "19b.f" });
  expect(sent[2].method).toBe("tools/call");
  expect(sent[2].params.name).toBe("edit-layout-preview");
  say({ jsonrpc: "2.0", id: sent[2].id, result: { content: [{ type: "text", text: "t" }], structuredContent: preview } });
  const result = await run;
  expect(result.ok).toBe(true);
  if (result.ok) expect(sceneOf(result.structured).svg?.startsWith("<svg ")).toBe(true);
});
