// The pictures of parts (P1689, P1690): `make-picture`'s answer for each part key, asked once, and the slot that shows it. The needs page and
// the requirements page both use it. A picture goes in only through parseSvg; a refused one shows the shell's "no picture" label, never
// Python's finding (it is a long id list). The shell's words come in as `label`, so this file holds no sentence.
import { viewOf } from "./envelope_view";
import type { OperationRunner } from "./operation_runner";
import { parseSvg } from "./safe_svg";

// A part's picture: asked for (dashed slot), drawn (make-picture's svg and view box) or refused (Python's words).
export type Picture = { kind: "loading" } | { kind: "drawn"; svg: string; viewBox: number[] | null } | { kind: "words"; words: string };

// The words in a picture's dashed slot: the shell's "no picture" label for a refused picture, never Python's finding (it is a long id list);
// the shell's unsafe label for a picture that spark does not draw; nothing while it loads.
export const slotText = (found: Picture | undefined, label: (key: string) => string): string =>
  found?.kind === "words" ? label("needsNoPicture") : found?.kind === "drawn" ? label("needsUnsafe") : "";

export class PartPictures {
  pictures = new Map<string, Picture>(); // by part key; asked once

  // The picture of one part, asked for once (a second call, a chosen card again, asks nothing). `isCurrent` says whether the screen that
  // asked is still the one shown: an answer of an older screen writes nothing.
  async ask(key: string, runner: OperationRunner | null, isCurrent: () => boolean, redraw: () => void): Promise<void> {
    if (this.pictures.has(key) || runner === null || !isCurrent()) return;
    this.pictures.set(key, { kind: "loading" });
    redraw();
    const ran = await runner.run("make-picture", { part_id: key });
    if (!isCurrent()) return void this.pictures.delete(key); // asked again on the screen that is current
    const view = ran.ok ? viewOf(ran.structured, []) : null;
    const data = view?.data;
    const svg = data?.find((row) => row.key === "svg")?.value;
    const box = data?.find((row) => row.key === "view_box")?.value;
    this.pictures.set(
      key,
      view !== null && view.status === "ok" && typeof svg === "string"
        ? { kind: "drawn", svg, viewBox: Array.isArray(box) && box.every((n) => typeof n === "number") ? (box as number[]) : null }
        : { kind: "words", words: (ran.ok ? view?.findings : ran.finding) ?? "" },
    );
    redraw();
  }

  // The slot of a part: its drawing, or a dashed box with the shell's words. Its size is the CSS's, so nothing jumps when it fills.
  slot(doc: Document, key: string | null, label: (key: string) => string): HTMLElement {
    const box = doc.createElement("div");
    box.className = "picture";
    const found = key === null ? undefined : this.pictures.get(key);
    const parsed = found?.kind === "drawn" ? parseSvg(found.svg) : null;
    if (found?.kind === "drawn" && parsed !== null && typeof parsed !== "string") {
      const svg = doc.importNode(parsed, true) as unknown as SVGSVGElement;
      if (!svg.hasAttribute("viewBox") && found.viewBox) svg.setAttribute("viewBox", found.viewBox.join(" "));
      svg.setAttribute("width", "100%");
      svg.removeAttribute("height");
      box.append(svg);
    } else {
      box.classList.add("dashed");
      box.textContent = slotText(found, label);
      if (found?.kind === "loading") box.setAttribute("aria-busy", "true");
    }
    return box;
  }
}
