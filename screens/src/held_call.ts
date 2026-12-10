// The call a tool's own view holds across a switch to another tool and back in one page (P1690, P1691): `began` and `ended` are told even when the
// screen has moved on, so the view still knows its call is out, or what it answered, when the person comes back. A reload loses it (P1714), except the build, which comes back from `/progress` (P1700). It
// was BuildView's own, and the firmware views use it too. It holds no sentence: the words it picks are the shell's.
import type { EnvelopeView } from "./envelope_view";
import type { ScreenState } from "./tool_screen";

export interface Landed {
  answer: EnvelopeView | null;
  refusal: string | null;
  code: string | null;
  partial: EnvelopeView | null;
}

// What one paint shows of the call: `busy` is a call still out (also one that began in another visit), `back` is the screen coming back to
// a fresh form with the last answer to draw under it, and `refusal` is the stopped word when the host did not pass the call on after a working state.
export interface Held {
  busy: boolean;
  back: boolean;
  asking: boolean; // the yes card stands: a yes stage with no call of this tool out and no come-back (P1852)
  answer: EnvelopeView | null;
  refusal: string | null;
  code: string | null;
  partial: EnvelopeView | null; // what a refused call still answered
}

export class HeldCall {
  running = false;
  landed: Landed | null = null;
  private wasBusy = false; // the last paint was the working state: a refusal after it is a stopped server
  private focused: EnvelopeView | null = null;

  began(): void {
    this.running = true;
    this.landed = null;
  }

  ended(answer: EnvelopeView | null, refusal: string | null, code: string | null, partial: EnvelopeView | null = null): void {
    this.running = false;
    this.landed = { answer, refusal, code, partial };
  }

  // One paint's view of the call. `stopped` is the key of the shell's word for a stopped server (`buildStopped`); where the root holds none,
  // the generic refusal stays. `yesToo`: a tool that opens on its yes card (the firmware tools) comes back to it, with the last answer above, unless a press that names the tool (`go`, P1828) opened it: that is the person's ask.
  shown(state: ScreenState, words: Record<string, string | undefined>, stopped: string, yesToo = false): Held {
    const busy = state.stage === "busy" || this.running;
    const back = !busy && state.answer === null && state.refusal === null && (state.stage === "form" || (yesToo && state.stage === "yes" && state.go !== true)) && this.landed !== null;
    const asking = state.stage === "yes" && !busy && !back;
    const answer = back ? this.landed!.answer : state.answer;
    const refusal = back ? this.landed!.refusal : state.refusal;
    const code = back || state.refusal !== null ? this.landed?.code ?? null : null;
    const partial = back ? this.landed!.partial : state.partial ?? null;
    const wasStopped = (this.wasBusy || back) && refusal !== null && refusal === words.refused && words[stopped] !== undefined;
    this.wasBusy = busy;
    return { busy, back, asking, answer, refusal: wasStopped ? words[stopped]! : refusal, code, partial };
  }

  // The keyboard focus and the view to an answer's block, once for each answer.
  focusOnce(target: { focus?: (o?: object) => void; scrollIntoView?: (o?: object) => void }, answer: EnvelopeView | null): void {
    if (answer === null || answer === this.focused) return;
    this.focused = answer;
    target.focus?.({ preventScroll: true });
    target.scrollIntoView?.({ block: "nearest" });
  }
}
