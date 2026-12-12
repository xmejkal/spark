// The 3D view's three.js renderer (P1889): the board as a slab whose top is the scene's own picture with no wires (the plate), each jumper
// a tube that arches from hole to hole. One unit is one mm; x runs along the sheet, z down it, y up. Nothing is fetched and nothing loads:
// the plate is the scene's SVG, drawn into a canvas. `buildBoard` needs no WebGL (a bun test runs it); the renderer and the plate are
// checked in Chrome, as viewer.ts's mount is.
import {
  BoxGeometry, CanvasTexture, Color, DirectionalLight, Group, HemisphereLight, Mesh, MeshStandardMaterial, type Object3D, PerspectiveCamera,
  HalfFloatType, QuadraticBezierCurve3, Scene as World, SRGBColorSpace, type Texture, TubeGeometry, Vector2, Vector3, WebGLRenderer, WebGLRenderTarget,
} from "three";
import { EffectComposer } from "three/examples/jsm/postprocessing/EffectComposer.js";
import { OutlinePass } from "three/examples/jsm/postprocessing/OutlinePass.js";
import { OutputPass } from "three/examples/jsm/postprocessing/OutputPass.js";
import { RenderPass } from "three/examples/jsm/postprocessing/RenderPass.js";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { type Board3d, board3dOf, BOARD_THICKNESS_MM, type Step3d, WIRE_RADIUS_MM, WIRE_RISE_MM } from "./board_3d";
import { shapeOf } from "./part_shapes_3d";
import type { Scene } from "./scene";
import { RING, VEIL, VEIL_OPACITY } from "./step_veil";

// The plate's canvas pixels per pixel of the scene: sharp text at a near look, at most MAX_TEXTURE_PX on a side.
const TEXTURE_SCALE = 4;
const MAX_TEXTURE_PX = 4096;
const SIDES = 0xe9e6da; // the board's plastic, the trial's ABS
const NO_COLOUR = "#7a7a7a"; // a wire whose colour the sheet does not show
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
  show(scene: Scene): Promise<void>; // builds the meshes and keeps the camera for the same board size; draws no plate, which step() does
  step(view: View3d): Promise<void>; // the plate and the lit meshes of one step; the camera stays
  turn(degrees: number): void;
  fromAbove(): void;
  reset(): void;
  zoom(factor: number): void; // under 1 nearer, over 1 farther
  clear(): void;
}

// The board's meshes: one slab, its top the plate (its own material, the plate set later with none), and one tube per wire. The group's corner is the scene's view_box corner.
export function buildBoard(board: Board3d, plate: Texture | null): Group {
  const group = new Group();
  const [w, d] = board.size;
  const side = new MeshStandardMaterial({ color: SIDES, roughness: 0.6 });
  const top = new MeshStandardMaterial({ color: plate ? 0xffffff : SIDES, map: plate, roughness: 0.6 });
  group.userData.top = top;
  // BoxGeometry's faces: +x, -x, +y (the top), -y, +z, -z; the top's uv runs along x and up the sheet, as the picture does
  const slab = new Mesh(new BoxGeometry(w, BOARD_THICKNESS_MM, d), [side, side, top, side, side, side]);
  slab.position.set(w / 2, -BOARD_THICKNESS_MM / 2, d / 2);
  slab.receiveShadow = true;
  group.add(slab);
  for (const wire of board.wires) {
    const from = new Vector3(wire.from[0], 0, wire.from[1]);
    const to = new Vector3(wire.to[0], 0, wire.to[1]);
    const peak = from.clone().add(to).multiplyScalar(0.5).setY(2 * WIRE_RISE_MM); // a quadratic's middle is half its control's height
    const tube = new Mesh(new TubeGeometry(new QuadraticBezierCurve3(from, peak, to), 32, WIRE_RADIUS_MM, 8),
      new MeshStandardMaterial({ color: new Color(wire.colour ?? NO_COLOUR), roughness: 0.5 }));
    tube.userData.step = wire.step;
    tube.castShadow = true;
    group.add(tube);
  }
  return group;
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

// What a step shows of each jumper and shaped part (P1948): a tube shows if its step is in `wires`, a shape if its part is in `parts`. With a spotlight, every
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

// The plate: a clone of the mounted 2D picture, which is the step's picture with its veil and rings, with no wires and no pills (every g[data-step]), without the
// parts drawn as shapes (`shaped`, their ids: their bodies, pin dots and captions, every [data-part] of theirs) and without a pick's ring or a drag's marks, which
// are 2D only. Hidden elements carry display: none, so the image leaves them out. Drawn into a canvas from a data: image. The picture is the page's own checked mount
// (`parseSvg` ran in `mount`), so it does not go back through it: `style` and `aria-hidden` are not in the vocabulary.
export function trimPlate(clone: Element, w: number, h: number, shaped: string[]): Element {
  for (const gone of [...clone.querySelectorAll("g[data-step], [data-ring], .drag-marks")]) gone.remove();
  for (const part of [...clone.querySelectorAll("[data-part]")]) if (shaped.includes(part.getAttribute("data-part") ?? "")) part.remove();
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

// three.js in the page: one WebGLRenderer for the page's life (a redraw makes no new context), drawn on each turn of the controls only.
// Nothing animates, so a person who asks for reduced motion sees no motion. `lost` is called when the browser takes the context away.
export class ThreeBoardRenderer implements Renderer3d {
  private readonly renderer: WebGLRenderer;
  private readonly world = new World();
  private readonly camera = new PerspectiveCamera(35, 1.5, 1, 5000);
  private readonly controls: OrbitControls;
  private board: Group | null = null;
  private size: [number, number] | null = null; // the board's size in mm: a show of the same size keeps the camera
  private box: number[] = [0, 0, 1, 1]; // the scene's view_box: the plate's size
  private shaped: string[] = []; // the parts drawn as shapes, which the plate leaves out
  private readonly composer: EffectComposer;
  private readonly outline: OutlinePass;
  private shown = 0; // the number of the newest show, step or clear: an older plate that ends after it is dropped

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
    // P1949: the outline of the step's own meshes. The composer draws only when `draw` runs (on a step, a turn or a size change), as the plain render did: about 30 ms a frame in the trial.
    this.composer = new EffectComposer(this.renderer, new WebGLRenderTarget(1, 1, { samples: 4, type: HalfFloatType }));
    this.composer.addPass(new RenderPass(this.world, this.camera));
    this.outline = new OutlinePass(new Vector2(1, 1), this.world, this.camera);
    Object.assign(this.outline, { edgeStrength: 10, edgeThickness: 4, edgeGlow: 0 });
    this.outline.visibleEdgeColor.set(RING);
    this.outline.hiddenEdgeColor.set(RING);
    this.composer.addPass(this.outline);
    this.composer.addPass(new OutputPass());
    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.addEventListener("change", () => this.draw());
    new ResizeObserver(() => this.fit()).observe(holder);
  }

  async show(scene: Scene): Promise<void> {
    const board = board3dOf(scene);
    if (!board) throw new Error("The 3D view draws a breadboard only.");
    this.shown++;
    const [w, d] = board.size;
    const same = this.size !== null && this.size[0] === w && this.size[1] === d; // an Undo or a redraw: the person's look stays
    this.remove();
    this.box = scene.view_box ?? this.box;
    this.shaped = board.parts.filter((part) => part.look).map((part) => part.id);
    this.board = buildBoard(board, null);
    this.board.add(buildParts(board));
    this.world.add(this.board);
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
  }

  // The plate and the lit meshes of one step; the camera stays. A newer step, show or clear wins over an older plate that ends later.
  async step(view: View3d): Promise<void> {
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

  clear(): void {
    this.shown++;
    this.remove();
  }


  // The camera's first place from the board's middle: from the front and above, as near as lets the whole board fill the 3:2 frame.
  private firstLook(w: number, d: number): Vector3 {
    const way = new Vector3(0, 0.9, 1.1).normalize();
    const tall = Math.tan((this.camera.fov * Math.PI) / 360);
    const across = (w / 2) / (tall * 1.5) + (d / 2) * way.z; // the frame is 3:2; the board's near edge, half its depth nearer, is the widest
    const deep = ((d / 2) * way.y + BOARD_THICKNESS_MM) / tall; // the board's depth, foreshortened by the look's slope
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
    this.outline.selectedObjects = [];
    this.size = null;
  }

  private fit(): void {
    const width = this.holder.clientWidth;
    if (!width) return;
    const height = Math.round(width / 1.5); // the stage's 3:2
    this.renderer.setPixelRatio(this.holder.ownerDocument.defaultView?.devicePixelRatio ?? 1);
    this.renderer.setSize(width, height, false);
    this.composer.setPixelRatio(this.renderer.getPixelRatio());
    this.composer.setSize(width, height);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
    this.draw();
  }

  private draw(): void {
    if (this.outline.selectedObjects.length > 0) this.composer.render();
    else this.renderer.render(this.world, this.camera);
  }
}
