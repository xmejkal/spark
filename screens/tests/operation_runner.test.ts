import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { McpAppBridge, PROTOCOL } from "../src/mcp_app_bridge";
import { FakeOperationRunner, McpHostRunner, resultOf, type ToolBridge } from "../src/operation_runner";
import { sceneOf } from "../src/scene";

const preview = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "edit-layout-preview.answer.json"), "utf8"));

const runnerOf = (bridge: ToolBridge) => new McpHostRunner(bridge, ["edit-layout-preview", "show-layout", "x"]);

// A bridge that answers each call from a function.
const bridgeOf = (can: boolean, answer: ToolBridge["callTool"]): ToolBridge => ({ hostCan: () => can, callTool: answer });

test("the host runner runs an Operation by name and hands back the whole envelope and the text", async () => {
  const seen: unknown[] = [];
  const runner = runnerOf(bridgeOf(true, async (name, args) => {
    seen.push([name, args]);
    return { answered: true, result: { content: [{ type: "text", text: "one" }, { type: "text", text: "two" }], structuredContent: preview } };
  }));
  const result = await runner.run("edit-layout-preview", { project: "/p" });
  expect(seen).toEqual([["edit-layout-preview", { project: "/p" }]]);
  expect(result).toEqual({ ok: true, structured: preview, text: "one\ntwo" });
});

test("an Operation's own error is not a refusal: its finding is the envelope's words", async () => {
  const envelope = { status: "could-not-run", problems: [], unchecked: [{ sentence: "no layout", fix: "build first" }] };
  const runner = runnerOf(bridgeOf(true, async () => ({ answered: true, result: { isError: true, structuredContent: envelope } })));
  expect(await runner.run("edit-layout-preview", {})).toEqual({ ok: false, refused: false, finding: "no layout. Build first.", structured: envelope }); // P1691: the envelope comes along
  const bare = runnerOf(bridgeOf(true, async () => ({ answered: true, result: { isError: true } })));
  expect(await bare.run("x", {})).toEqual({ ok: false, refused: false, finding: null });
});

test("a host that refuses the call (a tool hidden from an App, no answer) is a refusal that reaches the caller", async () => {
  const runner = runnerOf(bridgeOf(true, async () => ({ answered: false, refusal: "tool not visible to the app" })));
  expect(await runner.run("x", { dry_run: false })).toEqual({ ok: false, refused: true, finding: null });
});

test("an Operation off the allow-list is refused before the bridge, whatever the host would take", async () => {
  let reached = 0;
  const runner = runnerOf(bridgeOf(true, async () => (reached++, { answered: true, result: { structuredContent: {} } })));
  expect(await runner.run("edit-layout", { project: "/p", dry_run: false })).toEqual({ ok: false, refused: true, finding: null });
  expect(await runner.run("add-surface", {})).toEqual({ ok: false, refused: true, finding: null });
  expect(reached).toBe(0);
});

test("available reads only serverTools, and one refusal does not turn it off", async () => {
  const asked: string[] = [];
  const runner = runnerOf({
    hostCan: (name) => (asked.push(name), name === "serverTools"),
    callTool: async () => ({ answered: false, refusal: "no" }),
  });
  expect(runner.available()).toBe(true);
  await runner.run("x", {});
  expect(runner.available()).toBe(true);
  expect(asked).toEqual(["serverTools", "serverTools"]);
  expect(runnerOf(bridgeOf(false, async () => ({ answered: false, refusal: "" }))).available()).toBe(false);
});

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

test("the Fake records its calls, answers from its table, says what it is told and fires its listeners", async () => {
  const ok = { ok: true as const, structured: { status: "ok" }, text: "" };
  const fake = new FakeOperationRunner({ "edit-layout-preview": ok });
  expect(fake.available()).toBe(true);
  fake.canRun = false;
  expect(fake.available()).toBe(false);
  expect(await fake.run("edit-layout-preview", { a: 1 })).toBe(ok);
  expect(await fake.run("other", {})).toEqual({ ok: false, refused: true, finding: null });
  expect(fake.calls).toEqual([{ op: "edit-layout-preview", values: { a: 1 } }, { op: "other", values: {} }]);
  let told = 0;
  fake.onChanged(() => told++);
  fake.fire();
  expect(told).toBe(1);
});

test("a refusal's own code comes with its finding (P1690: write_running)", async () => {
  const envelope = { status: "could-not-run", unchecked: [{ sentence: "another run is running", code: "write_running" }] };
  const runner = runnerOf(bridgeOf(true, async () => ({ answered: true, result: { isError: true, structuredContent: envelope } })));
  expect(await runner.run("edit-layout-preview", {})).toEqual({ ok: false, refused: false, finding: "another run is running", code: "write_running", structured: envelope });
});

test("resultOf is the one map from a tool result to a RunResult (P1700 PR 3)", () => {
  expect(resultOf({ content: [{ type: "text", text: "a" }], structuredContent: { status: "ok" } })).toEqual({ ok: true, structured: { status: "ok" }, text: "a" });
  const envelope = { status: "could-not-run", problems: [{ code: "write_running", sentence: "A build runs", fix: "wait" }] };
  expect(resultOf({ isError: true, structuredContent: envelope })).toMatchObject({ ok: false, refused: false, code: "write_running", structured: envelope });
  expect(resultOf(undefined)).toEqual({ ok: false, refused: true, finding: null });
});
