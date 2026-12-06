// The yes card (P1688, P1686 decision 1): the one press of a write that has no preview to keep (build-board, check-firmware). It shows
// the tool's own description (Python's words) and the values the press will send; the shell's `data-*` words label Yes and Cancel.
// Pressing Yes is the person's yes in the browser, as Keep is on a shown preview.
import type { ListedTool } from "./tool_screen";

export interface YesCard {
  tool: string;
  description: string;
  values: string;
}

export function yesCardOf(tool: ListedTool, values: Record<string, unknown>): YesCard {
  return { tool: tool.name, description: tool.description ?? "", values: Object.keys(values).length === 0 ? "" : JSON.stringify(values, null, 2) };
}
