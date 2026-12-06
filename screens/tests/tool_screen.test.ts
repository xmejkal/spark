import { expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { FakeOperationRunner, type RunResult } from "../src/operation_runner";
import { HOME_TOOL, menuOf, pressOf, ToolScreen, type ListedTool, type ScreenState } from "../src/tool_screen";
import { yesCardOf } from "../src/yes_card";

// The real tool list of `python -m spark_mcp --web` (tests/test_screens_contract.py keeps it current).
const tools: ListedTool[] = JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "web-tools.json"), "utf8")).tools;
const ok = (op: string, more: Record<string, unknown> = {}): RunResult => ({ ok: true, structured: { op, status: "ok", data: {}, next: [], ...more }, text: "" });

function screenOf(answers: Record<string, RunResult>) {
  const runner = new FakeOperationRunner(answers);
  const states: ScreenState[] = [];
  const drawn: unknown[] = [];
  const screen = new ToolScreen({ runner, tools, render: (state) => states.push(state), draw: (result) => drawn.push(result), refused: "Not passed on." });
  return { runner, states, drawn, screen, last: () => states[states.length - 1] };
}

test("the press of each tool comes from the tool list alone: a read runs, a previewed write previews, any other write asks yes", () => {
  expect(pressOf("show-flow", tools)).toBe("read");
  expect(pressOf("run-scenario", tools)).toBe("read"); // its const dry run is a read
  for (const name of ["needs-set", "pick", "requirements", "edit-layout"]) expect(pressOf(name, tools)).toBe("preview");
  for (const name of ["build-board", "check-firmware", "init-project", "add-surface", "look"]) expect(pressOf(name, tools)).toBe("yes");
  expect(menuOf(tools)).not.toContain("needs-set-preview");
  expect(menuOf(tools)).toContain("needs-set");
  expect(menuOf(tools)).not.toContain("deploy");
});

test("the journey opens on show-flow and, with nothing to fill in, runs it at once", async () => {
  const s = screenOf({ "show-flow": ok("show-flow", { next: [{ op: "build-board", argv: [], why: "Build the board" }] }) });
  s.screen.open(HOME_TOOL);
  await Promise.resolve();
  await Promise.resolve();
  expect(s.runner.calls).toEqual([{ op: "show-flow", values: {} }]);
  expect(s.last().stage).toBe("answer");
  expect(s.last().answer?.steps[0].button).toBe(true);
});

test("a previewed write runs its preview, and Keep runs the write with the same values", async () => {
  const s = screenOf({ "needs-set-preview": ok("needs-set"), "needs-set": ok("needs-set") });
  s.screen.open("needs-set");
  expect(s.last().stage).toBe("form");
  const items = [{ id: "light", does: "indicate", what: "light" }];
  await s.screen.submit({ project_and_items: JSON.stringify(items) });
  expect(s.runner.calls).toEqual([{ op: "needs-set-preview", values: { project_and_items: [items] } }]);
  expect(s.last().stage).toBe("preview");
  await s.screen.keep();
  expect(s.runner.calls[1]).toEqual({ op: "needs-set", values: { project_and_items: [items] } });
  expect(s.last().stage).toBe("answer");
});

test("a preview that does not stand offers no Keep", async () => {
  const s = screenOf({ "needs-set-preview": ok("needs-set", { status: "problems" }) });
  s.screen.open("needs-set");
  await s.screen.submit({ project_and_items: "[]" });
  expect(s.last().stage).toBe("answer");
  await s.screen.keep();
  expect(s.runner.calls.length).toBe(1);
});

test("a write with no preview shows its yes card first, runs only on Yes, and Cancel runs nothing", async () => {
  const s = screenOf({ "check-firmware": ok("check-firmware") });
  s.screen.open("check-firmware");
  await Promise.resolve();
  expect(s.last().stage).toBe("yes");
  expect(s.last().card).toEqual(yesCardOf(tools.find((tool) => tool.name === "check-firmware")!, {}));
  expect(s.runner.calls).toEqual([]);
  s.screen.cancel();
  expect(s.runner.calls).toEqual([]);
  s.screen.open("check-firmware");
  await Promise.resolve();
  await s.screen.yes();
  expect(s.runner.calls).toEqual([{ op: "check-firmware", values: {} }]);
});

test("a tool that an App draws hands its answer to the board too; a refusal shows the finding or the shell's words", async () => {
  const s = screenOf({ "show-layout": ok("show-layout", { data: { svg: "<svg/>" } }), "show-flow": { ok: false, refused: false, finding: "No project." } });
  s.screen.open("show-layout");
  await s.screen.submit({});
  expect(s.drawn.length).toBe(1);
  expect(s.last().answer?.data).toEqual([]); // the board shows its scene, not the journey
  s.screen.open("show-flow");
  await Promise.resolve();
  await Promise.resolve();
  expect(s.last().refusal).toBe("No project.");
  s.screen.open("needs");
  await Promise.resolve();
  await Promise.resolve();
  expect(s.last().refusal).toBe("Not passed on.");
});

test("a bad JSON text refuses in the form and runs nothing", async () => {
  const s = screenOf({});
  s.screen.open("needs-set");
  await s.screen.submit({ project_and_items: "[{" });
  expect([s.last().stage, s.runner.calls.length]).toEqual(["form", 0]);
  expect(s.last().refusal).toContain("project_and_items");
});
