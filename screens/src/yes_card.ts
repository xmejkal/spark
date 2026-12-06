// The yes card (P1688, P1686 decision 1): the one press of a write that has no preview to keep (build-board, check-firmware). It says what
// the run does, by the Operation's own effect words (the server's `spark/effects`, the core's), into which project (`spark/project`), and
// the values the press will send; the tool's description stays in the heading. The shell's `data-*` words say each effect and label Yes
// and Cancel. Pressing Yes is the person's yes in the browser, as Keep is on a shown preview.
import type { ListedTool } from "./tool_screen";

export const EFFECTS_META = "spark/effects";
export const PROJECT_META = "spark/project";

export interface YesCard {
  tool: string;
  effects: string[];
  project: string;
  values: string;
}

export function yesCardOf(tool: ListedTool, values: Record<string, unknown>): YesCard {
  const meta = tool._meta ?? {};
  const effects = Array.isArray(meta[EFFECTS_META]) ? (meta[EFFECTS_META] as unknown[]).map(String) : [];
  const project = typeof meta[PROJECT_META] === "string" ? (meta[PROJECT_META] as string) : "";
  return { tool: tool.name, effects, project, values: Object.keys(values).length === 0 ? "" : JSON.stringify(values, null, 2) };
}
