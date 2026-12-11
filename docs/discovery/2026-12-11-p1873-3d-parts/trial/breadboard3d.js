// P1873 prototype: a breadboard and a perfboard in 3D from show-layout's scene. 1 unit = 1 mm. Sizes: notes.md.
import * as THREE from "three"
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js"
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js"
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js"
const MM = 25.4 / 96, P = 2.54
const V = (x, y, z) => new THREE.Vector3(x, y, z)
const mat = (color, e = {}) => new THREE.MeshStandardMaterial({ color, roughness: 0.6, ...e })
const metal = (color, e = {}) => mat(color, { metalness: 1, roughness: 0.3, ...e })
const TIN = metal(0xc4c8cc, { roughness: 0.28 }), LEG = metal(0xd2d2cc, { roughness: 0.35 }), GOLD = metal(0xd9b25a, { roughness: 0.35 })
const BLACK = mat(0x17181a, { roughness: 0.45 }), ABS = mat(0xe9e6da, { roughness: 0.55 })
function add(g, geo, m, x = 0, y = 0, z = 0) { const o = new THREE.Mesh(geo, m); o.position.set(x, y, z); o.castShadow = o.receiveShadow = true; g.add(o); return o }
const box = (g, w, h, d, m, x, y, z) => add(g, new THREE.BoxGeometry(w, h, d), m, x, y, z)
const cyl = (g, r1, r2, h, m, x, y, z, n = 24) => add(g, new THREE.CylinderGeometry(r1, r2, h, n), m, x, y, z)
const tube = (g, pts, r, m, n = 10) => add(g, new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts, false, "centripetal"), Math.max(24, pts.length * 3), r, n), m)
const inst = (g, geo, m, places) => { const o = new THREE.InstancedMesh(geo, m, places.length); places.forEach((p, i) => o.setMatrixAt(i, new THREE.Matrix4().makeTranslation(...p))); o.castShadow = o.receiveShadow = true; g.add(o); return o }
function canvasTex(w, h, k, draw) {
  const c = document.createElement("canvas"); c.width = w * k; c.height = h * k
  const x = c.getContext("2d"); x.scale(k, k); draw(x)
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 16; return t
}
function text(x, s, px, py, size, color, turn = 0, font = "system-ui") {
  x.save(); x.translate(px, py); x.rotate(turn); x.fillStyle = color; x.font = size + "px " + font; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(s, 0, 0); x.restore()
}

// ---- the sheet ----
function sheet(data) {
  const host = document.createElement("div"); host.style.cssText = "position:absolute;left:-9999px;top:0"
  host.innerHTML = data.svg; document.body.appendChild(host); return host
}
// The sheet's rail holes are not where a real 400-point board has them: move them, and the wires that end there.
function warper(kind) {
  if (kind !== "breadboard") return (x, y) => [x * MM, y * MM]
  const stops = [[0, 3.78], [12.3, 16.08], [22.3, 25.68], [51, 51], [156.6, 156.6], [186.3, 181.92], [196.3, 191.52], [210, 205.22]]
  return (x, y) => {
    let i = 1; while (i < stops.length - 1 && y > stops[i][0]) i++
    const [a, A] = stops[i - 1], [b, B] = stops[i]
    const w = Math.max(0, Math.min(1, y < 100 ? (51 - y) / 28.7 : (y - 156.6) / 29.7))
    return [(x - 3.2 * w) * MM, (A + (y - a) / (b - a) * (B - A)) * MM]
  }
}

// ---- breadboard ----
const BB = { x0: 10 * MM, cz: 103.8 * MM, len: 82.1, wid: 53, h: 8.3 }
function breadboard(data, at) {
  const g = new THREE.Group(), { x0, cz, len } = BB
  const holes = data.holes.map(h => [h.name, ...at(...h.at)])
  const face = canvasTex(len, BB.wid, 30, x => {
    x.fillStyle = "#edeade"; x.fillRect(0, 0, len, BB.wid)
    const X = v => v - x0, Z = v => v - cz + BB.wid / 2
    for (const s of [-1, 1]) {
      // which rail is + comes from the hole names (tp, tn, bp, bn)
      for (const [name, colour] of [["tn", "#2a62c9"], ["tp", "#d12f2f"], ["bp", "#d12f2f"], ["bn", "#2a62c9"]]) {
        const row = holes.filter(h => h[0].startsWith(name + ".")); if (!row.length) continue
        const z = row[0][2], far = Math.abs(z - cz) > 22, lz = z + Math.sign(z - cz) * (far ? 1.75 : -1.75)
        x.fillStyle = colour; x.fillRect(5, Z(lz) - 0.22, len - 10, 0.44)
        for (const px of [2.6, len - 2.6]) text(x, name[1] === "p" ? "+" : "−", px, Z(z), 3.2, colour)
      }
    }
    for (let c = 1; c <= 30; c++) {
      const h = holes.find(h => h[0] === c + "t.a"), j = holes.find(h => h[0] === c + "b.j")
      if (c === 1 || c % 5 === 0) { text(x, c, X(h[1]), Z(h[2]) - 2, 1.5, "#4a4a46", -Math.PI / 2); text(x, c, X(j[1]), Z(j[2]) + 2, 1.5, "#4a4a46", -Math.PI / 2) }
    }
    for (const l of "abcdefghij") {
      const h = holes.find(h => h[0] === "1" + (l < "f" ? "t." : "b.") + l)
      for (const px of [X(h[1]) - 2.3, len - X(h[1]) + 2.3]) text(x, l, px, Z(h[2]), 1.6, "#4a4a46", -Math.PI / 2)
    }
  })
  face.repeat.set(1 / len, 1 / BB.wid); face.offset.set(-x0 / len, (cz + BB.wid / 2) / BB.wid)
  const top = mat(0xffffff, { map: face, roughness: 0.5 })
  const rect = (path, cx, cy, s) => { path.moveTo(cx - s, cy - s); path.lineTo(cx - s, cy + s); path.lineTo(cx + s, cy + s); path.lineTo(cx + s, cy - s); return path }
  for (const [a, b] of [[-26.5, -17.55], [-17.45, -1.1], [1.1, 17.45], [17.55, 26.5]]) {
    const shape = new THREE.Shape(), z0 = cz + a, z1 = cz + b
    shape.moveTo(x0, -z0); shape.lineTo(x0 + len, -z0); shape.lineTo(x0 + len, -z1); shape.lineTo(x0, -z1)
    for (const [, x, z] of holes) if (z > z0 && z < z1) shape.holes.push(rect(new THREE.Path(), x, -z, 0.9))
    add(g, new THREE.ShapeGeometry(shape).rotateX(-Math.PI / 2), top)
    for (const z of [z0 + 0.1, z1 - 0.1]) box(g, len, 5.2, 0.2, ABS, x0 + len / 2, -2.62, z)
    for (const x of [x0 + 0.1, x0 + len - 0.1]) box(g, 0.2, 5.2, b - a, ABS, x, -2.62, (z0 + z1) / 2)
  }
  box(g, len, BB.h - 5.2, BB.wid, ABS, x0 + len / 2, -(BB.h + 5.2) / 2, cz)
  box(g, len, 2.2, 2.2, ABS, x0 + len / 2, -4.1, cz) // channel floor, 3 mm down
  box(g, len - 0.6, 1, BB.wid - 0.6, mat(0xd8c98f), x0 + len / 2, -BB.h - 0.5, cz)
  const frustum = (a, b, h) => new THREE.CylinderGeometry(a * Math.SQRT2, b * Math.SQRT2, h, 4, 1, true).rotateY(Math.PI / 4)
  const dark = mat(0x55534c, { side: THREE.DoubleSide, roughness: 0.8 })
  const where = y => holes.map(([, x, z]) => [x, y, z])
  inst(g, frustum(0.9, 0.52, 0.55), mat(0xbab7aa, { side: THREE.DoubleSide }), where(-0.275))
  inst(g, frustum(0.52, 0.52, 4.4), dark, where(-2.75))
  inst(g, new THREE.BoxGeometry(1.04, 0.1, 1.04), mat(0x141414), where(-5))
  for (const s of [-0.3, 0.3]) inst(g, new THREE.BoxGeometry(0.16, 2.4, 0.9), metal(0x8d9296), where(-3.4).map(([x, y, z]) => [x + s, y, z]))
  return g
}

// ---- perfboard (FIT0193) ----
const PB = { w: 100, d: 75, t: 1.6 }
function perfboard(data) {
  const g = new THREE.Group(), holes = data.holes.map(h => h.at.map(v => v * MM)), corners = [[2.35, 2.4], [97.65, 2.4], [2.35, 72.6], [97.65, 72.6]]
  const face = front => canvasTex(PB.w, PB.d, 32, x => {
    x.fillStyle = "#101312"; x.beginPath(); x.roundRect(0, 0, PB.w, PB.d, 2); x.fill()
    for (const [px, py] of holes) {
      x.fillStyle = "#a98b3e"; x.fillRect(px - 0.96, py - 0.96, 1.92, 1.92)
      x.strokeStyle = "#101312"; x.lineWidth = 0.24; x.beginPath(); x.moveTo(px - 1.1, py - 1.1); x.lineTo(px + 1.1, py + 1.1); x.moveTo(px - 1.1, py + 1.1); x.lineTo(px + 1.1, py - 1.1); x.stroke()
      x.fillStyle = "#c2a352"; x.beginPath(); x.arc(px, py, 0.8, 0, 7); x.fill()
    }
    for (const [px, py] of corners) { x.fillStyle = "#c9a447"; x.beginPath(); x.arc(px, py, 1.75, 0, 7); x.fill() }
    if (front) {
      const w = "#d8dad6", q = -Math.PI / 2
      text(x, "Proto Board Pro     75 x 100mm", 2.4, 37.5, 2.1, w, q); text(x, "DFROBOT   WWW.DFROBOT.COM", 97.6, 37.5, 2.1, w, q)
      for (const px of [5.55, 94.45]) { text(x, "+", px, 3.21, 2.4, w); text(x, "−", px, 71.79, 2.4, w) }
    }
    x.globalCompositeOperation = "destination-out"
    for (const [px, py] of holes) { x.beginPath(); x.arc(px, py, 0.5, 0, 7); x.fill() }
    for (const [px, py] of corners) { x.beginPath(); x.arc(px, py, 1.5, 0, 7); x.fill() }
  })
  const plane = new THREE.PlaneGeometry(PB.w, PB.d).rotateX(-Math.PI / 2)
  const skin = map => mat(0xffffff, { map, alphaTest: 0.5, side: THREE.DoubleSide, roughness: 0.4, metalness: 0.25 })
  add(g, plane, skin(face(true)), PB.w / 2, 0, PB.d / 2); add(g, plane, skin(face(false)), PB.w / 2, -PB.t, PB.d / 2)
  const s = new THREE.Shape(), r = 2
  s.absarc(r, -r, r, Math.PI / 2, Math.PI); s.absarc(r, -PB.d + r, r, Math.PI, Math.PI * 1.5); s.absarc(PB.w - r, -PB.d + r, r, Math.PI * 1.5, Math.PI * 2); s.absarc(PB.w - r, -r, r, 0, Math.PI / 2)
  add(g, new THREE.ExtrudeGeometry(s, { depth: PB.t, bevelEnabled: false }).rotateX(-Math.PI / 2), [new THREE.MeshBasicMaterial({ visible: false }), mat(0x4d5236)], 0, -PB.t, 0)
  const barrel = (r, n) => new THREE.CylinderGeometry(r, r, PB.t, n, 1, true)
  inst(g, barrel(0.51, 14), metal(0xc9a447, { side: THREE.DoubleSide }), holes.map(([x, z]) => [x, -PB.t / 2, z]))
  inst(g, barrel(1.52, 24), metal(0xc9a447, { side: THREE.DoubleSide }), corners.map(([x, z]) => [x, -PB.t / 2, z]))
  return g
}

// ---- parts: sizes from the datasheets ----
const centre = pts => [pts.reduce((a, p) => a + p[0], 0) / pts.length, pts.reduce((a, p) => a + p[1], 0) / pts.length]
const below = (kind) => kind === "breadboard" ? -3.5 : -PB.t - 1.5
function button(g, pins, foot) { // Omron B3F-1000
  const [cx, cz] = centre(pins), y = 0.35
  box(g, 6, 3.1, 6, mat(0x1c1d1f), cx, y + 1.55, cz)
  box(g, 6, 0.3, 6, metal(0xb9bcc0, { roughness: 0.42 }), cx, y + 3.25, cz)
  for (const a of [-1, 1]) for (const b of [-1, 1]) cyl(g, 0.45, 0.45, 0.2, mat(0x1c1d1f), cx + a * 2.25, y + 3.45, cz + b * 2.25)
  cyl(g, 2.05, 2.05, 0.25, mat(0x2b2c2e), cx, y + 3.5, cz)
  cyl(g, 1.75, 1.75, 0.9, mat(0x232427, { roughness: 0.35 }), cx, y + 3.9, cz)
  for (const [x, z] of pins) { // flat legs 0.7 x 0.3, out of the body's side and down
    const sz = Math.sign(z - cz), bx = x - cx > 0 ? cx + 2.25 : cx - 2.25
    tube(g, [V(bx, y + 1.2, cz + sz * 2.9), V(x, y + 1.1, z - sz * 0.35), V(x, y + 0.3, z), V(x, -0.6, z), V(x, foot, z)], 0.28, LEG, 6)
  }
}
function led(g, pins, foot) { // Kingbright L-7113ID, anode first
  const [cx, cz] = centre(pins), base = 2, [A, K] = pins
  const red = new THREE.MeshPhysicalMaterial({ color: 0xe01818, roughness: 0.18, transparent: true, opacity: 0.82, clearcoat: 1, side: THREE.DoubleSide, emissive: 0x300000 })
  const flat = Math.atan2(K[0] - A[0], K[1] - A[1]) // the rim is flat by K
  const rim = new THREE.Shape(), cut = Math.acos(2.55 / 2.95); rim.absarc(0, 0, 2.95, cut, Math.PI * 2 - cut)
  add(g, new THREE.ExtrudeGeometry(rim, { depth: 1, bevelEnabled: false, curveSegments: 40 }).rotateX(-Math.PI / 2), red, cx, base, cz).rotation.y = flat - Math.PI / 2
  const prof = [[2.5, 1], [2.5, 6.1]]; for (let a = 0; a <= 90; a += 9) prof.push([2.5 * Math.cos(a * Math.PI / 180), 6.1 + 2.5 * Math.sin(a * Math.PI / 180)])
  add(g, new THREE.LatheGeometry(prof.map(p => new THREE.Vector2(...p)), 40), red, cx, base, cz)
  const dx = (K[0] - A[0]) / P, dz = (K[1] - A[1]) / P // the lead frame seen through the lens
  box(g, 1.4, 1.6, 1.4, LEG, cx + dx * 0.6, base + 3.2, cz + dz * 0.6); box(g, 0.7, 1.0, 0.7, LEG, cx - dx * 0.8, base + 3.2, cz - dz * 0.8)
  for (const [x, z] of pins) { box(g, 0.5, base + 3 - foot, 0.5, LEG, x, (base + 3 + foot) / 2, z) }
}
const BANDS = [0xe8760c, 0xe8760c, 0x5b3213, 0xc9a23a] // 330 ohm, 5 %: orange orange brown gold
function resistor(g, [a, b], foot) { // Yageo CFR-25: 6.3 x 2.4 body, 0.55 lead
  const [cx, cz] = centre([a, b]), r = new THREE.Group(), L = Math.hypot(b[0] - a[0], b[1] - a[1]), y = 1.3
  const prof = [[0.28, -3.15], [0.95, -3.1], [1.2, -2.75], [1.2, -1.95], [1.02, -1.55], [1.02, 1.55], [1.2, 1.95], [1.2, 2.75], [0.95, 3.1], [0.28, 3.15]]
  add(r, new THREE.LatheGeometry(prof.map(p => new THREE.Vector2(...p)), 32).rotateZ(-Math.PI / 2), mat(0xd2b27e, { roughness: 0.45 }))
  BANDS.forEach((c, i) => { const px = [-2.3, -1.1, -0.1, 2.3][i], rr = Math.abs(px) > 1.7 ? 1.22 : 1.04; add(r, new THREE.CylinderGeometry(rr, rr, 0.55, 32, 1, true).rotateZ(-Math.PI / 2), i === 3 ? metal(c, { roughness: 0.45 }) : mat(c), px) })
  for (const s of [-1, 1]) {
    const bend = new THREE.CurvePath(), end = s * L / 2
    bend.add(new THREE.LineCurve3(V(s * 3.1, 0, 0), V(end - s * 0.9, 0, 0)))
    bend.add(new THREE.QuadraticBezierCurve3(V(end - s * 0.9, 0, 0), V(end, 0, 0), V(end, -0.9, 0)))
    bend.add(new THREE.LineCurve3(V(end, -0.9, 0), V(end, foot - y, 0)))
    add(r, new THREE.TubeGeometry(bend, 80, 0.275, 8), LEG)
  }
  r.position.set(cx, y, cz); r.rotation.y = -Math.atan2(b[1] - a[1], b[0] - a[0]); g.add(r)
}
function header(g, row, y0, h, kind) { // a 2.54 strip under one row of pins
  const a = row[0], b = row[row.length - 1], along = Math.abs(b[0] - a[0]) > Math.abs(b[1] - a[1]) ? [1, 0] : [0, 1]
  for (const [x, z] of row) {
    box(g, along[0] ? 2.5 : 2.4, h, along[1] ? 2.5 : 2.4, BLACK, x, y0 + h / 2, z)
    if (kind === "socket") box(g, 1, 0.1, 1, mat(0x050505), x, y0 + h + 0.01, z)
  }
}
async function xiao(g, data, pins, names, kind, model, svg, foot) {
  const [cx, cz] = centre(pins), end = pins[names.indexOf("D0")], far = pins[names.indexOf("D6")]
  const turn = Math.atan2(end[0] - far[0], end[1] - far[1]) // local -z points at the USB end
  const rows = [pins.slice(0, 7), pins.slice(7)]
  let y = 0
  for (const row of rows) { if (kind === "perfboard") header(g, row, 0, 8.5, "socket"); header(g, row, kind === "perfboard" ? 8.5 : 0.05, 2.5) }
  y = kind === "perfboard" ? 11 : 2.55
  for (const [x, z] of pins) { box(g, 0.64, y + 2.4 - foot, 0.64, GOLD, x, (y + 2.4 + foot) / 2, z); cyl(g, 0.55, 0.9, 0.5, TIN, x, y + 1.45, z) }
  const w = new THREE.Group(); w.position.set(cx, y, cz); w.rotation.y = turn; g.add(w)
  if (model) {
    const bytes = Uint8Array.from(atob(model), c => c.charCodeAt(0)).buffer
    const m = (await new Promise((ok, no) => new GLTFLoader().parse(bytes, "", ok, no))).scene
    m.scale.setScalar(22.32 / new THREE.Box3().setFromObject(m).getSize(V(0, 0, 0)).x)
    const c = new THREE.Box3().setFromObject(m).getCenter(V(0, 0, 0)); m.position.set(-c.x, 0, -c.z)
    const inner = new THREE.Group(); inner.add(m); inner.rotation.y = Math.PI / 2; w.add(inner)
    m.traverse(o => { o.castShadow = o.receiveShadow = true })
    return
  }
  // spark's own drawing, unturned, in the board's mm
  const part = svg.querySelector('.part[data-part="board"] > g'), draw = part.cloneNode(true)
  draw.setAttribute("transform", "")
  const src = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 17.8 21" width="712" height="840">' + [...svg.querySelectorAll("defs")].map(d => d.outerHTML).join("") + [...draw.querySelector(":scope > g").children].map(e => e.outerHTML).join("") + "</svg>"
  const img = new Image(); img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(src); await img.decode()
  const tex = (sx, sy, sw, sh) => canvasTex(sw, sh, 40, x => x.drawImage(img, sx * 40, sy * 40, sw * 40, sh * 40, 0, 0, sw, sh))
  const edge = mat(0x15171a), face = t => mat(0xffffff, { map: t, roughness: 0.5 })
  const slab = (wd, h, d, t, x, yy, z, side = edge) => box(w, wd, h, d, [side, side, face(t), side, side, side], x, yy, z)
  slab(17.8, 1.2, 21, tex(0, 0, 17.8, 21), 0, 0.6, 0)
  slab(12.6, 1.8, 10.8, tex(2.46, 6.6, 12.6, 10.8), 0, 2.1, 12 - 10.5, metal(0xa9adb2, { roughness: 0.45 }))
  // USB-C receptacle: a rounded metal shell, open at the end
  const oval = (p, wd, h) => { const r = h / 2, a = wd / 2 - r; p.absarc(a, 0, r, -Math.PI / 2, Math.PI / 2); p.absarc(-a, 0, r, Math.PI / 2, Math.PI * 1.5); p.closePath(); return p }
  const shell = oval(new THREE.Shape(), 8.94, 3.2); shell.holes.push(oval(new THREE.Path(), 8.3, 2.55))
  add(w, new THREE.ExtrudeGeometry(shell, { depth: 7.4, bevelEnabled: false }), metal(0xc3c7cb, { roughness: 0.32 }), 0, 2.8, -10.5 - 1.8)
  box(w, 6.6, 0.7, 5, BLACK, 0, 2.8, -9)
}

// ---- breadboard wires, along the sheet's routes ----
function routes(svg, at) {
  return [...svg.querySelectorAll(".wire")].map(el => {
    const path = el.querySelectorAll("path")[1], n = Math.ceil(path.getTotalLength() / 0.5)
    const raw = Array.from({ length: n + 1 }, (_, i) => { const q = path.getPointAtLength(path.getTotalLength() * i / n); return at(q.x, q.y) })
    const pts = raw.map((p, i) => { const k = Math.min(i, n - i, 7); return centre(raw.slice(i - k, i + k + 1)) }) // round the corners
    return { pts, colour: path.getAttribute("stroke") }
  })
}
function staples(g, wires) {
  const done = [], R = 0.7
  for (const { pts, colour } of wires) {
    const n = pts.length - 1, s = [0]; for (let i = 1; i <= n; i++) s.push(s[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]))
    const need = pts.map(p => Math.max(R, ...done.filter(q => Math.hypot(q[0] - p[0], q[2] - p[1]) < 1.35).map(q => q[1] + 1.42)))
    const wide = need.map((_, i) => Math.max(...need.slice(Math.max(0, i - 10), i + 11)))
    const h = wide.map((_, i) => { const a = wide.slice(Math.max(0, i - 10), i + 11); return a.reduce((x, y) => x + y) / a.length })
    const all = pts.map((p, i) => V(p[0], h[i], p[1]))
    const run = all.filter((_, i) => s[i] >= 1.3 && s[n] - s[i] >= 1.3)
    const skin = new THREE.MeshPhysicalMaterial({ color: colour === "#20262b" ? 0x1b1c1e : colour, roughness: 0.35, clearcoat: 0.4 })
    tube(g, run, R, skin, 14)
    for (const [list, cut] of [[all, run[0]], [[...all].reverse(), run[run.length - 1]]]) {
      const end = list[0], i = list.findIndex(p => Math.hypot(p.x - end.x, p.z - end.z) > 1), mid = list[i]
      const t = V(end.x - mid.x, 0, end.z - mid.z).normalize()
      const lead = new THREE.CurvePath(), a = V(end.x - t.x * 0.7, end.y, end.z - t.z * 0.7)
      lead.add(new THREE.LineCurve3(cut, a))
      lead.add(new THREE.QuadraticBezierCurve3(a, end, V(end.x, end.y - 0.7, end.z)))
      lead.add(new THREE.LineCurve3(V(end.x, end.y - 0.7, end.z), V(end.x, -4.2, end.z)))
      add(g, new THREE.TubeGeometry(lead, 60, 0.32, 8), TIN)
      add(g, new THREE.RingGeometry(0.3, R, 20), skin, cut.x, cut.y, cut.z).lookAt(cut.x + t.x, cut.y, cut.z + t.z)
    }
    done.push(...all.map(v => [v.x, v.y, v.z]))
  }
}
function dupont(g, wires) {
  const used = {}
  wires.forEach(({ pts, colour }, i) => {
    const a = pts[0], b = pts[pts.length - 1], H = 14
    for (const [x, z] of [a, b]) {
      box(g, 2.5, H, 2.5, BLACK, x, 0.35 + H / 2, z)
      box(g, 1.3, 2.4, 0.06, mat(0x050505), x, 4.6, z + 1.26); box(g, 0.9, 1.4, 0.06, metal(0x9a9ea2), x, 4.3, z + 1.29)
      box(g, 0.64, 5, 0.64, GOLD, x, -2.1, z)
    }
    const dx = b[0] - a[0], dz = b[1] - a[1], L = Math.hypot(dx, dz), up = 17 + L * 0.09 + i * 2.4, bow = (i % 2 ? -1 : 1) * (2 + i)
    const mid = (f, y, o) => V(a[0] + dx * f - dz / L * o, y, a[1] + dz * f + dx / L * o)
    const c = new THREE.CatmullRomCurve3([V(a[0], 13.5, a[1]), V(a[0], H + 3.5, a[1]), mid(0.2, up, bow * 0.7), mid(0.5, up - 3.5, bow), mid(0.8, up - 0.5, bow * 0.7), V(b[0], H + 3.5, b[1]), V(b[0], 13.5, b[1])], false, "centripetal")
    add(g, new THREE.TubeGeometry(c, 160, 0.68, 14), mat(colour === "#20262b" ? 0x1b1c1e : colour, { roughness: 0.4 }))
  })
}

// ---- perfboard underside ----
function fillet(g, x, z, r = 1.05, h = 1.35) { // a concave cone of tin from the pad up the leg
  const prof = [[r, 0], [r * 0.93, 0.1], [r * 0.68, 0.24], [r * 0.48, 0.5], [r * 0.37, 0.85], [0.3, h], [0, h + 0.12]].map(p => new THREE.Vector2(...p))
  add(g, new THREE.LatheGeometry(prof, 28).rotateX(Math.PI), TIN, x, -PB.t - 0.01, z)
}
function solder(g, data, how) {
  const at = new Map(data.holes.map(h => [h.name, h.at.map(v => v * MM)]))
  const pins = new Set(data.parts.flatMap(p => p.pins.map(q => q.hole))), done = new Set()
  const joint = name => { if (!done.has(name)) { done.add(name); fillet(g, ...at.get(name)) } }
  pins.forEach(joint)
  const y = -PB.t - 0.32
  data.joins.forEach(j => {
    const pts = j.holes.map(h => at.get(h)), n = pts.length - 1
    const turns = pts.map((p, i) => i > 0 && i < n && Math.abs((p[0] - pts[i - 1][0]) * (pts[i + 1][1] - p[1]) - (p[1] - pts[i - 1][1]) * (pts[i + 1][0] - p[0])) > 0.1)
    const style = how[j.step] || "bare"
    // 1.5 mm points along the route, the corners eased
    const dense = []; for (let i = 0; i < n; i++) for (let k = 0; k < 8; k++) dense.push([0, 1].map(c => pts[i][c] + (pts[i + 1][c] - pts[i][c]) * k / 8)); dense.push(pts[n])
    const eased = dense.map((_, i) => centre(dense.slice(i - Math.min(i, dense.length - 1 - i, 3), i + Math.min(i, dense.length - 1 - i, 3) + 1)))
    if (style === "bridge") {
      const c = new THREE.CatmullRomCurve3(eased.map(p => V(p[0], 0, p[1])), false, "centripetal"), seg = n * 24
      const geo = new THREE.TubeGeometry(c, seg, 1, 16), pos = geo.attributes.position
      for (let i = 0; i <= seg; i++) {
        const o = c.getPointAt(i / seg), d = Math.min(...pts.map(p => Math.hypot(o.x - p[0], o.z - p[1]))), r = 0.55 + 0.45 * Math.max(0, 1 - d / 1.27) + 0.04 * Math.sin(i * 0.9)
        for (let k = 0; k <= 16; k++) { const v = i * 17 + k; pos.setXYZ(v, o.x + (pos.getX(v) - o.x) * r, pos.getY(v) * r * 0.55, o.z + (pos.getZ(v) - o.z) * r) }
      }
      geo.computeVertexNormals(); add(g, geo, TIN, 0, -PB.t - 0.05, 0)
      pts.forEach((p, i) => { const k = add(g, new THREE.SphereGeometry(1.02, 24, 16), TIN, p[0], -PB.t, p[1]); k.scale.y = i === 0 || i === n ? 0.75 : 0.55 })
      joint(j.holes[0]); joint(j.holes[n])
    } else if (style === "insulated") {
      const skin = new THREE.MeshPhysicalMaterial({ color: 0xf2c31b, roughness: 0.35, clearcoat: 0.4 })
      const run = eased.slice(10, -10).map(p => V(p[0], -PB.t - 0.65, p[1]))
      tube(g, run, 0.6, skin, 14)
      for (const [list, cut] of [[eased, run[0]], [[...eased].reverse(), run[run.length - 1]]]) {
        tube(g, [cut, V(...[list[6][0], y, list[6][1]]), V(list[3][0], y, list[3][1]), V(list[0][0], y, list[0][1])], 0.27, TIN, 8)
        joint(j.holes[list === eased ? 0 : n])
      }
    } else {
      tube(g, eased.map(p => V(p[0], y, p[1])), 0.27, TIN, 10)
      joint(j.holes[0]); joint(j.holes[n])
      pts.forEach((p, i) => { if (turns[i]) fillet(g, p[0], p[1], 0.95, 0.65) })
    }
  })
}

// ---- one board with its parts ----
async function build(data, kind, { style = "staple", model, how = {} } = {}) {
  const host = sheet(data), svg = host.querySelector("svg"), at = warper(kind), g = new THREE.Group()
  g.add(kind === "breadboard" ? breadboard(data, at) : perfboard(data))
  const holes = new Map(data.holes.map(h => [h.name, at(...h.at)])), foot = below(kind)
  for (const part of data.parts) {
    const pins = part.pins.map(p => holes.get(p.hole)), names = part.pins.map(p => p.pin)
    if (part.id === "board") await xiao(g, data, pins, names, kind, model, svg, foot)
    else if (/Button/.test(part.id)) button(g, pins, foot)
    else if (/^Led/.test(part.id)) led(g, [pins[names.indexOf("A")], pins[names.indexOf("K")]], foot)
    else if (/^R\d/.test(part.id)) resistor(g, pins, foot)
    else throw new Error("no 3D shape for " + part.id)
  }
  if (kind === "breadboard") (style === "staple" ? staples : dupont)(g, routes(svg, at))
  else solder(g, data, how)
  host.remove(); return g
}

// ---- views: one renderer, drawn into each figure's own canvas ----
const W = 960, H = 620
let renderer, env
function view(id, group, { target, dir, far, up, fov = 28 }) {
  const cv = document.createElement("canvas"); cv.width = W; cv.height = H; document.getElementById(id).appendChild(cv)
  const scene = new THREE.Scene(); scene.background = new THREE.Color(0xdedcd6); scene.environment = env; scene.environmentIntensity = 0.75
  scene.add(group.clone())
  const t = V(...target), d = V(...dir).normalize()
  const sun = new THREE.DirectionalLight(0xfff4e6, 1.7); sun.position.set(t.x - 45, (d.y < 0 ? -1 : 1) * 90, t.z + 35); sun.target.position.copy(t)
  sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048); sun.shadow.radius = 5; sun.shadow.bias = -0.0004; sun.shadow.normalBias = 0.05
  const sc = sun.shadow.camera, ext = Math.min(70, far * 0.45); sc.left = sc.bottom = -ext; sc.right = sc.top = ext; sc.far = 250
  scene.add(sun, sun.target)
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(600, 600), new THREE.ShadowMaterial({ opacity: 0.22 }))
  floor.rotation.x = -Math.PI / 2; floor.position.y = group.userData.floor; floor.receiveShadow = true; if (d.y > 0) scene.add(floor)
  const cam = new THREE.PerspectiveCamera(fov, W / H, 1, 2000); if (up) cam.up.set(...up)
  cam.position.copy(t).addScaledVector(d, far)
  const draw = () => { renderer.render(scene, cam); const x = cv.getContext("2d"); x.clearRect(0, 0, W, H); x.drawImage(renderer.domElement, 0, 0, W, H) }
  const o = new OrbitControls(cam, cv); o.target.copy(t); o.update(); o.addEventListener("change", draw); draw()
}
window.ready = (async () => {
  renderer = new THREE.WebGLRenderer({ antialias: true }); renderer.setSize(W * 1.5, H * 1.5)
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 0.95
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap
  env = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture
  const model = window.XIAO
  const bread = await build(window.BREAD, "breadboard", { model }), loose = await build(window.BREAD, "breadboard", { style: "dupont", model })
  bread.userData.floor = loose.userData.floor = -9.4
  const how = { 7: "bridge", 10: "insulated" }
  const perf = await build(window.PERF, "perfboard", { model, how }); perf.userData.floor = -3.5
  const mid = [51, 0, BB.cz]
  view("a", bread, { target: [44, 0, BB.cz + 1], dir: [-0.25, 0.8, 0.62], far: 128 })
  view("b", bread, { target: mid, dir: [0, 1, 0.001], far: 142 })
  view("c", loose, { target: [44, 7, BB.cz], dir: [0.3, 0.55, 0.8], far: 140 })
  view("d", bread, { target: [47, 1, BB.cz - 5], dir: [0.5, 0.62, 0.62], far: 52 })
  view("e", perf, { target: [46, 0, 36], dir: [-0.3, 0.75, 0.62], far: 195 })
  view("f", perf, { target: [30, 3, 14], dir: [0.45, 0.6, 0.7], far: 80 })
  view("g", perf, { target: [31, -2, 15], dir: [0.12, -1, 0.45], far: 118, up: [0, 0, -1] })
  view("h", perf, { target: [27, -2, 10], dir: [-0.35, -0.75, 0.6], far: 36, up: [0, 0, -1] })
  return "ok"
})()
window.snap = async (ids, name) => {
  const w = 960, h = 620, cap = 40
  const out = document.createElement("canvas"); out.width = w * 2; out.height = (h + cap) * Math.ceil(ids.length / 2)
  const g = out.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, out.width, out.height); g.font = "22px system-ui"
  ids.forEach((id, i) => {
    const x = (i % 2) * w, y = Math.floor(i / 2) * (h + cap)
    g.drawImage(document.querySelector("#" + id + " canvas"), x + 3, y + 3, w - 6, h - 6)
    g.fillStyle = "#111"; g.fillText(document.querySelector("#" + id + " + figcaption").textContent, x + 10, y + h + 25)
  })
  await fetch("/save/" + name, { method: "POST", body: out.toDataURL("image/png") })
  return name
}
