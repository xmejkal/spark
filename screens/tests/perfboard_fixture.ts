// The perfboard fixture's back face as the drag reads it: each pad's name and place from `circle[data-hole]`, each trail's data-ends from
// `g.trail`, as plain data (no DOM). Shared by drag.test.ts and trail_mover.test.ts.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import type { Pad } from "../src/faces";
import { sceneOf } from "../src/scene";

export const scene = sceneOf(JSON.parse(readFileSync(join(import.meta.dir, "fixtures", "button-light.perfboard.scene.json"), "utf8")));
const back = (scene.svg ?? "").slice((scene.svg ?? "").indexOf('data-face="back"'));
export const pads: Pad[] = [...back.matchAll(/<circle cx="([^"]+)" cy="([^"]+)" r="[\d.]+" data-hole="([^"]+)"/g)].map((m) => ({
  name: m[3],
  at: [Number(m[1]), Number(m[2])],
}));
export const subjects = new Map<number, string>(
  [...back.matchAll(/<g class="trail" data-step="(\d+)" data-ends="([^"]+)"/g)].map((m) => [Number(m[1]), m[2]]),
);
