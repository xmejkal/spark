// The 3D view's three.js renderer (P1889): the board as a slab whose top is the scene's own picture with no wires (the plate), each jumper
// a tube that arches from hole to hole. One unit is one mm; x runs along the sheet, z down it, y up. Nothing is fetched and nothing loads:
// the plate is the scene's SVG, drawn into a canvas. `buildBoard` needs no WebGL (a bun test runs it); the renderer and the plate are
// checked in Chrome, as viewer.ts's mount is.
import {
  BoxGeometry, CanvasTexture, Color, DirectionalLight, Group, HemisphereLight, Mesh, MeshStandardMaterial, PerspectiveCamera,
  QuadraticBezierCurve3, Scene as World, SRGBColorSpace, type Texture, TubeGeometry, Vector3, WebGLRenderer,
} from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { type Board3d, board3dOf, BOARD_THICKNESS_MM, WIRE_RADIUS_MM, WIRE_RISE_MM } from "./board_3d";
import { shapeOf } from "./part_shapes_3d";
import { parseSvg } from "./safe_svg";
import type { Scene } from "./scene";

// The plate's canvas pixels per pixel of the scene: sharp text at a near look, at most MAX_TEXTURE_PX on a side.
const TEXTURE_SCALE = 4;
const MAX_TEXTURE_PX = 4096;
const SIDES = 0xe9e6da; // the board's plastic, the trial's ABS
const NO_COLOUR = "#7a7a7a"; // a wire whose colour the sheet does not show
const FILL = 1.05; // how much room the camera's first look leaves round the board: a look, no size
const NEAREST_MM = 10;
const FARTHEST_MM = 2000;

// The 3D view's renderer, the seam that switch_3d.ts wires: three.js today, a GLB view of export-board's file later (3D-2).
export interface Renderer3d {
  show(scene: Scene): Promise<void>;
  turn(degrees: number): void;
  fromAbove(): void;
  reset(): void;
  zoom(factor: number): void; // under 1 nearer, over 1 farther
  clear(): void;
}

// The board's meshes: one slab, its top the plate (or plain with none), and one tube per wire. The group's corner is the scene's view_box corner.
export function buildBoard(board: Board3d, plate: Texture | null): Group {
  const group = new Group();
  const [w, d] = board.size;
  const side = new MeshStandardMaterial({ color: SIDES, roughness: 0.6 });
  const top = plate ? new MeshStandardMaterial({ map: plate, roughness: 0.6 }) : side;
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
    if (shape) group.add(shape);
  }
  return group;
}

// The plate: the scene's picture with no wires and no pills (every g[data-step]) and without the parts drawn as shapes (`shaped`, their
// ids): their bodies, pin dots and captions, every [data-part] of theirs. Drawn into a canvas; the picture goes in only through parseSvg.
export async function plateOf(scene: Scene, doc: Document = document, shaped: string[] = []): Promise<Texture> {
  const parsed = parseSvg(scene.svg ?? "");
  if (typeof parsed === "string") throw new Error("The scene's picture is " + parsed + ".");
  for (const wire of [...parsed.querySelectorAll("g[data-step]")]) wire.remove();
  for (const part of [...parsed.querySelectorAll("[data-part]")]) if (shaped.includes(part.getAttribute("data-part") ?? "")) part.remove();
  const text = new XMLSerializer().serializeToString(parsed);
  const image = new Image();
  image.setAttribute("src", "data:image/svg+xml;charset=utf-8," + encodeURIComponent(text)); // the CSP's img-src data: admits it
  await image.decode();
  const [, , w, h] = scene.view_box ?? [0, 0, 1, 1];
  const scale = Math.min(TEXTURE_SCALE, MAX_TEXTURE_PX / Math.max(w, h));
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
  private shown = 0; // the number of the newest show or clear: an older show that ends after it adds nothing

  constructor(private readonly holder: HTMLElement, label: string, lost: () => void) {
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
    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.addEventListener("change", () => this.draw());
    new ResizeObserver(() => this.fit()).observe(holder);
  }

  async show(scene: Scene): Promise<void> {
    const board = board3dOf(scene);
    if (!board) throw new Error("The 3D view draws a breadboard only.");
    const mine = ++this.shown;
    const plate = await plateOf(scene, this.holder.ownerDocument, board.parts.filter((part) => part.look).map((part) => part.id));
    if (mine !== this.shown) return plate.dispose(); // a newer show or a clear came while the plate was drawn
    plate.anisotropy = this.renderer.capabilities.getMaxAnisotropy(); // the plate's text stays sharp at a low look
    this.remove();
    this.board = buildBoard(board, plate);
    this.board.add(buildParts(board));
    this.world.add(this.board);
    const [w, d] = board.size;
    const sun = this.world.children.find((child): child is DirectionalLight => child instanceof DirectionalLight);
    if (sun) Object.assign(sun.shadow.camera, { left: -w, right: w, top: d, bottom: -d });
    this.controls.target.set(w / 2, 0, d / 2);
    this.camera.position.set(w / 2, 0, d / 2).add(this.firstLook(w, d)); // from the front, above: the sheet's way up stays far
    this.controls.update();
    this.controls.saveState();
    this.fit();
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
  }

  private fit(): void {
    const width = this.holder.clientWidth;
    if (!width) return;
    const height = Math.round(width / 1.5); // the stage's 3:2
    this.renderer.setPixelRatio(this.holder.ownerDocument.defaultView?.devicePixelRatio ?? 1);
    this.renderer.setSize(width, height, false);
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
    this.draw();
  }

  private draw(): void {
    this.renderer.render(this.world, this.camera);
  }
}
