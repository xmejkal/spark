// The words box has one height for every step, the tallest step's at the box's width, so the sheet never moves between
// steps and no instruction is cut. Pure: the DOM measure is passed in.

// The largest of the measured heights (0 when there are none).
export function tallest(heights: number[]): number {
  return heights.reduce((a, b) => Math.max(a, b), 0);
}

export class WordsBox {
  private width: number | null = null;
  constructor(
    private texts: string[],
    private measure: (text: string, width: number) => number,
  ) {}

  // The height to set when the width is new (every text measured again), or null when the width has not changed.
  heightAt(width: number): number | null {
    if (width === this.width) return null;
    this.width = width;
    return tallest(this.texts.map((t) => this.measure(t, width)));
  }
}
