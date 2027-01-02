// The board in 3D (P1889), on the platform's three.js stage (stage3d.ts, a copy): the board as one flat plane that carries the scene's own picture, wires included (the plate), and, on a
// board whose record gives a thickness and an outline (P1892), a slab of them under the plate's crop; no size of a wire is in the scene yet (P1891). One unit is one mm; x runs along the sheet, z down it, y up. The only thing fetched
// is a kept model, late (P2037 PR 2b-2, model_3d.ts): its part lies flat in the plate until the model arrives, and stays flat if it does not. The plate is the scene's SVG, drawn into a canvas. `buildBoard` needs no WebGL (a bun test runs it); the renderer and the plate are
// checked in Chrome, as viewer.ts's mount is.
// story: story-turn-the-board-in-3d
import { BoxGeometry, CanvasTexture, Color, Group, type Intersection, Mesh, MeshStandardMaterial, type Object3D, PerspectiveCamera, PlaneGeometry, SRGBColorSpace, type Texture, Vector3 } from "three";
import { type Board3d, board3dOf, flatPartAt, type Part3d, type Step3d } from "./board_3d";
import { type Relief, reliefOf, tableOf } from "./board_relief_3d";
import { arrived, type ModelLoad } from "./model_3d";
import { shapeOf } from "./part_shapes_3d";
import type { Scene } from "./scene";
import { partOf, ThreeStage } from "./stage3d";
import { RING, VEIL, VEIL_OPACITY } from "./step_veil";

// The plate's canvas pixels per pixel of the scene: sharp text at a near look, at most MAX_TEXTURE_PX on a side.
const TEXTURE_SCALE = 4;
const MAX_TEXTURE_PX = 4096;
const SIDES = 0xe9e6da; // the board's plastic, the trial's ABS
const FILL = 1.05; // how much room the camera's first look leaves round the board: a look, no size
const NEAREST_MM = 10;
const FARTHEST_MM = 2000;
// How far a jumper or a shaped part that the step does not light is mixed toward the veil's colour (P1948). First the veil's own opacity; judged by eye in the browser.
export const DIM_3D = Number(VEIL_OPACITY);
const VEIL_COLOUR = new Color(VEIL);

// P1949: the jumpers and shaped parts that the step's spotlight lights and the step shows: what the outline goes round, in both views (the effects trial's OutlinePass found them at once at 375 px).
export function outlined(group: Object3D, step: Step3d): Object3D[] {
  const found: Object3D[] = [];
  group.traverse((object) => {
    const { step: wire, part } = object.userData as { step?: number; part?: string };
    if (!step.spotlight || !object.visible || (wire === undefined && part === undefined)) return;
    if (wire !== undefined ? step.spotlight.wires.includes(wire) : step.spotlight.parts.includes(part!)) found.push(object);
  });
  return found;
}

// The 3D view's renderer, the seam that switch_3d.ts wires: three.js today, a GLB view of export-board's file later (3D-2).
// What the 3D view draws at one step (P1948): the step's parts, jumpers and spotlight, the mounted 2D picture (the plate is its clone) and the step line for the canvas label.
export interface View3d {
  step: Step3d;
  picture: Element;
  line: string;
  dim?: boolean; // false in the Whole board view (P1949): no mix toward the veil; true or absent: as before
}
export interface Renderer3d {
  show(scene: Scene, failed?: (id: string) => void): Promise<void>; // builds the meshes and keeps the camera for the same board size; draws no plate, which step() does. `failed` hears a part whose kept model did not load (it lies flat)
  step(view: View3d): Promise<void>; // the plate and the lit meshes of one step; the camera stays
  turn(degrees: number): void;
  fromAbove(): void;
  reset(): void;
  zoom(factor: number): void; // under 1 nearer, over 1 farther
  partAt(clientX: number, clientY: number): string | null; // the part under a point of the page (P1953): a scene's parts[].id, or null
  clear(): void;
}

// The board's meshes: one flat plane, face up, that carries the plate (its own material, the plate set later with none). The group's corner is the scene's view_box corner.
// P1892: a board with a thickness and an outline (its record's) stands on a slab of them, its top at y 0 under the parts; the plane is then the table, the thickness
// below, with the margin and what lies off the board. One material and one texture serve both, so step() sets the plate once. P2037 PR 7a-2: with a relief too, the body with its holes and its
// channel (board_relief_3d.ts) stands on a plain table in the place of both, and `userData.relief` is its answer, whose two materials step() sets.
export function buildBoard(board: Board3d, plate: Texture | null): Group {
  const group = new Group();
  const [w, d] = board.size;
  const top = new MeshStandardMaterial({ color: plate ? 0xffffff : SIDES, map: plate, roughness: 0.6 });
  group.userData.top = top;
  const relief = reliefOf(board, top, SIDES);
  group.userData.relief = relief;
  if (relief) return group.add(...relief.meshes);
  // a plane faces +z with its uv up the sheet; turned about x it faces up and its uv runs up the sheet toward -z, as the picture does
  const table = new Mesh(new PlaneGeometry(w, d).rotateX(-Math.PI / 2), top);
  table.position.set(w / 2, 0, d / 2);
  table.receiveShadow = true;
  group.add(table);
  if (board.thickness !== null && board.outline !== null) {
    table.position.y = -board.thickness;
    group.add(slabOf(board.outline, board.thickness, [w, d], top));
  }
  return group;
}

// The slab of the body's outline (mm from the plate's corner) and its thickness: the plastic on five faces, the plate on its top, cropped to the outline.
function slabOf([ox, oz, ow, od]: [number, number, number, number], thickness: number, [w, d]: [number, number], top: MeshStandardMaterial): Mesh {
  const geometry = new BoxGeometry(ow, thickness, od);
  const uv = geometry.getAttribute("uv");
  const normal = geometry.getAttribute("normal");
  // the top face's uv runs 0..1 along x and 1..0 down z, as the plane's: each moves to the outline's part of the plate
  for (let i = 0; i < uv.count; i++) {
    if (normal.getY(i) > 0.5) uv.setXY(i, ox / w + (uv.getX(i) * ow) / w, 1 - (oz + (1 - uv.getY(i)) * od) / d);
  }
  const sides = new MeshStandardMaterial({ color: SIDES, roughness: 0.7 });
  const slab = new Mesh(geometry, [sides, sides, top, sides, sides, sides]); // BoxGeometry's faces: +x, -x, +y, -y, +z, -z
  slab.position.set(ox + ow / 2, -thickness / 2, oz + od / 2);
  slab.castShadow = slab.receiveShadow = true;
  return slab;
}

// How far a redrawn board lies from where the last one lay (x and z, mm), so that the person's look moves with it, or null where the board's size changed
// and the camera frames it anew (P2037: an edit moves the picture's corner, and the board with it).
export function shiftOf(before: Frame | null, now: Frame): [number, number] | null {
  return before && before.size[0] === now.size[0] && before.size[1] === now.size[1] ? [now.corner[0] - before.corner[0], now.corner[1] - before.corner[1]] : null;
}
export interface Frame {
  size: [number, number]; // the body's, mm (the whole picture's with no record): what hangs past the body may change and the look stays
  corner: [number, number]; // the body's corner, mm from the plate's
}

export const frameOf = ({ outline, size }: Board3d): Frame => (outline ? { size: [outline[2], outline[3]], corner: [outline[0], outline[1]] } : { size, corner: [0, 0] });

// The parts that have a shape (P1889 step 6, part_shapes_3d.ts), each at its pins; a part with none lies flat in the plate.
export function buildParts(board: Board3d): Group {
  const group = new Group();
  for (const part of board.parts) {
    const shape = shapeOf(part, board.relief?.holes.funnel);
    if (!shape) continue;
    shape.userData.part = part.id;
    group.add(shape);
  }
  return group;
}

// A mesh that light() hid, or one inside a hidden group, is not there: three's Raycaster tests layers, not `visible`.
const isVisible = (object: Object3D | null): boolean => {
  for (let at = object; at; at = at.parent) if (at.visible === false) return false;
  return true;
};
// The part that the nearest visible hit of a ray is on (P1953): a shape is its own part, and the plate or the slab is the flat part at that point (x and z are mm from the corner).
export function hitPart(hits: Intersection[], board: Board3d): string | null {
  const hit = hits.find((one) => isVisible(one.object));
  return hit ? (partOf(hit.object) ?? flatPartAt(board, [hit.point.x, hit.point.z])) : null;
}

// What a step shows of each jumper and shaped part (P1948; since P1891 the jumpers lie flat in the plate and no mesh carries a step, until P1894 gives them a body): a jumper's mesh shows if its step is in `wires`, a shape if its part is in `parts`. With a spotlight, every
// one that it does not light has its colour mixed toward the veil by DIM_3D; the colour before the mix stays in the material, so a later step puts it back.
export function light(group: Object3D, step: Step3d, dim = true): void {
  group.traverse((object) => {
    const { step: wire, part } = object.userData as { step?: number; part?: string };
    if (wire === undefined && part === undefined) return;
    object.visible = wire !== undefined ? step.wires.includes(wire) : step.parts.includes(part!);
    const lit = !step.spotlight || (wire !== undefined ? step.spotlight.wires.includes(wire) : step.spotlight.parts.includes(part!));
    object.traverse((mesh) => {
      if (!(mesh instanceof Mesh)) return;
      for (const material of [mesh.material].flat() as MeshStandardMaterial[]) {
        material.userData.base ??= material.color.clone(); // a material may be on two meshes (the LED's glass): the first save is the base
        material.userData.glow ??= material.emissive.clone(); // the LED's glass glows: the glow dims with the colour
        material.color.copy(material.userData.base);
        material.emissive.copy(material.userData.glow);
        if (!lit && dim) {
          material.color.lerp(VEIL_COLOUR, DIM_3D);
          material.emissive.lerp(VEIL_COLOUR, DIM_3D);
        }
      }
    });
  });
}

// The canvas's label with the step's line after it (P1948), so a screen reader hears the step that the picture is at.
export const labelOf = (label: string, line: string): string => `${label} ${line}.`;

// The plate: a clone of the mounted 2D picture, which is the step's picture with its veil, wires and pills (the 2D walk shows only the step's), without the
// parts drawn as shapes (`shaped`, their ids: their bodies and pin dots, every [data-part] of theirs but the caption, `.caption`, which the plate keeps so 3D names each part as 2D does, P2095; a caption over a body's footprint may be hidden by the 3D body) and without a pick's ring or a drag's marks, which
// are 2D only. Hidden elements carry display: none, so the image leaves them out. Drawn into a canvas from a data: image. The picture is the page's own checked mount
// (`parseSvg` ran in `mount`), so it does not go back through it: `style` and `aria-hidden` are not in the vocabulary.
export function trimPlate(clone: Element, w: number, h: number, shaped: string[]): Element {
  for (const gone of [...clone.querySelectorAll("[data-ring], .drag-marks")]) gone.remove();
  for (const part of [...clone.querySelectorAll("[data-part]")]) if (part.getAttribute("class") !== "caption" && shaped.includes(part.getAttribute("data-part") ?? "")) part.remove();
  clone.setAttribute("width", String(w));
  clone.setAttribute("height", String(h));
  clone.removeAttribute("style");
  return clone;
}
async function imageOf(clone: Element): Promise<HTMLImageElement> {
  const image = new Image();
  image.setAttribute("src", "data:image/svg+xml;charset=utf-8," + encodeURIComponent(new XMLSerializer().serializeToString(clone))); // the CSP's img-src data: admits it
  await image.decode();
  return image;
}
// The canvas's texture, the pictures one over the other. `veiled`: the first is tinted as the veil tints what is under it, and what is clear stays clear.
function textureOf(images: HTMLImageElement[], [, , w, h]: number[], doc: Document, veiled = false): Texture {
  const scale = Math.min(TEXTURE_SCALE, MAX_TEXTURE_PX / Math.max(w, h)); // shortcut: one decode on each step, the newest wins; upgrade if a slow device shows a lag
  const canvas = doc.createElement("canvas");
  canvas.width = Math.round(w * scale);
  canvas.height = Math.round(h * scale);
  const pen = canvas.getContext("2d");
  images.forEach((image, i) => {
    pen?.drawImage(image, 0, 0, canvas.width, canvas.height);
    if (!pen || !veiled || i > 0) return;
    Object.assign(pen, { globalCompositeOperation: "source-atop", globalAlpha: DIM_3D, fillStyle: VEIL });
    pen.fillRect(0, 0, canvas.width, canvas.height);
    Object.assign(pen, { globalCompositeOperation: "source-over", globalAlpha: 1 });
  });
  const texture = new CanvasTexture(canvas);
  texture.colorSpace = SRGBColorSpace;
  return texture;
}

export async function plateOf(picture: Element, viewBox: number[], doc: Document = document, shaped: string[] = []): Promise<Texture> {
  return textureOf([await imageOf(trimPlate(picture.cloneNode(true) as Element, viewBox[2], viewBox[3], shaped))], viewBox, doc);
}

// P2037 PR 7a-2: the plate of a board with a relief is two pictures, so that a wire lies over the holes and the channel and what is printed lies on the face. `layerOf` keeps one layer of a
// trimmed plate: "board" is what is printed on the board and the table (a mark of the root with no part; the notes) and the step's veil, without the channel's painted band (the box with
// no round corner that is as wide as the body, `width` in px); "under" and "raised" are what lies on the board, under the veil and over it.
export function layerOf(clone: Element, layer: "board" | "under" | "raised", width: number): Element {
  const children = [...clone.children];
  const veil = children.findIndex((child) => child.getAttribute("class") === "step-veil");
  children.forEach((child, i) => {
    if (child.tagName === "defs") return;
    const printed = i === veil || (child.tagName !== "g" && child.getAttribute("data-part") === null && [null, "note"].includes(child.getAttribute("class")));
    const band = child.tagName === "rect" && child.getAttribute("rx") === null && Number(child.getAttribute("width")) === width;
    const own = printed ? "board" : veil >= 0 && i > veil ? "raised" : "under";
    if (band || own !== layer) child.remove();
  });
  return clone;
}
async function layersOf(picture: Element, viewBox: number[], doc: Document, shaped: string[], width: number, veiled: boolean): Promise<Texture[]> {
  const image = (layer: "board" | "under" | "raised") => imageOf(layerOf(trimPlate(picture.cloneNode(true) as Element, viewBox[2], viewBox[3], shaped), layer, width));
  const [board, under, raised] = await Promise.all([image("board"), image("under"), image("raised")]);
  return [textureOf([board], viewBox, doc), textureOf([under, raised], viewBox, doc, veiled)];
}

// The stage in the page: one ThreeStage for the page's life (a redraw makes no new context), drawn on each turn of the controls only.
// Nothing animates, so a person who asks for reduced motion sees no motion. `lost` is called when the browser takes the context away.
export class ThreeBoardRenderer implements Renderer3d {
  private readonly stage: ThreeStage; // it throws where there is no WebGL
  private readonly canvas: HTMLCanvasElement;
  private board: Group | null = null;
  private board3d: Board3d | null = null; // what the board was built from: partAt's flat parts
  private frame: Frame | null = null; // a show of the same size keeps the camera
  private box: number[] = [0, 0, 1, 1]; // the scene's view_box: the plate's size
  private bodyWidth = 0; // the board's body in px, which finds the channel's painted band
  private shaped: string[] = []; // the parts drawn as shapes or as a model, which the plate leaves out
  private lastView: View3d | null = null; // the step that a late model redraws
  private shown = 0; // the number of the newest show, step or clear: an older plate that ends after it is dropped

  constructor(private readonly holder: HTMLElement, private readonly label: string, lost: () => void) {
    this.stage = new ThreeStage(holder);
    this.canvas = holder.querySelector("canvas")!;
    this.canvas.setAttribute("aria-label", label);
    this.canvas.addEventListener("webglcontextlost", lost);
    this.canvas.style.touchAction = "none"; // a drag up or down turns the board (the stage would let it scroll the page)
    holder.style.color = RING; // the stage outlines in the holder's colour
    this.stage.controls.enablePan = true;
  }

  async show(scene: Scene, failed: (id: string) => void = () => {}, models?: ModelLoad): Promise<void> {
    const board = board3dOf(scene);
    if (!board) throw new Error("The 3D view draws a breadboard only.");
    this.shown++;
    const [left, far, w, d] = tableOf(board) ?? [0, 0, ...board.size]; // what the camera frames
    const frame = frameOf(board);
    const shift = shiftOf(this.frame, frame); // an Undo or a redraw: the person's look stays
    const { controls } = this.stage, camera = controls.object as PerspectiveCamera;
    const look = shift && [camera.position.clone(), controls.target.clone()].map((point) => point.add(new Vector3(shift[0], 0, shift[1])));
    this.lastView = null;
    this.box = scene.view_box ?? this.box;
    this.bodyWidth = scene.surface.outline?.[2] ?? 0;
    this.shaped = board.parts.filter((part) => part.look && part.look.kind !== "stored").map((part) => part.id);
    this.board3d = { ...board, parts: board.parts.map((part) => (part.look?.kind === "stored" ? { ...part, look: null } : part)) }; // a model not here yet is a flat part to pick
    const built = (this.board = buildBoard(board, null));
    built.add(buildParts(board));
    this.stage.showObject(built); // it drops and frees the board before
    this.frame = frame;
    controls.minDistance = NEAREST_MM; // the stage's own limits are of the whole thing's size, too far to read one part
    controls.maxDistance = FARTHEST_MM;
    controls.target.set(left + w / 2, 0, far + d / 2);
    camera.position.copy(controls.target).add(this.firstLook(camera, w, d)); // from the front, above: the sheet's way up stays far
    controls.update();
    controls.saveState(); // Reset view goes here, also where the look is kept
    if (look) {
      camera.position.copy(look[0]);
      controls.target.copy(look[1]);
      controls.update();
    }
    for (const part of board.parts) if (part.look?.kind === "stored") void this.addBody(built, part, models, failed);
  }

  // A kept model, late: the part's meshes join the board and the plate is drawn again without its picture. No show, no fit and no camera move. A board that was rebuilt or cleared meanwhile drops it.
  private async addBody(built: Group, part: Part3d, models: ModelLoad | undefined, failed: (id: string) => void): Promise<void> {
    const body = await models?.(part).catch(() => null);
    const next = arrived({ board: this.board, shaped: this.shaped, board3d: this.board3d }, built, part);
    if (!next) return;
    if (!body) return failed(part.id);
    body.userData.part = part.id;
    built.add(body);
    this.shaped = next.shaped;
    this.board3d = next.board3d;
    if (this.lastView) await this.step(this.lastView).catch(() => {}); // shortcut: a plate that fails here keeps the old one; the next step draws it again
    else this.stage.outline([]); // the stage draws when its outline is set
  }

  // The plate and the lit meshes of one step; the camera stays. A newer step, show or clear wins over an older plate that ends later.
  async step(view: View3d): Promise<void> {
    this.lastView = view; // a late model draws this step again
    const board = this.board;
    if (!board) return;
    const mine = ++this.shown;
    const { top, relief } = board.userData as { top: MeshStandardMaterial; relief?: Relief | null };
    const veiled = view.step.spotlight !== null && view.dim !== false;
    const doc = this.holder.ownerDocument;
    const plates = relief ? await layersOf(view.picture, this.box, doc, this.shaped, this.bodyWidth, veiled) : [await plateOf(view.picture, this.box, doc, this.shaped)];
    if (mine !== this.shown) return plates.forEach((plate) => plate.dispose());
    [top, ...(relief ? [relief.over] : [])].forEach((material, i) => {
      plates[i].anisotropy = 16; // the plate's text stays sharp at a low look; three lowers it to what the device can
      material.map?.dispose();
      material.map = plates[i];
      material.color.set(0xffffff);
      material.visible = true;
      material.needsUpdate = true;
    });
    for (const material of relief?.dims ?? []) material.color.copy(material.userData.base).lerp(VEIL_COLOUR, veiled ? DIM_3D : 0); // the holes, the channel and the table dim with the face
    light(board, view.step, view.dim);
    this.canvas.setAttribute("aria-label", labelOf(this.label, view.line));
    this.stage.outline(outlined(board, view.step).flatMap((object) => (object.userData.part as string | undefined) ?? [])); // P1949: the step's own parts; this draws
  }

  // Turn the board by `degrees` about the up axis through its middle (a positive turn is to the left).
  turn(degrees: number): void {
    this.stage.turn(degrees);
  }

  // Straight down, the sheet's way up at the top: the 2D sheet, with depth.
  fromAbove(): void {
    this.stage.fromAbove();
  }

  reset(): void {
    this.stage.controls.reset(); // to the first look, not the stage's own
  }

  zoom(factor: number): void {
    this.stage.zoom(factor);
  }

  // The same look once more: the canvas can be read right after a draw only.
  redraw(): void {
    this.stage.controls.dispatchEvent({ type: "change" });
  }

  partAt(clientX: number, clientY: number): string | null {
    return this.board3d ? hitPart(this.stage.hitsAt(clientX, clientY), this.board3d) : null;
  }

  clear(): void {
    this.shown++;
    this.stage.showObject(new Group());
    this.lastView = null;
    this.board = null;
    this.frame = null;
    this.board3d = null;
  }

  // The camera's first place from the board's middle: from the front and above, as near as lets the whole board fill the 3:2 frame.
  private firstLook(camera: PerspectiveCamera, w: number, d: number): Vector3 {
    const way = new Vector3(0, 0.9, 1.1).normalize();
    const tall = Math.tan((camera.fov * Math.PI) / 360);
    const across = (w / 2) / (tall * 1.5) + (d / 2) * way.z; // the frame is 3:2; the board's near edge, half its depth nearer, is the widest
    const deep = ((d / 2) * way.y) / tall; // the board's depth, foreshortened by the look's slope
    return way.multiplyScalar(Math.max(across, deep) * FILL);
  }
}
