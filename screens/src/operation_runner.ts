// What the App runs of spark (P1575): one Operation by name, through whatever frontend holds the core. The App writes no logic and
// no sentence of its own: a run's answer is the envelope Python wrote, and a finding's words are envelope.ts's. One seam, so the
// MCP host's runner (McpHostRunner) and a later one over a local server (the web app, P1391) are swappable, and a test passes a Fake.
import { findingCode, findingWords } from "./envelope";
import type { ToolCall, ToolResult } from "./mcp_app_bridge";

// ok: the Operation ran and answered; `structured` is its whole envelope (a refused move is an ok run whose status is `problems`).
// Not ok and `refused`: the host would not run it (no server tools, a tool hidden from an App, no answer), so the caller falls back,
// as the Tell Claude button does, and shows the words of its own shell. Not ok and not `refused`: the Operation could not run,
// and `finding` is the envelope's own words for it, or null when it holds none; `structured` is the envelope the host sent with the error, when
// it sent one, so a page can still draw what the run did read (P1691).
export type RunResult =
  | { ok: true; structured: Record<string, unknown>; text: string }
  | { ok: false; refused: boolean; finding: string | null; code?: string | null; structured?: Record<string, unknown> };

export interface OperationRunner {
  // Whether a run can work now. The one check a button reads; a refused run does not turn it off.
  available(): boolean;
  // `heard` gets each progress note of a run, where the host passes them on (the page does, a chat's card does not).
  run(op: string, values: Record<string, unknown>, heard?: (said: string) => void): Promise<RunResult>;
  // Told once when a run has changed what a record holds, so the picture can be asked for again. No runner fires it yet (P1579).
  onChanged(listener: () => void): void;
}

// What the host runner needs of the bridge: tests pass a fake.
export interface ToolBridge {
  hostCan(name: string): boolean;
  callTool(name: string, args: Record<string, unknown>, heard?: (said: string) => void): Promise<ToolCall>;
}

// A tool result as a RunResult: the one map, for a call this page sent and for a held build's result (P1700 PR 3); no result is a refusal.
export function resultOf(result: ToolResult | undefined): RunResult {
  if (!result) return { ok: false, refused: true, finding: null };
  const { isError, structuredContent, content } = result;
  if (isError) {
    const code = findingCode(structuredContent);
    return { ok: false, refused: false, finding: findingWords(structuredContent), ...(code === null ? {} : { code }), ...(structuredContent ? { structured: structuredContent } : {}) };
  }
  const text = (content ?? []).map((part) => part.text ?? "").join("\n");
  return { ok: true, structured: structuredContent ?? {}, text };
}

export class McpHostRunner implements OperationRunner {
  private listeners: Array<() => void> = [];

  // `allowed` is the Operations this App may run (a list the caller owns; P1577 decides any write). Any other name is refused here,
  // before the bridge, whatever a host would take.
  constructor(private bridge: ToolBridge, private allowed: readonly string[]) {}

  available(): boolean {
    return this.bridge.hostCan("serverTools");
  }

  async run(op: string, values: Record<string, unknown>, heard?: (said: string) => void): Promise<RunResult> {
    if (!this.allowed.includes(op)) return { ok: false, refused: true, finding: null };
    const call = await this.bridge.callTool(op, values, heard);
    if (!call.answered) return { ok: false, refused: true, finding: null };
    return resultOf(call.result);
  }

  onChanged(listener: () => void): void {
    this.listeners.push(listener);
  }
}

// The runner of a test: records its calls, answers from a table by Operation name, and says what it is told it can do.
export class FakeOperationRunner implements OperationRunner {
  calls: Array<{ op: string; values: Record<string, unknown> }> = [];
  canRun = true;
  private listeners: Array<() => void> = [];

  constructor(private answers: Record<string, RunResult> = {}) {}

  available(): boolean {
    return this.canRun;
  }

  async run(op: string, values: Record<string, unknown>): Promise<RunResult> {
    this.calls.push({ op, values });
    return this.answers[op] ?? { ok: false, refused: true, finding: null };
  }

  onChanged(listener: () => void): void {
    this.listeners.push(listener);
  }

  // A test says that a record changed.
  fire(): void {
    this.listeners.forEach((listener) => listener());
  }
}
