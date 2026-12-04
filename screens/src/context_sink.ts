// What the App tells Claude's context (P1483): one small seam, so another host (the web app of P1391) gets its own sink.
// The host sink sends ui/update-model-context through the bridge; each update replaces the last, so it carries the whole
// text of the moment: the pick's words, or "" once nothing is picked.

export interface ContextSink {
  tell(text: string): void;
}

// What the host sink needs of the bridge: tests pass a fake.
export interface ContextBridge {
  updateContext(text: string): Promise<boolean>;
}

export class HostContextSink implements ContextSink {
  constructor(private bridge: ContextBridge) {}

  tell(text: string): void {
    // a host that refuses is the bridge's to report (its onError); the pick still works on screen, and Tell Claude and Copy carry it
    this.bridge.updateContext(text).catch(() => {});
  }
}

// The pick as one line, the readout's and the context's alike: the shell's label (it holds "Picked"), then Python's words for
// the part; "" when nothing is picked.
export function pickLine(label: string, words: string | null): string {
  return words === null ? "" : `${label} ${words}`;
}

// The board line (which board the viewer shows, P1592) and the pick line, as one context: an empty line is left out.
export function contextLine(board: string, pick: string): string {
  return [board, pick].filter((line) => line !== "").join("\n");
}

// A pick changed (or was cleared): tell the sink its line, once.
export function tellPick(sink: ContextSink, label: string, words: string | null): void {
  sink.tell(pickLine(label, words));
}

// The sink of a test.
export class FakeContextSink implements ContextSink {
  told: string[] = [];

  tell(text: string): void {
    this.told.push(text);
  }
}
