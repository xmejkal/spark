// The flash image page (P1691): `flash-image` as a before slot (dashed until an image exists, with the size of the after slot), the image's name,
// where MicroPython and the files start, one chip for each file and a bar with one block for each file. The numbers are Python's: a block's
// `flex-grow` is its file's `bytes`, so the page does no arithmetic. The press is the yes card's, which names the paths the server fills. A refusal
// paints its findings first, keeps the slot dashed and draws no bar. The labels are the shell's `data-image-*`.
import { HeldCall } from "./held_call";
import { paintScreen, yesWords, type ListedTool, type ScreenState, type ToolScreen, type ToolView } from "./tool_screen";
import { fillsList } from "./yes_card";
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
    const { busy, back, answer, refusal, code } = this.held.shown(state, words, "imageStopped", true);
    paintScreen(doc, root, { ...state, stage: "answer", fields: [], card: null, answer: answer && { ...answer, data: [] }, refusal, outcome: back && answer !== null ? "written" : state.outcome }, screen, tools);

    const made = !busy && answer !== null && answer.status === "ok" && typeof valueOf(answer, "image") === "string";
    const slot = el("div", undefined, "image-slot " + (made ? "after" : "before")); // one box in both states, so nothing jumps
    if (made) slot.append(el("span", text(valueOf(answer, "image")).split("/").pop() ?? "", "image-name"));
    else slot.dataset.imageNone = "";
    slot.tabIndex = -1;
    root.append(slot);
    if (made) {
      const at = valueOf(answer, "micropython_at");
      const rows = el("dl", undefined, "image-rows");
      const micropython = el("dd", Array.isArray(at) ? at.map(String).join(" - ") : "");
      micropython.dataset.imageMicropython = "";
      const files = el("dd", String(valueOf(answer, "filesystem_at") ?? ""));
      files.dataset.imageFiles = "";
      rows.append(el("dt", words.imageMicropython ?? "MicroPython"), micropython, el("dt", words.imageFilesystem ?? "Files"), files);
      root.append(rows);
      const chips = el("ul", undefined, "chips");
      const bar = el("div", undefined, "image-bar");
      for (const file of rowsOf(answer, "files")) {
        const chip = el("li", undefined, "chip");
        chip.append(el("span", text(file.path), "name"), el("span", String(file.bytes), "detail"));
        chips.append(chip);
        const block = el("span", undefined, "block");
        block.style.flexGrow = String(file.bytes);
        bar.append(block);
      }
      root.append(chips, bar);
    }

    const button = (content: string, name: string, onClick: () => void): HTMLButtonElement => {
      const one = el("button", content, "image-run");
      one.type = "button";
      one.dataset[name] = "";
      one.addEventListener("click", onClick);
      return one;
    };
    if (state.stage === "yes" && state.card !== null) {
      root.append(el("p", yesWords(words, state.card), "yes-says"));
      const fills = fillsList(doc, words, state.card);
      if (fills !== null) root.append(fills);
      root.append(button(words.imageRun ?? "Make the image", "imageRun", () => void screen.yes()), button(words.cancel ?? "Cancel", "imageCancel", () => screen.cancel()));
    } else if (busy) {
      const wait = button(words.imageRun ?? "Make the image", "imageWorking", () => {});
      wait.disabled = true;
      root.append(wait);
    } else if (state.stage === "form") root.append(button(words.imageRun ?? "Make the image", "imageRun", () => void screen.submit({})));
    else {
      const waiting = refusal !== null && code === "write_running";
      const again = button(waiting ? words.imageWaiting ?? "Wait" : words.imageAgain ?? "Make it again", waiting ? "imageWaiting" : "imageAgain", () => {
        screen.open("flash-image");
        void screen.submit({});
      });
      again.disabled = waiting;
      root.append(again);
    }
    this.held.focusOnce(slot as unknown as { focus?: () => void }, busy ? null : answer);
  }
}
