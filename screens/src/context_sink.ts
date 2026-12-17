// What the App tells Claude's context (P1483): one small seam, so another host (the web app of P1391) gets its own sink.
// The host sink sends ui/update-model-context through the bridge; each update replaces the last, so it carries the whole
// text of the moment, or "" once there is nothing to say.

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
    // a host that refuses is the bridge's to report (its onError); the screen still works
    this.bridge.updateContext(text).catch(() => {});
  }
}

// The sink of a test.
export class FakeContextSink implements ContextSink {
  told: string[] = [];

  tell(text: string): void {
    this.told.push(text);
  }
}
