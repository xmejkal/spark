// What the App runs of spark (P1575): one Operation by name, through whatever frontend holds the core. The App writes no logic and
// no sentence of its own: a run's answer is the envelope Python wrote, and a finding's words are envelope.ts's. One seam, so the
// MCP host's runner (McpHostRunner) and a later one over a local server (the web app, P1391) are swappable, and a test passes a Fake.
import type { Changes } from "./changes";
import { findingCode, findingWords } from "./envelope";
import type { NoReply, ToolCall, ToolResult } from "./mcp_app_bridge";

// ok: the Operation ran and answered; `structured` is its whole envelope (a refused move is an ok run whose status is `problems`).
// Not ok and `refused`: the host would not run it (no server tools, a tool hidden from an App, no answer), so the caller falls back,
// as the Tell Claude button does, and shows `finding`, or with none the words of its own shell. Not ok and not `refused`: the Operation could not run,
// and `finding` is the envelope's own words for it, or null when it holds none; `structured` is the envelope the host sent with the error, when
// it sent one, so a page can still draw what the run did read (P1691).
export type RunResult =
  | { ok: true; structured: Record<string, unknown>; text: string }
  | { ok: false; refused: boolean; finding: string | null; code?: string | null; structured?: Record<string, unknown>; why?: NoReply };

export interface OperationRunner {
  // Whether a run can work now. The one check a button reads; a refused run does not turn it off.
  available(): boolean;
  // `heard` gets each progress note of a run, where the host passes them on (the page does, a chat's card does not).
  run(op: string, values: Record<string, unknown>, heard?: (said: string) => void): Promise<RunResult>;
  // Told once when a run has changed what a record holds, so the picture can be asked for again. No runner fires it yet (P1579).
  onChanged(listener: () => void): void;
  // What tells an open screen that the app's data changed. Only the app's own page has it (WebBridge).
  readonly changes?: Changes;
}

// What an open screen says at its top once the app does not take its key any more, and never will again; null for any other answer.
export const OLD = "This screen is old and changes no more.";
export const ended = (ran: RunResult): string | null => (!ran.ok && ran.why === "signed out" ? `${OLD} ${ran.finding ?? ""}`.trim() : null);

// The words of the server side (server/policy.py, server/stdio.py): the key of the person's yes, the code of a write with none, and the
// tool by which a card gives the press.
export const YES_TO_KEY = "yes_to";
const NEEDS_YES = "needs_yes";
const NOT_SERVED = "not_served";
const PRESS = "card_press";
const PASS_KEY = "pass";

// What the host runner needs of the bridge: tests pass a fake.
export interface ToolBridge {
  hostCan(name: string): boolean;
  readonly changes?: Changes;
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

const refusalOf = (call: Extract<ToolCall, { answered: false }>): RunResult =>
  ({ ok: false, refused: true, finding: call.says ?? null, ...(call.why && { why: call.why }) });

export class McpHostRunner implements OperationRunner {
  private listeners: Array<() => void> = [];

  // `allowed` is the Operations this App may run (a list the caller owns; P1577 decides any write). Any other name is refused here,
  // before the bridge, whatever a host would take.
  constructor(private bridge: ToolBridge, private allowed: readonly string[]) {}

  available(): boolean {
    return this.bridge.hostCan("serverTools");
  }

  get changes(): Changes | undefined {
    return this.bridge.changes;
  }

  async run(op: string, values: Record<string, unknown>, heard?: (said: string) => void): Promise<RunResult> {
    if (!this.allowed.includes(op)) return { ok: false, refused: true, finding: null };
    const call = await this.bridge.callTool(op, values, heard);
    if (!call.answered) return refusalOf(call);
    const ran = resultOf(call.result);
    if (ran.ok || ran.code !== NEEDS_YES || values[YES_TO_KEY] !== op) return ran;
    // The person pressed this button, and the chat could not ask them. The app's server can take the press itself (server/stdio.py).
    const { [YES_TO_KEY]: _, ...rest } = values;
    // The refusal carried a pass for this one press, which the chat gave to this card and not to its model (server/press_passes.py).
    const pressed = await this.bridge.callTool(PRESS, { tool: op, values: rest, [PASS_KEY]: call.result._meta?.[PASS_KEY] }, heard);
    if (!pressed.answered && pressed.why) return refusalOf(pressed); // nobody answered, so the press may have run
    const took = pressed.answered ? resultOf(pressed.result) : null;
    return took && (took.ok || took.code !== NOT_SERVED) ? took : ran; // a server with no such tool: the first answer's words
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
