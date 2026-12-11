// spark's own basic parts, procedural three.js. 1 unit = 1 mm, y = 0 is the board face. Sizes not in notes.md are assumed.
import * as THREE from "three"
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js"
const V = (x, y, z) => new THREE.Vector3(x, y, z)
const mat = (color, e = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.5, ...e })
const metal = (color, e = {}) => mat(color, { metalness: 1, roughness: 0.3, ...e })
const gloss = (color, e = {}) => new THREE.MeshPhysicalMaterial({ color, roughness: 0.3, clearcoat: 0.6, clearcoatRoughness: 0.25, ...e })
const LEG = metal(0xd4d4ce, { roughness: 0.32 }), GOLD = metal(0xe0b557, { roughness: 0.28 }), TIN = metal(0xc6c9cd)
const BLACK = mat(0x1b1c1f, { roughness: 0.42 }), DARK = mat(0x08080a, { roughness: 0.8 })
const add = (g, geo, m, x = 0, y = 0, z = 0) => { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); g.add(o); return o }
const box = (g, w, h, d, m, x, y, z, r = 0.15) => add(g, new RoundedBoxGeometry(w, h, d, 3, Math.min(r, w / 2.01, h / 2.01, d / 2.01)), m, x, y, z)
const lathe = (g, prof, m, x = 0, y = 0, z = 0, n = 64) => add(g, new THREE.LatheGeometry(prof.map(p => new THREE.Vector2(...p)), n), m, x, y, z)
// a cylinder with rounded rims
const puck = (g, r, h, m, x, y, z, b = 0.15) => lathe(g, [[0, 0], [r - b, 0], [r - b * 0.3, b * 0.3], [r, b], [r, h - b], [r - b * 0.3, h - b * 0.3], [r - b, h], [0, h]], m, x, y, z)
function wire(g, pts, r, m = LEG) {
  const path = new THREE.CurvePath()
  let from = pts[0]
  for (let i = 1; i < pts.length - 1; i++) {
    const a = pts[i].clone().add(from.clone().sub(pts[i]).setLength(0.7)), b = pts[i].clone().add(pts[i + 1].clone().sub(pts[i]).setLength(0.7))
    path.add(new THREE.LineCurve3(from, a)); path.add(new THREE.QuadraticBezierCurve3(a, pts[i], b)); from = b
  }
  path.add(new THREE.LineCurve3(from, pts[pts.length - 1]))
  add(g, new THREE.TubeGeometry(path, 100, r, 12), m)
}
function print(g, lines, w, h, color, place, turnX = -Math.PI / 2, size = 0.3) {
  const c = document.createElement("canvas"); c.width = w * 60; c.height = h * 60
  const x = c.getContext("2d"); x.fillStyle = color; x.textAlign = "center"; x.textBaseline = "middle"; x.font = "600 " + c.height * size + "px system-ui"
  lines.forEach((t, i) => x.fillText(t, c.width / 2, c.height * (i + 1) / (lines.length + 1)))
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8
  add(g, new THREE.PlaneGeometry(w, h), mat(0xffffff, { map: t, transparent: true, roughness: 0.6 }), ...place).rotation.x = turnX
}

export function led(color, d = 5) {
  const g = new THREE.Group(), k = d / 5, p = 1.27
  const lens = new THREE.MeshPhysicalMaterial({ color, roughness: 0.08, transparent: true, opacity: 0.72, clearcoat: 1, side: THREE.DoubleSide, emissive: color, emissiveIntensity: 0.12, depthWrite: false })
  const rim = new THREE.Shape(), R = 2.95 * k, cut = Math.acos(2.55 / 2.95); rim.absarc(0, 0, R, cut, Math.PI * 2 - cut)
  add(g, new THREE.ExtrudeGeometry(rim, { depth: 0.8 * k, bevelEnabled: true, bevelSize: 0.08, bevelThickness: 0.1, curveSegments: 64 }).rotateX(-Math.PI / 2), lens, 0, 2.1, 0)
  const r = 2.5 * k, top = 8.6 * k + 2, prof = [[r, 2.9]]
  for (let a = 0; a <= 90; a += 5) prof.push([r * Math.cos(a * Math.PI / 180), top - r + r * Math.sin(a * Math.PI / 180)])
  // lead frame first, so that it shows through the lens
  box(g, 1.3 * k, 2.2 * k, 0.5, LEG, p * k * 0.55, 4.3, 0); lathe(g, [[0.15, 0], [0.75 * k, 0.5 * k], [0.62 * k, 0.5 * k], [0.12, 0.12]], metal(0xe9e7dc), p * k * 0.55, 4.3 + 1.1 * k, 0)
  box(g, 0.55 * k, 1.9 * k, 0.5, LEG, -p * k * 0.65, 4.4, 0)
  wire(g, [V(-p * k * 0.65, 4.4 + 0.9 * k, 0), V(p * k * 0.4, 4.3 + 1.7 * k, 0), V(p * k * 0.55, 4.3 + 1.3 * k, 0)], 0.04, GOLD)
  for (const [x, len] of [[-p, 7], [p, 5.8]]) wire(g, [V(x * k * 0.55, 3.6, 0), V(x * k * 0.55, 2.3, 0), V(x, 0.8, 0), V(x, -len + 2, 0)], 0.25 * Math.max(k, 0.85))
  lathe(g, prof, lens).renderOrder = 1
  return g
}
export function resistor(bands = [0xe8760c, 0xe8760c, 0x5b3213, 0xc9a23a], span = 10.16) {
  const g = new THREE.Group(), y = 1.3
  const body = [[0.28, -3.2], [0.8, -3.15], [1.12, -2.9], [1.22, -2.4], [1.15, -1.9], [1.0, -1.55], [1.0, 1.55], [1.15, 1.9], [1.22, 2.4], [1.12, 2.9], [0.8, 3.15], [0.28, 3.2]]
  add(g, new THREE.LatheGeometry(body.map(p => new THREE.Vector2(...p)), 64).rotateZ(-Math.PI / 2), gloss(0xd5b684), 0, y, 0)
  bands.forEach((c, i) => { const x = [-2.3, -1.1, -0.15, 2.3][i], r = Math.abs(x) > 1.7 ? 1.232 : 1.012; add(g, new THREE.CylinderGeometry(r, r, 0.5, 64, 1, true).rotateZ(-Math.PI / 2), i === 3 ? metal(c, { roughness: 0.4 }) : gloss(c, { side: THREE.DoubleSide }), x, y, 0) })
  for (const s of [-1, 1]) wire(g, [V(s * 3.15, y, 0), V(s * span / 2, y, 0), V(s * span / 2, -3, 0)], 0.275)
  return g
}
export function ceramic() {
  const g = new THREE.Group(), m = gloss(0xd98a1f, { roughness: 0.45 })
  add(g, new THREE.SphereGeometry(1, 48, 32), m, 0, 4.2, 0).scale.set(2.5, 2.4, 1.05)
  for (const s of [-1, 1]) { add(g, new THREE.CapsuleGeometry(0.42, 1.6, 6, 16), m, s * 1.5, 2.6, 0).rotation.z = -s * 0.5; wire(g, [V(s * 1.9, 2, 0), V(s * 2.5, 0.8, 0), V(s * 2.5, -3, 0)], 0.25) }
  print(g, ["104"], 3, 2, "#3b2200", [0, 4.4, 1.06], 0, 0.5)
  return g
}
export function electrolytic() {
  const g = new THREE.Group(), r = 3.15, H = 11
  puck(g, r * 0.96, 0.5, BLACK, 0, 0.1, 0)
  lathe(g, [[r * 0.96, 0.5], [r, 0.8], [r, 1.7], [r - 0.28, 2.0], [r, 2.3], [r, H - 0.4], [r - 0.12, H - 0.1], [r - 0.35, H]], gloss(0x14306b, { side: THREE.DoubleSide }))
  puck(g, r - 0.32, 0.18, metal(0xc9ccd0, { roughness: 0.38 }), 0, H - 0.3, 0, 0.08)
  for (const a of [0, 2.09, -2.09]) box(g, 0.09, 0.03, r * 0.82, metal(0x7d8084), Math.sin(a) * r * 0.4, H - 0.11, Math.cos(a) * r * 0.4, 0.01).rotation.y = a
  add(g, new THREE.CylinderGeometry(r + 0.012, r + 0.012, H - 2.8, 32, 1, true, -0.4, 0.8), gloss(0xc9d2e4), 0, 2.3 + (H - 2.8) / 2, 0)
  for (const y of [3.6, 6, 8.4]) box(g, 1.1, 0.35, 0.05, mat(0x14306b), 0, y, r + 0.03, 0.02)
  const label = new THREE.Group(); print(label, ["100µF", "16V"], 4.6, 3.6, "#dfe6f7", [0, 6.4, r + 0.06], 0, 0.28); label.rotation.y = 0.85; g.add(label)
  for (const s of [-1, 1]) wire(g, [V(s * 1.25, 0.4, 0), V(s * 1.25, s < 0 ? -3.5 : -2.5, 0)], 0.25)
  return g
}
export function diode() { // DO-41
  const g = new THREE.Group(), y = 1.35
  add(g, new THREE.LatheGeometry([[0, -2.6], [1.15, -2.6], [1.35, -2.4], [1.35, 2.4], [1.15, 2.6], [0, 2.6]].map(p => new THREE.Vector2(...p)), 64).rotateZ(-Math.PI / 2), gloss(0x19191c), 0, y, 0)
  add(g, new THREE.CylinderGeometry(1.365, 1.365, 0.7, 64, 1, true).rotateZ(Math.PI / 2), metal(0xd5d7da, { roughness: 0.45 }), 1.5, y, 0)
  for (const s of [-1, 1]) wire(g, [V(s * 2.6, y, 0), V(s * 5.08, y, 0), V(s * 5.08, -3, 0)], 0.42)
  print(g, ["1N4007"], 3.4, 1.4, "#c9cbd0", [-0.5, y + 1.37, 0], -Math.PI / 2, 0.55)
  return g
}
export function to92() {
  const g = new THREE.Group(), s = new THREE.Shape(), a = 0.62
  s.absarc(0, 0, 2.35, -a, Math.PI + a, false); s.closePath() // the flat, towards +z after the turn
  const body = new THREE.ExtrudeGeometry(s, { depth: 4.4, bevelEnabled: true, bevelSize: 0.12, bevelThickness: 0.12, bevelSegments: 4, curveSegments: 64 }).rotateX(-Math.PI / 2)
  add(g, body, BLACK, 0, 3, 0)
  const flat = 2.35 * Math.sin(a) + 0.13
  print(g, ["BC547", "B"], 3.4, 3.2, "#b9bcc2", [0, 5.2, flat + 0.01], 0, 0.24)
  for (const i of [-1, 0, 1]) wire(g, [V(i * 1.27, 3, 0), V(i * 1.27, 2.2, 0), V(i * 2.0, 0.8, 0), V(i * 2.0, -2.5, 0)], 0.23)
  return g
}
export function dip8() {
  const g = new THREE.Group()
  box(g, 9.3, 3.3, 6.4, mat(0x1d1e21, { roughness: 0.5 }), 0, 2.4, 0, 0.35)
  add(g, new THREE.CircleGeometry(0.8, 32, -Math.PI / 2, Math.PI).rotateX(-Math.PI / 2), DARK, -4.62, 4.056, 0)
  add(g, new THREE.CircleGeometry(0.42, 32).rotateX(-Math.PI / 2), mat(0x44464b), -3.4, 4.056, 2.1)
  print(g, ["NE555P", "2549"], 6.4, 3.6, "#c4c6cc", [0.3, 4.06, 0])
  for (let i = 0; i < 4; i++) for (const s of [-1, 1]) {
    const x = -3.81 + i * 2.54
    box(g, 1.5, 0.28, 0.9, TIN, x, 2.4, s * 3.55, 0.08); box(g, 1.5, 1.9, 0.28, TIN, x, 1.5, s * 3.9, 0.12); box(g, 0.5, 3.4, 0.27, TIN, x, -1, s * 3.9, 0.12)
  }
  return g
}
export function button(px = 2.25, pz = 3.25) { // Omron B3F-1000, its legs bent to the holes at +-px, +-pz
  const g = new THREE.Group(), y = 0.35
  box(g, 6, 3.1, 6, BLACK, 0, y + 1.55, 0, 0.3)
  box(g, 6.05, 0.35, 6.05, metal(0xc2c5c9, { roughness: 0.4 }), 0, y + 3.25, 0, 0.15)
  for (const a of [-1, 1]) for (const b of [-1, 1]) puck(g, 0.45, 0.35, BLACK, a * 2.2, y + 3.3, b * 2.2, 0.12)
  puck(g, 2.05, 0.28, mat(0x35363a), 0, y + 3.42, 0, 0.08)
  puck(g, 1.75, 0.8, mat(0x222327, { roughness: 0.32 }), 0, y + 3.55, 0, 0.28)
  for (const a of [-1, 1]) for (const b of [-1, 1]) wire(g, [V(a * 2.25, 1.55, b * 2.9), V(a * 2.25, 1.4, b * 3.25), V(a * px, 0.35, b * pz), V(a * px, -3.2, b * pz)], 0.27)
  return g
}
export function potentiometer() { // 9 mm panel pot, knurled shaft
  const g = new THREE.Group()
  box(g, 9.5, 6.8, 6.5, metal(0xb4b8bd, { roughness: 0.45 }), 0, 4, 0, 0.5)
  box(g, 9.7, 5.2, 1.4, mat(0x1f7a4a), 0, 3.4, 3.4, 0.2)
  const turned = new THREE.Group(); turned.position.set(0, 7.4, 0); g.add(turned)
  puck(turned, 3.5, 1.4, metal(0xc9ccd0), 0, 0, 0, 0.2)
  for (let y = 1.6; y < 6; y += 0.55) add(turned, new THREE.TorusGeometry(3.35, 0.14, 8, 64).rotateX(Math.PI / 2), metal(0xbfc3c8), 0, y, 0)
  puck(turned, 3.3, 5, metal(0xbfc3c8, { roughness: 0.4 }), 0, 1.4, 0, 0.1)
  const s = new THREE.Shape()
  for (let i = 0; i <= 72; i++) { const a = i / 72 * Math.PI * 2, r = i % 2 ? 2.85 : 3.05; s[i ? "lineTo" : "moveTo"](Math.cos(a) * r, Math.sin(a) * r) }
  add(turned, new THREE.ExtrudeGeometry(s, { depth: 8, bevelEnabled: true, bevelSize: 0.15, bevelThickness: 0.2 }).rotateX(-Math.PI / 2), metal(0xd8dade, { roughness: 0.35 }), 0, 6.6, 0)
  box(turned, 0.8, 0.2, 3.2, DARK, 0, 14.8, 0, 0.05)
  for (const x of [-2.5, 0, 2.5]) box(g, 1, 4.5, 0.3, LEG, x, -1.4, 3.6, 0.1)
  return g
}
export function joystick() { // the PS2-style module in the owner's drawer; sizes assumed
  const g = new THREE.Group()
  box(g, 26, 1.6, 34, gloss(0x15171b), 0, 0.8, 0, 0.6)
  for (const x of [-10.5, 10.5]) for (const z of [-14.5, 14.5]) { puck(g, 2.1, 0.06, GOLD, x, 1.6, z, 0.02); puck(g, 1.5, 0.08, DARK, x, 1.61, z, 0.02) }
  box(g, 16, 10.5, 16, metal(0xaeb2b7, { roughness: 0.42 }), 0, 6.8, -2, 0.8)
  box(g, 5, 8, 12, BLACK, 10, 5.6, -2, 0.5); box(g, 12, 8, 5, BLACK, 0, 5.6, 8, 0.5)
  const dome = [[9, 12], [8.6, 13.4], [7, 15], [4.5, 16.2], [2.6, 16.6]]
  lathe(g, dome, mat(0x17181b, { side: THREE.DoubleSide }), 0, 0, -2)
  puck(g, 2.4, 7, BLACK, 0, 15.8, -2)
  const cap = mat(0x202126, { roughness: 0.62 })
  lathe(g, [[2.4, 21.4], [6, 21.8], [9.6, 23.2], [10, 24], [9.6, 24.8], [8.6, 25], [8, 24.5], [5, 24], [0, 23.8]], cap, 0, 0, -2)
  for (const r of [4, 6.2]) add(g, new THREE.TorusGeometry(r, 0.22, 8, 64).rotateX(Math.PI / 2), cap, 0, r === 4 ? 24 : 24.25, -2)
  box(g, 12.7, 2.5, 2.5, BLACK, 0, 2.9, 14.5)
  for (let i = -2; i <= 2; i++) wire(g, [V(i * 2.54, -2, 14.5), V(i * 2.54, 2.9, 14.5), V(i * 2.54, 2.9, 22)], 0.34, GOLD)
  print(g, ["GND  +5V  VRx  VRy  SW"], 14, 2, "#e8e8e8", [0, 1.62, 11.8], -Math.PI / 2, 0.55)
  return g
}
export function buzzer() {
  const g = new THREE.Group(), body = mat(0x18191c, { roughness: 0.38, side: THREE.DoubleSide })
  lathe(g, [[0, 0.3], [5.8, 0.3], [6, 0.6], [6, 9.1], [5.7, 9.5], [1.6, 9.5], [1.35, 9.3], [1.35, 7.6], [0, 7.6]], body)
  add(g, new THREE.CircleGeometry(1.35, 40).rotateX(-Math.PI / 2), DARK, 0, 7.62, 0)
  print(g, ["+"], 2, 2, "#e4e4e4", [-3.7, 9.52, 0], -Math.PI / 2, 0.8)
  for (const x of [-3.8, 3.8]) wire(g, [V(x, 0.4, 0), V(x, x < 0 ? -4 : -3, 0)], 0.35)
  return g
}
export function header(n = 6) {
  const g = new THREE.Group()
  for (let i = 0; i < n; i++) {
    const x = (i - (n - 1) / 2) * 2.54
    box(g, 2.52, 2.5, 2.5, BLACK, x, 1.25, 0, 0.35)
    box(g, 0.64, 11.2, 0.64, GOLD, x, 2.7, 0, 0.2)
  }
  return g
}
export function socket(n = 6) {
  const g = new THREE.Group()
  for (let i = 0; i < n; i++) {
    const x = (i - (n - 1) / 2) * 2.54
    box(g, 2.54, 8.5, 2.5, BLACK, x, 4.25, 0, 0.12)
    box(g, 1.15, 0.06, 1.15, GOLD, x, 8.49, 0, 0.01); box(g, 0.8, 0.07, 0.8, DARK, x, 8.5, 0, 0.01)
    box(g, 0.6, 3.2, 0.25, GOLD, x, -1.6, 0, 0.08)
  }
  return g
}
export function screwTerminal() {
  const g = new THREE.Group(), green = gloss(0x1c8f52, { roughness: 0.42 })
  const side = new THREE.Shape([[-3.9, 0], [3.9, 0], [3.9, 6], [2.2, 10], [-3.9, 10]].map(p => new THREE.Vector2(...p)))
  for (const x of [-2.5, 2.5]) {
    add(g, new THREE.ExtrudeGeometry(side, { depth: 4.6, bevelEnabled: true, bevelSize: 0.18, bevelThickness: 0.18, bevelSegments: 3 }).rotateY(-Math.PI / 2), green, x + 2.3, 0.2, 0)
    puck(g, 1.7, 0.12, DARK, x, 10.3, -0.6, 0.03); puck(g, 1.5, 0.5, metal(0xc4c7cb), x, 10.15, -0.6)
    box(g, 2.7, 0.1, 0.42, DARK, x, 10.66, -0.6, 0.03).rotation.y = x < 0 ? 0.5 : -0.35
    box(g, 3.2, 3.4, 0.2, DARK, x, 3.2, 4.05, 0.08); box(g, 2.6, 1.7, 0.15, metal(0xb9bdc2), x, 2.5, 4.12, 0.05)
    box(g, 0.9, 3.6, 0.8, LEG, x, -1.7, 0, 0.2)
  }
  return g
}
export function jstPH() { // B2B-PH-K: 5.9 x 4.5 x 6
  const g = new THREE.Group(), white = mat(0xe9e5d6, { roughness: 0.55 })
  box(g, 5.9, 1.2, 4.5, white, 0, 0.6, 0, 0.2)
  for (const z of [-1.97, 1.97]) box(g, 5.9, 5, 0.55, white, 0, 3.5, z, 0.15)
  for (const x of [-2.65, 2.65]) box(g, 0.6, 5, 3.6, white, x, 3.5, 0, 0.15)
  box(g, 2.4, 0.5, 0.2, mat(0x8d8a80), 0, 4.6, 2.26, 0.06)
  for (const x of [-1, 1]) { box(g, 0.5, 4.6, 0.5, LEG, x, 3, 0, 0.18); box(g, 0.5, 3.4, 0.5, LEG, x, -1.6, 0, 0.18) }
  return g
}
export function barrelJack() {
  const g = new THREE.Group(), body = mat(0x18191c, { roughness: 0.42 })
  box(g, 9.5, 11, 9, body, -2.5, 5.5, 0, 0.5)
  const face = new THREE.Shape([[-4.5, 0], [4.5, 0], [4.5, 11], [-4.5, 11]].map(p => new THREE.Vector2(...p))), hole = new THREE.Path(); hole.absarc(0, 6.4, 3.2, 0, Math.PI * 2, true); face.holes.push(hole)
  add(g, new THREE.ExtrudeGeometry(face, { depth: 4.6, bevelEnabled: true, bevelSize: 0.15, bevelThickness: 0.15, curveSegments: 48 }).rotateY(Math.PI / 2), body, 2.3, 0, 0)
  add(g, new THREE.CircleGeometry(3.2, 48).rotateY(Math.PI / 2), DARK, 2.42, 6.4, 0)
  const pin = new THREE.Group(); pin.position.set(2.4, 6.4, 0); pin.rotation.z = -Math.PI / 2; g.add(pin)
  puck(pin, 1.0, 4.2, metal(0xd2d4d7), 0, 0, 0, 0.7)
  for (const [x, z, w, d] of [[-6, 0, 0.4, 3], [-1.5, 0, 0.4, 3], [-3.5, 4.4, 3, 0.4]]) box(g, w, 3.8, d, LEG, x, -1.7, z, 0.12)
  return g
}
export const OWN = {
  "5 mm LED red": () => led(0xe0161a), "5 mm LED green": () => led(0x12b347), "5 mm LED yellow": () => led(0xf2c010), "5 mm LED blue": () => led(0x1760e8), "3 mm LED red": () => led(0xe0161a, 3),
  "resistor 330 ohm": () => resistor(), "ceramic capacitor": ceramic, "electrolytic capacitor": electrolytic, "diode DO-41": diode, "transistor TO-92": to92, "IC DIP-8": dip8,
  "6x6 button (owned)": button, "potentiometer": potentiometer, "joystick module (owned)": joystick, "buzzer 12 mm": buzzer, "pin header": () => header(), "female socket": () => socket(),
  "screw terminal": screwTerminal, "JST PH 2 pin": jstPH, "DC barrel jack": barrelJack
}
