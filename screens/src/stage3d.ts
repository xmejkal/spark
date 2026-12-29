// three.js behind the seam `Stage` of view3d.ts: one renderer per thing, the camera that the person turns, an outline round the picked part. It draws only
// when something changed, so nothing moves by itself. A card that imports this file needs three.js beside this checkout: `bun install` in screens/.
// First built for Spark's boards, and moved here from it; an app with meshes of its own gives them to `showObject`. Such an app may also read
// `hitsAt`, to pick by the point or to pass over what it hid, and set `controls` (how near the camera comes, a pan) after each `showObject`.
import {
  Box3, BoxGeometry, Color, CylinderGeometry, DirectionalLight, Group, HemisphereLight, type Intersection, Mesh, MeshStandardMaterial, type Object3D, PerspectiveCamera, Raycaster, Scene, Sphere,
  SphereGeometry, Vector2, Vector3, WebGLRenderer, type WebGLRenderTarget,
} from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { OutlinePass } from "three/examples/jsm/postprocessing/OutlinePass.js";
import type { MakeStage, Shape3d, Stage } from "./view3d";

const SHAPES = { box: ([w, h, d]: number[]) => new BoxGeometry(w, h, d), ball: ([w]: number[]) => new SphereGeometry(w / 2, 32, 24), cylinder: ([w, h]: number[]) => new CylinderGeometry(w / 2, w / 2, h, 40) };
const three = (of: unknown): of is [number, number, number] => Array.isArray(of) && of.length === 3 && of.every(Number.isFinite);

// The meshes of the shapes. One that is not whole, such as of a saved screen that an AI wrote, is left out.
export function shapesGroup(shapes: Shape3d[]): Group {
  const group = new Group();
  for (const shape of shapes) {
    if (!Object.hasOwn(SHAPES, shape.kind) || !three(shape.at) || !three(shape.size)) continue;
    const mesh = new Mesh(SHAPES[shape.kind](shape.size), new MeshStandardMaterial({ color: /^#[0-9a-f]{6}$/i.test(shape.colour) ? shape.colour : "#888888", roughness: 0.6 }));
    mesh.position.set(...shape.at);
    mesh.castShadow = mesh.receiveShadow = true;
    mesh.userData.part = shape.part;
    group.add(mesh);
  }
  return group;
}

// The part of a mesh or of the group that it stands in, or null.
export function partOf(object: Object3D | null): string | null {
  for (let at = object; at; at = at.parent) if (typeof at.userData.part === "string") return at.userData.part;
  return null;
}

const MOST_RATIO = 2; // a sharper screen costs twice the pixels and looks no sharper here

export class ThreeStage implements Stage {
  private readonly renderer = new WebGLRenderer({ antialias: true, alpha: true }); // it throws where there is no WebGL
  private readonly world = new Scene();
  private readonly camera = new PerspectiveCamera(35, 1.5, 0.01, 10000);
  private readonly sun = new DirectionalLight(0xffffff, 1.5);
  readonly controls: OrbitControls;
  private readonly ring: OutlinePass;
  private readonly watch: ResizeObserver;
  private shown: Object3D | null = null;
  private radius = 0; // of what is shown: the same size keeps the look
  private readonly middle = new Vector3(); // of what is shown: the look's own target may be elsewhere, after a pan
  private turning = false;

  constructor(private readonly holder: HTMLElement) {
    const canvas = this.renderer.domElement;
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", "A 3D drawing. The parts are listed below it.");
    canvas.addEventListener("webglcontextrestored", () => this.draw()); // three.js brings the context back itself
    this.renderer.shadowMap.enabled = true;
    holder.replaceChildren(canvas);
    // the wheel scrolls the page; with Ctrl, which is also a pinch on a trackpad, it comes nearer
    holder.addEventListener("wheel", (e) => void (e.ctrlKey || e.stopPropagation()), { capture: true });
    this.sun.castShadow = true;
    this.world.add(new HemisphereLight(0xffffff, 0x8a8578, 1.2), this.sun, this.sun.target);
    this.ring = new OutlinePass(new Vector2(1, 1), this.world, this.camera);
    Object.assign(this.ring, { edgeStrength: 10, edgeThickness: 3, edgeGlow: 0 });
    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.enablePan = false;
    this.controls.maxPolarAngle = Math.PI / 2; // the thing is seen from above and from the sides
    canvas.style.touchAction = "pan-y"; // a swipe up or down scrolls the page; OrbitControls takes every touch else
    this.controls.addEventListener("start", () => void (this.turning = true));
    this.controls.addEventListener("end", () => ((this.turning = false), this.fit()));
    this.controls.addEventListener("change", () => this.fit());
    this.watch = new ResizeObserver(() => this.fit());
    this.watch.observe(holder);
  }

  show(shapes: Shape3d[]): void {
    this.showObject(shapesGroup(shapes));
  }

  showObject(object: Object3D): void {
    this.drop();
    this.shown = object;
    this.world.add(object);
    const around = new Box3().setFromObject(object).getBoundingSphere(new Sphere());
    const { center, radius } = around;
    if (!(radius > 0)) return this.fit();
    if (Math.abs(radius - this.radius) < this.radius * 0.05) { // about the same size: the person's look stays, and follows the thing
      const moved = center.clone().sub(this.middle);
      this.middle.copy(center);
      for (const at of [this.camera.position, this.controls.target, this.sun.position, this.sun.target.position]) at.add(moved);
      this.controls.update();
      return this.fit();
    }
    this.radius = radius;
    this.middle.copy(center);
    this.sun.position.copy(center).add(new Vector3(-1, 2.5, 1).multiplyScalar(radius));
    this.sun.target.position.copy(center);
    Object.assign(this.sun.shadow.camera, { left: -radius, right: radius, top: radius, bottom: -radius, near: 0.01, far: radius * 6 });
    this.sun.shadow.camera.updateProjectionMatrix();
    this.controls.target.copy(center);
    this.controls.minDistance = radius;
    this.controls.maxDistance = this.far() * 3;
    Object.assign(this.camera, { near: radius / 100, far: radius * 100 }); // in the thing's units, whatever they are
    this.camera.updateProjectionMatrix();
    this.reset();
    this.fit();
  }

  turn(degrees: number): void {
    const target = this.controls.target;
    this.camera.position.sub(target).applyAxisAngle(new Vector3(0, 1, 0), (degrees * Math.PI) / 180).add(target);
    this.controls.update();
  }

  fromAbove(): void {
    const target = this.controls.target, far = this.camera.position.distanceTo(target);
    this.camera.position.set(target.x, target.y + far, target.z + far * 1e-4); // a hair to the front keeps OrbitControls' up
    this.controls.update();
  }

  reset(): void { // from the front and above
    this.controls.target.copy(this.middle);
    this.camera.position.copy(this.controls.target).add(new Vector3(0, 0.9, 1.1).setLength(this.far()));
    this.controls.update();
  }

  zoom(factor: number): void {
    const target = this.controls.target;
    this.camera.position.sub(target).multiplyScalar(factor).add(target);
    this.controls.update(); // it keeps the distance within its limits
  }

  partAt(clientX: number, clientY: number): string | null {
    return partOf(this.hitsAt(clientX, clientY)[0]?.object ?? null);
  }

  // Every hit under a point of the page, nearest first. A hidden mesh is among them: three's Raycaster does not read `visible`.
  hitsAt(clientX: number, clientY: number): Intersection[] {
    if (!this.shown) return [];
    const box = this.renderer.domElement.getBoundingClientRect(), ray = new Raycaster();
    ray.setFromCamera(new Vector2(((clientX - box.left) / box.width) * 2 - 1, -((clientY - box.top) / box.height) * 2 + 1), this.camera);
    return ray.intersectObject(this.shown, true);
  }

  outline(ids: string[]): void {
    const found: Object3D[] = [];
    this.shown?.traverse((object) => void (ids.includes(object.userData.part) && found.push(object)));
    this.ring.selectedObjects = found;
    // the holder's `color` is the look's primary one, resolved for light or dark, which three.js can read
    const colour = new Color((this.holder.isConnected && getComputedStyle(this.holder).color) || "#0f766e");
    for (const edge of [this.ring.visibleEdgeColor, this.ring.hiddenEdgeColor]) edge.copy(colour);
    this.draw();
  }

  dispose(): void {
    this.watch.disconnect();
    this.drop();
    this.controls.dispose();
    this.ring.dispose();
    this.renderer.dispose();
    this.renderer.forceContextLoss(); // a browser holds only a few
  }

  // How far the camera starts from the middle: a flat thing fills less than its ball, and the frame is wide.
  private far(): number {
    return (this.radius / Math.sin((this.camera.fov * Math.PI) / 360)) * 0.9;
  }

  private drop(): void {
    if (!this.shown) return;
    this.world.remove(this.shown);
    this.shown.traverse((child) => {
      if (!(child instanceof Mesh)) return;
      child.geometry.dispose();
      for (const material of [child.material].flat()) ((material as MeshStandardMaterial).map?.dispose(), material.dispose());
    });
    this.shown = null;
    this.ring.selectedObjects = [];
  }

  // The buffers to the holder's size, at one pixel per CSS pixel while a drag turns the thing, then a draw.
  private fit(): void {
    const width = this.holder.clientWidth;
    if (!width) return;
    const ratio = Math.min(this.holder.ownerDocument.defaultView?.devicePixelRatio ?? 1, this.turning ? 1 : MOST_RATIO), height = Math.round(width / 1.5);
    const size = this.renderer.getSize(new Vector2());
    if (size.x !== width || size.y !== height || ratio !== this.renderer.getPixelRatio()) {
      this.renderer.setPixelRatio(ratio);
      this.renderer.setSize(width, height, false);
      this.ring.setSize(width * ratio, height * ratio);
      this.camera.aspect = width / height;
      this.camera.updateProjectionMatrix();
    }
    this.draw();
  }

  private draw(): void {
    this.renderer.render(this.world, this.camera);
    // null buffers: the pass adds its ring onto the canvas; three types them as render targets
    if (this.ring.selectedObjects.length > 0) this.ring.render(this.renderer, null as unknown as WebGLRenderTarget, null as unknown as WebGLRenderTarget, 0, false);
  }
}

export const threeStage: MakeStage = (holder) => new ThreeStage(holder);
