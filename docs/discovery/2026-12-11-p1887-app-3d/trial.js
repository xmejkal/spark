// P1887 trial: boxes, an SVG texture from a data: URI, and own-made GLBs parsed from bytes (no fetch).
import * as THREE from "three"
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js"
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js"

const log = []
const say = s => { log.push(s); document.getElementById("log").textContent = log.join("\n"); if (parent !== window) parent.postMessage(log, "*") }
addEventListener("securitypolicyviolation", e => say(`CSP blocked ${e.violatedDirective} ${e.blockedURI.slice(0, 20)}`))
addEventListener("error", e => say("error " + e.message))
for (const kind of ["warn", "error"]) { const was = console[kind]; console[kind] = (...a) => { say(kind + " " + String(a[0]).slice(0, 80)); was(...a) } }

const renderer = new THREE.WebGLRenderer({ antialias: true })
renderer.setSize(560, 360); document.body.prepend(renderer.domElement)
const scene = new THREE.Scene(); scene.background = new THREE.Color(0xdddddd)
const camera = new THREE.PerspectiveCamera(40, 560 / 360, 0.1, 100); camera.position.set(0, 5, 7)
const controls = new OrbitControls(camera, renderer.domElement)
scene.add(new THREE.HemisphereLight(0xffffff, 0x444444, 3))
const draw = () => renderer.render(scene, camera)
let turns = 0
controls.addEventListener("change", () => { draw(); document.title = "turned " + ++turns; document.getElementById("turns").textContent = "camera changes: " + turns })

const svg = '<svg xmlns="http://www.w3.org/2000/svg" width="512" height="256"><rect width="512" height="256" fill="#173"/><text x="256" y="150" font-size="90" text-anchor="middle" fill="#fff">spark SVG</text></svg>'
const img = new Image()
img.onload = () => {
  const c = Object.assign(document.createElement("canvas"), { width: 512, height: 256 }); c.getContext("2d").drawImage(img, 0, 0)
  const map = new THREE.CanvasTexture(c); map.colorSpace = THREE.SRGBColorSpace
  const board = new THREE.Mesh(new THREE.BoxGeometry(5, 0.2, 2.5), new THREE.MeshStandardMaterial({ map })); scene.add(board)
  const box = new THREE.Mesh(new THREE.BoxGeometry(0.8, 0.8, 0.8), new THREE.MeshStandardMaterial({ color: 0x2255cc })); box.position.set(-1.8, 0.5, 0); scene.add(box)
  draw(); say("OK boxes + SVG data: texture")
}
img.onerror = () => say("FAIL SVG texture")
img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(svg)

for (const [name, b64, x] of [["plain GLB", GLB_PLAIN, 0.2], ["textured GLB", GLB_TEXTURED, 1.8]]) {
  const bytes = Uint8Array.from(atob(b64), ch => ch.charCodeAt(0)).buffer
  new GLTFLoader().parse(bytes, "", g => {
    g.scene.position.set(x, 0.6, 0); scene.add(g.scene); draw()
    g.scene.traverse(o => { if (o.isMesh) say(`${name}: mesh loaded, texture ${o.material.map ? "yes" : "no"}`) })
  }, e => say(`FAIL ${name} ${e.message}`))
}
