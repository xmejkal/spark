// The types that the platform's three.js stage (stage3d.ts, a copy) is written against. Spark draws its board on that stage itself
// (viewer_3d.ts), so it has no need of the platform's card around it, which the platform's own view3d.ts holds.
export interface Shape3d {
  part?: string;
  kind: "box" | "ball" | "cylinder";
  at: [number, number, number];
  size: [number, number, number];
  colour: string;
}

export interface Stage {
  show(shapes: Shape3d[]): void;
  turn(degrees: number): void;
  fromAbove(): void;
  reset(): void;
  zoom(factor: number): void;
  partAt(clientX: number, clientY: number): string | null;
  outline(ids: string[]): void;
  dispose(): void;
}
export type MakeStage = (holder: HTMLElement) => Stage;
