// The flash image page (P1691): `flash-image` as a before slot (dashed until an image exists, with the size of the after slot), the image's name,
// where MicroPython and the files start, one chip for each file and a bar with one block for each file. The numbers are Python's: a block's
// `flex-grow` is its file's `bytes`, so the page does no arithmetic. The press is the yes card's, which names the paths the server fills. A refusal
// paints its findings first, keeps the slot dashed and draws no bar. The labels are the shell's `data-image-*`, the slot's words before a press too
// (P1758): they say what is true with an image on disk and with none. The step that follows an answer is drawn by `paintScreen`; this view marks its list `image-next`.
// story: story-flash-after-my-yes
import { HeldCall } from "./held_call";
import { paintScreen, type ListedTool, type ScreenState, type ToolScreen, type ToolView } from "./tool_screen";
import { yesButtons } from "./yes_card";
import { elFor, rowsOf, text, valueOf } from "./view_parts";

export class ImageView implements ToolView {
  private held = new HeldCall();

  began(): void {
    this.held.began();
  }

  ended(...told: Parameters<HeldCall["ended"]>): void {
    this.held.ended(...told);
  }

  paint(doc: Document, root: HTMLElement, state: ScreenState, screen: ToolScreen, tools: readonly ListedTool[]): void {
    const words = root.dataset;
    const el = elFor(doc);
    const { busy, back, asking, answer, refusal, code } = this.held.shown(state, words, "imageStopped", true);
    paintScreen(doc, root, { ...state, stage: "answer", fields: [], card: null, answer: answer && { ...answer, data: [] }, refusal, outcome: back && answer !== null ? "written" : state.outcome }, screen, tools, "steps image-next"); // P1758: the step after the image is the green next button, flush left
    const made = !busy && answer !== null && answer.status === "ok" && typeof valueOf(answer, "image") === "string";
    const slot = el("div", undefined, "image-slot " + (made ? "after" : "before")); // one box in both states, so nothing jumps
    if (made) slot.append(el("span", text(valueOf(answer, "image")).split("/").pop() ?? "", "image-name"));
    else {
      slot.dataset.imageEmpty = "";
      slot.append(el("span", words.imageEmpty ?? "", "image-empty"));
    }
    slot.tabIndex = -1;
    root.append(slot);
    if (made) {
      const at = valueOf(answer, "micropython_at");
      const rows = el("dl", undefined, "image-rows");
      const micropython = el("dd", Array.isArray(at) ? (words.imageMicropythonAt ?? "{from} - {to}").replace("{from}", String(at[0])).replace("{to}", String(at[1])) : "");
      micropython.dataset.imageMicropython = "";
      const files = el("dd", (words.imageFilesystemAt ?? "{at}").replace("{at}", String(valueOf(answer, "filesystem_at") ?? "")));
      files.dataset.imageFiles = "";
      rows.append(el("dt", words.imageMicropython ?? "MicroPython"), micropython, el("dt", words.imageFilesystem ?? "Files"), files);
      root.append(rows);
      const chips = el("ul", undefined, "chips image-chips");
      const bar = el("div", undefined, "image-bar");
      if (Array.isArray(at)) {
        const interpreter = el("span", undefined, "block micropython"); // the interpreter's end, as Python gives it: the one block that is not a file
        interpreter.style.flexGrow = String(at[1]);
        bar.append(interpreter);
      }
      for (const file of rowsOf(answer, "files")) {
        const chip = el("li", undefined, "chip");
        chip.append(el("span", text(file.path), "name"), el("span", String(file.bytes), "detail"));
        chips.append(chip);
        const block = el("span", undefined, "block");
        block.style.flexGrow = String(file.bytes);
        bar.append(block);
      }
      const legend = el("ul", undefined, "image-legend"); // which part of the bar is which, in the labels of the rows above
      for (const [kind, label] of [["micropython", words.imageMicropython ?? "MicroPython"], ["files", words.imageFilesystem ?? "Files"]]) {
        const entry = el("li");
        entry.append(el("span", undefined, "swatch " + kind), label);
        legend.append(entry);
      }
      root.append(chips, bar, legend);
    }

    const button = (content: string, name: string, onClick: () => void, cls = "image-run"): HTMLButtonElement => {
      const one = el("button", content, cls);
      one.type = "button";
      one.dataset[name] = "";
      one.addEventListener("click", onClick);
      return one;
    };
    if (asking && state.card !== null) {
      root.append(...yesButtons(doc, words, state.card, { label: words.imageRun ?? "Make the image", key: "imageRun", cls: "image-run" }, { key: "imageCancel", cls: "image-cancel" }, screen));
    } else if (busy) {
      const wait = button(words.imageRun ?? "Make the image", "imageWorking", () => {});
      wait.disabled = true;
      root.append(wait);
    } else if (state.stage === "form" && !back) root.append(button(words.imageRun ?? "Make the image", "imageRun", () => void screen.submit({})));
    else {
      const waiting = refusal !== null && code === "write_running";
      const again = button(waiting ? words.imageWaiting ?? "Wait" : made ? words.imageAgain ?? "Make it again" : words.imageRun ?? "Make the image", waiting ? "imageWaiting" : made ? "imageAgain" : "imageRun", () => screen.open("flash-image", true), "image-again"); // plain: the look is the one green button
      again.disabled = waiting;
      root.append(again);
    }
    this.held.focusOnce(slot as unknown as { focus?: () => void }, busy ? null : answer);
  }
}
