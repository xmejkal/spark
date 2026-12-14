// A kept model on the 3D view (P2037 PR 2b-2): the GLB that the core serves (`show-model-base64`, on the `--web` page only), parsed by three's loader
// and placed by the core's seat. This writes no sentence and knows no size of a part: the scale is the file format's, the turn and the lift are the core's.
import { Mesh, type Object3D } from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import type { Board3d, Part3d } from "./board_3d";
import type { OperationRunner } from "./operation_runner";
import type { Seat } from "./scene";

// glTF 2 fixes its unit at the metre, and the 3D view is in mm.
export const MM_PER_M = 1000;

// The part's own copy of a model's meshes: its materials are its own, so the step's dimming of one part never dims another that shares the file.
// The geometry stays shared with the cached parse: a board's removal disposes it, which frees only the GPU copy, and three uploads it again at the next draw.
function own(root: Object3D): Object3D {
  const copy = root.clone(true);
  copy.traverse((object) => {
    if (!(object instanceof Mesh)) return;
    object.material = Array.isArray(object.material) ? object.material.map((material) => material.clone()) : object.material.clone();
    object.castShadow = true;
  });
  return copy;
}

// What a late model changes in the view (the viewer's addBody): null when `built`, the board it was asked for, is no longer the shown one (a rebuilt or cleared
// board drops it); else the part joins `shaped` (the plate leaves its picture out) and has its look in the pick's board. It names no camera: a late model never moves it.
export function arrived(now: { board: unknown; shaped: string[]; board3d: Board3d | null }, built: unknown, part: Part3d): { shaped: string[]; board3d: Board3d | null } | null {
  if (now.board !== built) return null;
  return {
    shaped: now.shaped.includes(part.id) ? now.shaped : [...now.shaped, part.id],
    board3d: now.board3d && { ...now.board3d, parts: now.board3d.parts.map((one) => (one.id === part.id ? part : one)) },
  };
}

// The model on the board: in mm, its origin on the pins' middle (the seat's `centre`), turned by the seat (`turn_deg` is how the core turns it
// about the board's up axis, and three's positive turn is the other way), and lifted by its lift above the face.
export function placeModel(object: Object3D, pins: [number, number][], seat: Seat): Object3D {
  const [x, z] = [0, 1].map((axis) => pins.reduce((sum, pin) => sum + pin[axis], 0) / pins.length);
  object.scale.setScalar(MM_PER_M);
  object.position.set(x, seat.lift_mm, z);
  object.rotation.y = (-seat.turn_deg * Math.PI) / 180;
  return object;
}

// The loader of the models of one project: a part's placed model, or null for a model that did not come (a host that does not run the tool, a refused
// run, a file that does not parse). It asks the runner once for each sha256, so two parts of one file share one parse. A null is asked again at the next ask.
export type ModelLoad = (part: Part3d) => Promise<Object3D | null>;
export function modelOf(runner: Pick<OperationRunner, "run">, project: string): ModelLoad {
  const parsed = new Map<string, Promise<Object3D | null>>();
  const parse = async (partId: string): Promise<Object3D | null> => {
    const ran = await runner.run("show-model-base64", { project, part_id: partId });
    const base64 = ran.ok ? (ran.structured.data as { base64?: unknown } | undefined)?.base64 : null;
    if (typeof base64 !== "string") return null;
    const bytes = Uint8Array.from(atob(base64), (char) => char.charCodeAt(0));
    return (await new GLTFLoader().parseAsync(bytes.buffer as ArrayBuffer, "")).scene;
  };
  return async (part) => {
    const look = part.look;
    if (look?.kind !== "stored") return null;
    let asked = parsed.get(look.sha256);
    if (!asked) {
      asked = parse(part.id).catch(() => null);
      parsed.set(look.sha256, asked);
      void asked.then((scene) => scene ?? parsed.delete(look.sha256));
    }
    const scene = await asked;
    return scene && placeModel(own(scene), part.pins, look.seat);
  };
}
