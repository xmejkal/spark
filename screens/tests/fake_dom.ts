// A fake element with what paintScreen and the firmware views use (P1691); `isConnected` follows the parent links up to an attached root.
export class El {
  children: El[] = [];
  parent: El | null = null;
  attached = false;
  attrs = new Map<string, string>();
  dataset: Record<string, string | undefined> = {};
  listeners: Record<string, Array<() => void>> = {};
  className = "";
  textContent = "";
  disabled = false;
  tabIndex = 0;
  focused = 0;
  style: Record<string, string> = {};
  classList = { add: (cls: string) => void (this.className = [this.className, cls].filter(Boolean).join(" ")) }; // P1769: PartPictures' dashed slot
  constructor(public name: string) {}
  get isConnected(): boolean { return this.attached || (this.parent?.isConnected ?? false); }
  setAttribute(k: string, v: string) { this.attrs.set(k, v); }
  focus() { this.focused++; }
  scrollIntoView() {}
  querySelector(): El | null { return null; } // NeedsView.paint asks for the control to focus and for the yes card; neither is checked here
  append(...c: Array<El | string>) { for (const x of c) { if (typeof x === "string") this.textContent += x; else { x.parent = this; this.children.push(x); } } }
  replaceChildren(...c: El[]) { this.children.forEach((x) => (x.parent = null)); this.children = []; this.append(...c); }
  addEventListener(n: string, f: () => void) { (this.listeners[n] ??= []).push(f); }
  click() { this.listeners.click?.forEach((f) => f()); }
  all(): El[] { return [this, ...this.children.flatMap((c) => c.all())]; }
  has(cls: string) { return this.className.split(" ").includes(cls); }
  find(cls: string): El[] { return this.all().filter((e) => e.has(cls)); }
  withData(key: string): El[] { return this.all().filter((e) => key in e.dataset); }
}
export const doc = { createElement: (n: string) => new El(n) } as unknown as Document;
