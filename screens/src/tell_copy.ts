// "Tell Claude" and Copy (P1483): the two buttons that carry the pick's line, the one the readout shows and the context holds.
// Tell Claude sends it as a message (ui/message) and Copy puts it on the clipboard, which is how a person tells Claude where a host
// takes no context. Neither writes a word: the failure's words are the shell's (the button's data-failed).

// What the buttons need of the page: tests pass fakes.
export interface Button {
  hidden: boolean | string;
  dataset: { failed?: string };
  onclick: ((ev: never) => unknown) | null; // never for the event, so that a real button fits and a plain object does too
}
export interface TellCopyDeps {
  line(): string; // the pick's line now, "" when nothing is picked
  send?: (text: string) => Promise<boolean>; // Tell Claude; a page with no host gives none, and the button hides
  write(text: string): Promise<void>; // the clipboard; rejects when the frame has no permission
  select(): void; // the fallback: select the readout's text, so a person can copy it by hand
}

// Wire both buttons to the pick's line, and return the function to call when the pick changes: it shows the bar only while a part is picked.
export function wireTellCopy(
  bar: { hidden: boolean | string },
  tell: Button,
  copy: Button,
  told: { textContent: string | null },
  deps: TellCopyDeps,
): () => void {
  tell.hidden = deps.send === undefined;
  tell.onclick = async () => {
    const text = deps.line();
    if (text === "" || deps.send === undefined) return;
    told.textContent = "";
    const sent = await deps.send(text);
    if (!sent) told.textContent = tell.dataset.failed ?? ""; // not sent: Copy still works
  };
  copy.onclick = async () => {
    const text = deps.line();
    if (text === "") return;
    try {
      await deps.write(text);
    } catch {
      deps.select(); // an iframe with no clipboard permission refuses
    }
  };
  const changed = (): void => {
    bar.hidden = deps.line() === "";
    told.textContent = "";
  };
  changed(); // a new picture opens with no pick: a bar and a failure's words left from the old one go
  return changed;
}
