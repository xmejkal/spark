// spark's half of what the App tells Claude, beside context_sink.ts and picker.ts (copies from platform-base): the readout and the board line.
import { pickLine } from "./picker";

// What the readout shows: the words under the pointer (the shell's hover label, P1460), or the pick's line when none is under it.
// Only the pick's line goes to Claude, Tell Claude and Copy.
export function readoutLine(pick: string, hoverLabel: string, hover: string | null): string {
  return hover === null ? pick : pickLine(hoverLabel, hover);
}

// What the readout element needs of itself: tests pass a fake.
export interface ReadoutEl {
  textContent: string | null;
  dataset: { hoverLabel?: string };
  setAttribute(name: string, value: string): void;
}

// Write the readout: the hover's line while one shows, with the live region off so a screen reader does not read each hover; the pick's line
// otherwise, written first and the region set polite after it, so it is not read twice (P1460). A new pick (`fresh`) sets the region
// polite before its line, because a live region reads no text that changed while it was off.
export function writeReadout(el: ReadoutEl, pick: string, hover: string | null, fresh = false): void {
  if (hover !== null) el.setAttribute("aria-live", "off");
  if (fresh) el.setAttribute("aria-live", "polite");
  el.textContent = readoutLine(pick, el.dataset.hoverLabel ?? "", hover);
  if (hover === null && !fresh) el.setAttribute("aria-live", "polite");
}

// The board line (which board the viewer shows, P1592) and the pick line, as one context: an empty line is left out.
export function contextLine(board: string, pick: string): string {
  return [board, pick].filter((line) => line !== "").join("\n");
}
