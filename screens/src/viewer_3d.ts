// The 3D view's three.js renderer (P1889): the board as one flat plane that carries the scene's own picture, wires included (the plate), and, on a
// board whose record gives a thickness and an outline (P1892), a slab of them under the plate's crop; no size of a wire is in the scene yet (P1891). One unit is one mm; x runs along the sheet, z down it, y up. The only thing fetched
// is a kept model, late (P2037 PR 2b-2, model_3d.ts): its part lies flat in the plate until the model arrives, and stays flat if it does not. The plate is the scene's SVG, drawn into a canvas. `buildBoard` needs no WebGL (a bun test runs it); the renderer and the plate are
// checked in Chrome, as viewer.ts's mount is.
import {
  BoxGeometry, CanvasTexture, Color, DirectionalLight, Group, HemisphereLight, type Intersection, Mesh, MeshStandardMaterial, type Object3D, PerspectiveCamera,
  PlaneGeometry, Raycaster, Scene as World, SRGBColorSpace, type Texture, Vector2, Vector3, WebGLRenderer, type WebGLRenderTarget,
} from "three";
import { OutlinePass } from "three/examples/jsm/postprocessing/OutlinePass.js";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { type Board3d, board3dOf, flatPartAt, type Part3d, type Step3d } from "./board_3d";
import { arrived, type ModelLoad } from "./model_3d";
import { shapeOf } from "./part_shapes_3d";
import type { Scene } from "./scene";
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
// below, with the margin and what lies off the board. One material and one texture serve both, so step() sets the plate once.
export function buildBoard(board: Board3d, plate: Texture | null): Group {
  const group = new Group();
  const [w, d] = board.size;
  const top = new MeshStandardMaterial({ color: plate ? 0xffffff : SIDES, map: plate, roughness: 0.6 });
  group.userData.top = top;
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

// The parts that have a shape (P1889 step 6, part_shapes_3d.ts), each at its pins; a part with none lies flat in the plate.
export function buildParts(board: Board3d): Group {
  const group = new Group();
  for (const part of board.parts) {
    const shape = shapeOf(part);
    if (!shape) continue;
    shape.userData.part = part.id;
    group.add(shape);
  }
  return group;
}

// The part id of a mesh or of the group it stands in (buildParts sets it on the shape), or null: the plate and the slab carry none.
function partOf(object: Object3D | null): string | null {
  for (let at = object; at; at = at.parent) if (typeof at.userData.part === "string") return at.userData.part;
  return null;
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
export async function plateOf(picture: Element, viewBox: number[], doc: Document = document, shaped: string[] = []): Promise<Texture> {
  const [, , w, h] = viewBox;
  const clone = trimPlate(picture.cloneNode(true) as Element, w, h, shaped);
  const image = new Image();
  image.setAttribute("src", "data:image/svg+xml;charset=utf-8," + encodeURIComponent(new XMLSerializer().serializeToString(clone))); // the CSP's img-src data: admits it
  await image.decode();
  const scale = Math.min(TEXTURE_SCALE, MAX_TEXTURE_PX / Math.max(w, h)); // shortcut: one decode on each step, the newest wins; upgrade if a slow device shows a lag
  const canvas = doc.createElement("canvas");
  canvas.width = Math.round(w * scale);
  canvas.height = Math.round(h * scale);
  canvas.getContext("2d")?.drawImage(image, 0, 0, canvas.width, canvas.height);
  const texture = new CanvasTexture(canvas);
  texture.colorSpace = SRGBColorSpace;
  return texture;
}

// The most device pixels per CSS pixel the view draws at rest (P2037): a look, not a size. A sharp screen of 3 costs more than twice
// the pixels of 2 and looks no sharper on a board this small.
export const MAX_PIXEL_RATIO = 2;
// The pixel ratio to draw at: the screen's, capped at MAX_PIXEL_RATIO, and 1 at most while a drag turns the board, so the turn is smooth.
export const pixelRatioOf = (device: number, turning: boolean): number => Math.min(device, turning ? 1 : MAX_PIXEL_RATIO);

// three.js in the page: one WebGLRenderer for the page's life (a redraw makes no new context), drawn on each turn of the controls only.
// Nothing animates, so a person who asks for reduced motion sees no motion. `lost` is called when the browser takes the context away.
export class ThreeBoardRenderer implements Renderer3d {
  private readonly renderer: WebGLRenderer;
  private readonly world = new World();
  private readonly camera = new PerspectiveCamera(35, 1.5, 1, 5000);
  private readonly controls: OrbitControls;
  private board: Group | null = null;
  private board3d: Board3d | null = null; // what the board was built from: partAt's flat parts
  private readonly raycaster = new Raycaster();
  private size: [number, number] | null = null; // the board's size in mm: a show of the same size keeps the camera
  private box: number[] = [0, 0, 1, 1]; // the scene's view_box: the plate's size
  private shaped: string[] = []; // the parts drawn as shapes or as a model, which the plate leaves out
  private lastView: View3d | null = null; // the step that a late model redraws
  private readonly outline: OutlinePass;
  private shown = 0; // the number of the newest show, step or clear: an older plate that ends after it is dropped
  private held = false; // a pointer is down on the canvas
  private turning = false; // the controls changed the view while it was down: a drag turns the board (a wheel tick or a click never sets it)

  constructor(private readonly holder: HTMLElement, private readonly label: string, lost: () => void) {
    this.renderer = new WebGLRenderer({ antialias: true });
    this.renderer.shadowMap.enabled = true;
    const canvas = this.renderer.domElement;
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", label);
    holder.replaceChildren(canvas);
    canvas.addEventListener("webglcontextlost", lost);
    this.world.background = new Color(0xdedcd6);
    this.world.add(new HemisphereLight(0xffffff, 0x8a8578, 1.2));
    const sun = new DirectionalLight(0xffffff, 1.5);
    sun.position.set(-60, 160, -40);
    sun.castShadow = true;
    this.world.add(sun);
    // P1949: the outline of the step's own meshes. The plain draw runs first and the ring goes on top, so a see-through material blends the same way on every step (P2049).
    this.outline = new OutlinePass(new Vector2(1, 1), this.world, this.camera);
    Object.assign(this.outline, { edgeStrength: 10, edgeThickness: 4, edgeGlow: 0 });
    this.outline.visibleEdgeColor.set(RING);
    this.outline.hiddenEdgeColor.set(RING);
    this.controls = new OrbitControls(this.camera, canvas);
    // P1891: the board is seen from above. P1892 keeps the limit: the table under the slab is a one-sided plane, so from below nothing shows and the parts would float
    this.controls.maxPolarAngle = Math.PI / 2;
    // P2037: a drag draws at ratio 1, and its end draws sharp again; a refit runs only when the ratio changes
    canvas.addEventListener("pointerdown", () => void (this.held = true));
    this.controls.addEventListener("change", () => {
      this.turning ||= this.held;
      this.refit();
    });
    this.controls.addEventListener("end", () => {
      this.held = this.turning = false;
      this.refit();
    });
    new ResizeObserver(() => this.fit()).observe(holder);
  }

  async show(scene: Scene, failed: (id: string) => void = () => {}, models?: ModelLoad): Promise<void> {
    const board = board3dOf(scene);
    if (!board) throw new Error("The 3D view draws a breadboard only.");
    this.shown++;
    const [w, d] = board.size;
    const same = this.size !== null && this.size[0] === w && this.size[1] === d; // an Undo or a redraw: the person's look stays
    this.remove();
    this.box = scene.view_box ?? this.box;
    this.shaped = board.parts.filter((part) => part.look && part.look.kind !== "stored").map((part) => part.id);
    this.board3d = { ...board, parts: board.parts.map((part) => (part.look?.kind === "stored" ? { ...part, look: null } : part)) }; // a model not here yet is a flat part to pick
    const built = (this.board = buildBoard(board, null));
    built.add(buildParts(board));
    this.world.add(built);
    this.size = [w, d];
    const sun = this.world.children.find((child): child is DirectionalLight => child instanceof DirectionalLight);
    if (sun) Object.assign(sun.shadow.camera, { left: -w, right: w, top: d, bottom: -d });
    if (!same) {
      this.controls.target.set(w / 2, 0, d / 2);
      this.camera.position.set(w / 2, 0, d / 2).add(this.firstLook(w, d)); // from the front, above: the sheet's way up stays far
      this.controls.update();
      this.controls.saveState();
    }
    this.fit();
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
    else this.draw();
  }

  // The plate and the lit meshes of one step; the camera stays. A newer step, show or clear wins over an older plate that ends later.
  async step(view: View3d): Promise<void> {
    this.lastView = view; // a late model draws this step again
    const board = this.board;
    if (!board) return;
    const mine = ++this.shown;
    const plate = await plateOf(view.picture, this.box, this.holder.ownerDocument, this.shaped);
    if (mine !== this.shown) return plate.dispose();
    plate.anisotropy = this.renderer.capabilities.getMaxAnisotropy(); // the plate's text stays sharp at a low look
    const top = board.userData.top as MeshStandardMaterial;
    top.map?.dispose();
    top.map = plate;
    top.color.set(0xffffff);
    top.needsUpdate = true;
    light(board, view.step, view.dim);
    this.outline.selectedObjects = outlined(board, view.step);
    this.renderer.domElement.setAttribute("aria-label", labelOf(this.label, view.line));
    this.draw();
  }

  // Turn the board by `degrees` about the up axis through its middle (a positive turn is to the left).
  turn(degrees: number): void {
    const target = this.controls.target;
    const offset = this.camera.position.clone().sub(target).applyAxisAngle(new Vector3(0, 1, 0), (degrees * Math.PI) / 180);
    this.camera.position.copy(target).add(offset);
    this.controls.update();
  }

  // Straight down, the sheet's way up at the top: the 2D sheet, with depth.
  fromAbove(): void {
    const target = this.controls.target;
    const far = this.camera.position.distanceTo(target);
    this.camera.position.set(target.x, target.y + far, target.z + far * 1e-4); // a hair to the front keeps OrbitControls' up
    this.controls.update();
  }

  reset(): void {
    this.controls.reset();
  }

  zoom(factor: number): void {
    const target = this.controls.target;
    const offset = this.camera.position.clone().sub(target);
    offset.setLength(Math.min(FARTHEST_MM, Math.max(NEAREST_MM, offset.length() * factor)));
    this.camera.position.copy(target).add(offset);
    this.controls.update();
  }

  partAt(clientX: number, clientY: number): string | null {
    if (!this.board || !this.board3d) return null;
    const box = this.renderer.domElement.getBoundingClientRect();
    this.raycaster.setFromCamera(new Vector2(((clientX - box.left) / box.width) * 2 - 1, -((clientY - box.top) / box.height) * 2 + 1), this.camera);
    return hitPart(this.raycaster.intersectObject(this.board, true), this.board3d);
  }

  clear(): void {
    this.shown++;
    this.remove();
  }


  // The camera's first place from the board's middle: from the front and above, as near as lets the whole board fill the 3:2 frame.
  private firstLook(w: number, d: number): Vector3 {
    const way = new Vector3(0, 0.9, 1.1).normalize();
    const tall = Math.tan((this.camera.fov * Math.PI) / 360);
    const across = (w / 2) / (tall * 1.5) + (d / 2) * way.z; // the frame is 3:2; the board's near edge, half its depth nearer, is the widest
    const deep = ((d / 2) * way.y) / tall; // the board's depth, foreshortened by the look's slope
    return way.multiplyScalar(Math.max(across, deep) * FILL);
  }

  private remove(): void {
    if (!this.board) return;
    this.world.remove(this.board);
    this.board.traverse((child) => {
      if (!(child instanceof Mesh)) return;
      child.geometry.dispose();
      for (const material of [child.material].flat()) {
        (material as MeshStandardMaterial).map?.dispose();
        material.dispose();
      }
    });
    this.board = null;
    this.lastView = null;
    this.outline.selectedObjects = [];
    this.size = null;
    this.board3d = null;
  }

  private fit(): void {
    const width = this.holder.clientWidth;
    if (!width) return;
    const height = Math.round(width / 1.5); // the stage's 3:2
    this.renderer.setPixelRatio(this.pixelRatio());
    this.renderer.setSize(width, height, false);
    this.outline.setSize(width * this.renderer.getPixelRatio(), height * this.renderer.getPixelRatio()); // the pass's buffers are in device pixels
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
    this.draw();
  }

  private pixelRatio(): number {
    return pixelRatioOf(this.holder.ownerDocument.defaultView?.devicePixelRatio ?? 1, this.turning);
  }

  // A new size of buffers only when the ratio changes (a drag starts or ends), else only a draw.
  private refit(): void {
    if (this.pixelRatio() !== this.renderer.getPixelRatio()) this.fit();
    else this.draw();
  }

  private draw(): void {
    this.renderer.render(this.world, this.camera);
    // null buffers: the pass adds its ring onto the canvas; Pass.d.ts types them as render targets
    if (this.outline.selectedObjects.length > 0) this.outline.render(this.renderer, null as unknown as WebGLRenderTarget, null as unknown as WebGLRenderTarget, 0, false);
  }
}
